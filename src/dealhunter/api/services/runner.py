import time
from datetime import datetime
from typing import Optional, List
from loguru import logger

from ...core.models import Product, SearchConfig, Store, RunRecord, RunTrigger, MatchResult
from ...core.storage import storage
from ...core.engine import matching_engine
from ...scrapers import TiendaNubeScraper, ShopifyScraper, WooCommerceScraper, GenericJsonLdScraper
try:
    from ...scrapers import PlaywrightScraper, PLAYWRIGHT_AVAILABLE
    if not PLAYWRIGHT_AVAILABLE:
        PlaywrightScraper = None
except Exception:
    PlaywrightScraper = None
    PLAYWRIGHT_AVAILABLE = False
from ...notifiers.email import get_email_notifier
from ...notifiers.push import send_push

SCRAPER_MAP = {
    "tiendanube": TiendaNubeScraper,
    "shopify": ShopifyScraper,
    "woocommerce": WooCommerceScraper,
    "generic_jsonld": GenericJsonLdScraper,
}
if PlaywrightScraper is not None:
    SCRAPER_MAP["playwright"] = PlaywrightScraper


def _scraper_for_store(store):
    stype = store.type.value if hasattr(store.type, "value") else str(store.type)
    domain = store.domain
    cls = SCRAPER_MAP.get(stype)
    if not cls:
        return None
    if stype == "generic_jsonld":
        return cls(domain, store.config.get("search_url_template"))
    return cls(domain)


def _extra_match(product: Product, config: SearchConfig, scraper=None) -> bool:
    if config.min_price is not None and product.price_cents < config.min_price:
        return False
    if config.sizes:
        def _tokens(v):
            import re, unicodedata
            s = unicodedata.normalize('NFKD', str(v).lower())
            s = ''.join(c for c in s if not unicodedata.combining(c))
            return [t for t in re.split(r'[^a-z0-9]+', s) if t]
        wanted = []
        for s in config.sizes:
            wanted.extend(_tokens(s))
        wanted = list(dict.fromkeys(wanted))
        title = product.title.lower()
        title_tokens = _tokens(title)
        title_ok = any(w in title_tokens for w in wanted) or any(w in title for w in wanted)
        avail_ok = False
        avail = []
        if scraper is not None and hasattr(scraper, 'get_available_sizes'):
            try:
                avail = scraper.get_available_sizes(str(product.url)) or []
            except Exception:
                avail = []
        if avail:
            avail_tokens = []
            for s in avail:
                avail_tokens.extend(_tokens(s))
            avail_tokens = list(dict.fromkeys(avail_tokens))
            avail_ok = any(w in avail_tokens for w in wanted)
            if not (title_ok or avail_ok):
                return False
        # if no size/stock data available (talle unico o tienda sin variantes), do not exclude
    if config.brands:
        brand = (product.brand or "").lower()
        title = product.title.lower()
        ok = any(b.lower() in brand or b.lower() in title for b in config.brands)
        if not ok:
            return False
    return True


def run_search_config(config: SearchConfig, store_ids: Optional[List[str]] = None, trigger_type: RunTrigger = RunTrigger.MANUAL, max_pages: int = 5):
    started = time.time()
    errors = []
    stores_scraped = 0
    products_found = 0
    matches_found = 0
    matches_new = 0
    notifier = get_email_notifier()

    if store_ids is None:
        store_ids = config.store_ids
    if store_ids:
        stores = [storage.get_store(sid) for sid in store_ids]
        stores = [s for s in stores if s and s.active]
    else:
        stores = storage.get_stores(active_only=True)
    # Dedup stores by normalized domain (strip www) to avoid scraping the same site twice
    _seen_domains = set()
    _deduped_stores = []
    for _s in stores:
        _nd = (_s.domain or "").lower()
        if _nd.startswith("www."):
            _nd = _nd[4:]
        if _nd in _seen_domains:
            continue
        _seen_domains.add(_nd)
        _deduped_stores.append(_s)
    stores = _deduped_stores

    # Canonical keys of matches already stored for this config (to avoid duplicates from URL variants)
    def _canon_url(u):
        from urllib.parse import urlparse
        _p = urlparse(str(u))
        _host = _p.netloc.lower()
        if _host.startswith("www."):
            _host = _host[4:]
        _path = _p.path.rstrip("/")
        if not _path:
            _path = "/"
        return f"{_p.scheme.lower()}://{_host}{_path}"

    _seen_match_keys = set()
    try:
        for _m in storage.get_matches(config_id=config.id, limit=10000):
            _seen_match_keys.add(_canon_url(_m.product_url))
    except Exception:
        pass

    for sorm in stores:
        store_obj = None
        try:
            store_obj = Store(
                id=sorm.store_id,
                name=sorm.name,
                type=sorm.type,
                domain=sorm.domain,
                base_url=sorm.base_url,
                active=sorm.active,
                rate_limit=sorm.rate_limit,
                config=sorm.config or {},
                last_scraped=sorm.last_scraped,
                error_count=sorm.error_count,
            )
        except Exception as e:
            errors.append(str(e))
            continue
        scraper = _scraper_for_store(store_obj)
        if not scraper:
            errors.append(f"Unknown store type: {store_obj.type}")
            continue
        try:
            scraper.config.rate_limit = float(store_obj.rate_limit or 2.0)
        except Exception:
            pass
        scraper.keep_alive = bool(store_obj.config.get("keep_alive", True)) if isinstance(store_obj.config, dict) else True
        try:
            products_data = scraper.search(config.query, max_pages=max_pages)
            products_found += len(products_data)
            stores_scraped += 1
            for pdata in products_data:
                try:
                    product = Product(**pdata)
                except Exception as e:
                    errors.append(f"Product parse error: {e}")
                    continue
                result = matching_engine.match(product, config)
                if not result.matched:
                    continue
                if not _extra_match(product, config, scraper):
                    result.matched = False
                    continue
                storage.upsert_product(product)
                _ckey = _canon_url(product.url)
                if _ckey in _seen_match_keys:
                    continue
                match_score = result.match_score
                layers = result.matched_layers
                notified = False
                if notifier:
                    mr = MatchResult(product=product, rule=config, matched=True, match_score=match_score, matched_layers=layers, search_config_id=config.id, store_id=store_obj.id)
                    notified = bool(notifier.send_match_alert(mr))
                _seen_match_keys.add(_ckey)
                storage.create_match(config.id, store_obj.id, product, match_score, layers, notified)
                send_push(f"DealHunter: {product.title[:60]}", f"${product.price_cents/100:,.0f}", str(product.url))
                matches_found += 1
                if notified:
                    matches_new += 1
            store_obj.last_scraped = datetime.utcnow()
            storage.upsert_store(store_obj)
        except Exception as e:
            logger.error(f"Error scraping store {store_obj.id}: {e}")
            errors.append(f"{store_obj.id}: {e}")
            store_obj.error_count = (store_obj.error_count or 0) + 1
            msg = str(e).lower()
            if "ssl" in msg or "handshake" in msg or "connecterror" in msg or "tls" in msg:
                if not isinstance(store_obj.config, dict):
                    store_obj.config = {}
                store_obj.config["keep_alive"] = False
            if "403" in msg or "forbidden" in msg:
                store_obj.active = False
                if not isinstance(store_obj.config, dict):
                    store_obj.config = {}
                store_obj.config["blocked"] = True
            storage.upsert_store(store_obj)

    duration = time.time() - started

    try:
        orm = storage.get_search_config(config.id)
        if orm:
            orm.total_matches = (orm.total_matches or 0) + matches_found
            orm.total_notifications = (orm.total_notifications or 0) + matches_new
            orm.last_run = datetime.utcnow()
            storage.upsert_search_config(storage.orm_to_search_config(orm))
    except Exception as e:
        errors.append(f"stats update error: {e}")

    run = RunRecord(
        id="",
        search_config_id=config.id,
        triggered_at=datetime.utcnow(),
        trigger_type=trigger_type,
        stores_scraped=stores_scraped,
        products_found=products_found,
        matches_found=matches_found,
        matches_new=matches_new,
        duration_seconds=duration,
        errors=errors,
    )
    storage.create_run(run)
    logger.info(f"Run config {config.id}: {matches_found} matches, {stores_scraped} stores")
    return run

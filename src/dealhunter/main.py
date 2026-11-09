import signal
import sys
from pathlib import Path
from typing import Optional
from loguru import logger

from .core.models import FilterRule, Product, Availability
from .core.storage import storage
from .core.engine import matching_engine, parse_site_spec, extract_subdomain_from_url
from .scrapers import TiendaNubeScraper, ShopifyScraper, WooCommerceScraper, GenericJsonLdScraper
from .notifiers.email import get_email_notifier
from .scheduler import scheduler


def orm_to_pydantic(rule_orm):
    return FilterRule(
        id=rule_orm.rule_id,
        query=rule_orm.query,
        synonyms=rule_orm.synonyms,
        exclude=rule_orm.exclude,
        max_price=rule_orm.max_price,
        min_discount_pct=rule_orm.min_discount_pct,
        sites=rule_orm.sites,
        schedule=rule_orm.schedule,
        active=rule_orm.active,
        fuzzy=rule_orm.fuzzy,
        attrs=rule_orm.attrs,
    )


def get_scraper(site_type: str, domain: str):
    scrapers = {
        'tiendanube': TiendaNubeScraper,
        'shopify': ShopifyScraper,
        'woocommerce': WooCommerceScraper,
        'generic_jsonld': GenericJsonLdScraper,
    }
    try:
        from .scrapers.playwright import PlaywrightScraper, PLAYWRIGHT_AVAILABLE
        if PLAYWRIGHT_AVAILABLE:
            scrapers['playwright'] = PlaywrightScraper
    except Exception:
        pass
    scraper_class = scrapers.get(site_type)
    if not scraper_class:
        return None
    return scraper_class(domain)

CONFIG_DIR = Path(__file__).parent.parent.parent / "config"


def run_rule(rule: FilterRule, console=None):
    log = logger.bind(rule_id=rule.id)
    log.info(f"Starting rule: {rule.query}")

    site_specs = rule.sites
    if not site_specs:
        log.warning("No sites configured for rule")
        return

    notifier = get_email_notifier()

    for spec in site_specs:
        site_type, domain = parse_site_spec(spec)
        log.info(f"Scraping {site_type}:{domain}")

        scraper = get_scraper(site_type, domain)
        if not scraper:
            log.warning(f"Site type {site_type} not implemented")
            continue

        try:
            products_data = scraper.search(rule.query, max_pages=5)
            log.info(f"Found {len(products_data)} products")

            matches = []
            for pdata in products_data:
                product = Product(**pdata)
                result = matching_engine.match(product, rule)
                if result.matched:
                    matches.append(result)
                    storage.upsert_product(product)

                    if notifier:
                        notifier.send_match_alert(result)

            if matches:
                log.info(f"Rule {rule.id}: {len(matches)} matches found")
                if console:
                    console.print(f"[green]  {len(matches)} matches found[/green]")
                    for m in matches[:5]:
                        p = m.product
                        console.print(f"    ${p.price_cents/100:,.0f} - {p.title[:50]}")
            else:
                log.info(f"Rule {rule.id}: No matches")

        except Exception as e:
            log.error(f"Error scraping {spec}: {e}")

    log.info(f"Completed rule: {rule.id}")


def check_watchlist():
    log = logger.bind(task="watchlist")
    items = storage.get_watchlist_items()
    if not items:
        return

    notifier = get_email_notifier()

    for item in items:
        rule_orm = storage.get_filter_rule(item.rule_id)
        rule = orm_to_pydantic(rule_orm) if rule_orm else None
        if not rule or not rule.active:
            continue

        for spec in rule.sites:
            site_type, domain = parse_site_spec(spec)
            if item.url.startswith(f"https://{domain}") or item.url.startswith(f"http://{domain}"):
                scraper = get_scraper(site_type, domain)
                if not scraper:
                    continue
                try:
                    product_data = scraper.get_product(item.url)
                    if not product_data:
                        continue

                    product = Product(**product_data)
                    storage.upsert_product(product)

                    new_status = product.availability
                    if item.last_status == Availability.OUT_OF_STOCK and new_status == Availability.IN_STOCK:
                        log.info(f"Restock detected: {item.url}")
                        if notifier:
                            notifier.send_restock_alert(product, rule)

                    item.last_status = new_status
                    item.last_checked = product.scraped_at
                    storage.upsert_watchlist_item(item)

                except Exception as e:
                    log.error(f"Error checking watchlist {item.url}: {e}")
                break


def check_new_drops():
    log = logger.bind(task="new_drops")
    rules_orm = storage.get_active_filter_rules()
    rules = [orm_to_pydantic(r) for r in rules_orm]

    for rule in rules:
        for spec in rule.sites:
            site_type, domain = parse_site_spec(spec)

            scraper = get_scraper(site_type, domain)
            if not scraper:
                continue

            try:
                products_data = scraper.search(rule.query, max_pages=3)
                urls = [p['url'] for p in products_data if p.get('url')]
                new_urls = storage.get_new_products_for_site(site_type, urls)

                for url in new_urls:
                    product_data = next((p for p in products_data if p['url'] == url), None)
                    if not product_data:
                        continue

                    product = Product(**product_data)
                    result = matching_engine.match(product, rule)
                    if result.matched:
                        storage.upsert_product(product)
                        storage.upsert_known_product(site_type, url)

                        notifier = get_email_notifier()
                        if notifier:
                            notifier.send_new_drop_alert(product, rule)
                        log.info(f"New drop alert: {product.title}")

            except Exception as e:
                log.error(f"Error checking drops for {spec}: {e}")


def main():
    logger.add("logs/dealhunter.log", rotation="10 MB", retention="30 days", level="INFO", format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}")

    import yaml
    if not (CONFIG_DIR / "filters.yaml").exists():
        import shutil
        shutil.copy(CONFIG_DIR / "filters.yaml.example", CONFIG_DIR / "filters.yaml")
        logger.info("Created filters.yaml from example")

    with open(CONFIG_DIR / "filters.yaml") as f:
        data = yaml.safe_load(f)
        for rule_data in data.get('filters', []):
            rule = FilterRule(**rule_data)
            storage.upsert_filter_rule(rule)
            scheduler.add_or_update_rule(rule)

    scheduler.set_job_function(run_rule)
    scheduler.start()

    logger.info("DealHunter started. Press Ctrl+C to stop.")

    def signal_handler(sig, frame):
        logger.info("Shutting down...")
        scheduler.shutdown()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        import time
        while True:
            time.sleep(60)
            check_watchlist()
            check_new_drops()
    except KeyboardInterrupt:
        signal_handler(signal.SIGINT, None)


if __name__ == "__main__":
    main()
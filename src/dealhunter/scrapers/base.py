import random
import time
from contextlib import contextmanager
from typing import Optional
from urllib.parse import urljoin, quote_plus

import httpx
from lxml import html
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from ..core.models import SiteConfig, Availability


USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
]


class BaseScraper:
    def __init__(self, site_config: SiteConfig):
        self.config = site_config
        self.client: Optional[httpx.Client] = None
        self._last_request_time = 0.0
        self.keep_alive = True

    @contextmanager
    def session(self):
        headers = dict(self.config.headers)
        headers.setdefault('User-Agent', random.choice(USER_AGENTS))
        headers.setdefault('Accept', 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8')
        headers.setdefault('Accept-Language', 'es-AR,es;q=0.9,en;q=0.8')
        headers.setdefault('Accept-Encoding', 'gzip, deflate')
        headers.setdefault('Connection', 'keep-alive')

        timeout = httpx.Timeout(30.0, connect=10.0)
        if self.keep_alive:
            limits = httpx.Limits(max_keepalive_connections=5, max_connections=10)
        else:
            limits = httpx.Limits(max_keepalive_connections=0, max_connections=10)

        with httpx.Client(headers=headers, timeout=timeout, limits=limits, follow_redirects=True) as client:
            self.client = client
            try:
                yield client
            finally:
                self.client = None

    def _rate_limit(self):
        elapsed = time.time() - self._last_request_time
        if elapsed < self.config.rate_limit:
            time.sleep(self.config.rate_limit - elapsed)
        self._last_request_time = time.time()

    def _get(self, url: str) -> httpx.Response:
        last_exc = None
        for attempt in range(5):
            try:
                self._rate_limit()
                if not self.client:
                    raise RuntimeError("Client not initialized. Use 'with scraper.session():' context manager.")
                self.client.headers['user-agent'] = random.choice(USER_AGENTS)
                resp = self.client.get(url)
                resp.raise_for_status()
                return resp
            except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError) as e:
                last_exc = e
                time.sleep(min(2 ** attempt, 30))
        # Fallback: fresh client without pool
        try:
            headers = dict(self.client.headers) if self.client else {}
            headers['user-agent'] = random.choice(USER_AGENTS)
            limits = httpx.Limits(max_keepalive_connections=0, max_connections=10)
            timeout = httpx.Timeout(30.0, connect=10.0)
            with httpx.Client(headers=headers, timeout=timeout, limits=limits, follow_redirects=True) as c:
                resp = c.get(url)
                resp.raise_for_status()
                return resp
        except Exception as e:
            last_exc = e
        if last_exc:
            raise last_exc
        raise RuntimeError("Failed to fetch url")

    def get_available_sizes(self, product_url: str) -> list[str]:
        return []

    def parse_json_ld_products(self, html_content: str) -> list[dict]:
        doc = html.fromstring(html_content)
        scripts = doc.xpath('//script[@type="application/ld+json"]/text()')
        products = []
        for script in scripts:
            try:
                import json
                data = json.loads(script.strip())
                if isinstance(data, list):
                    for item in data:
                        if item.get('@type') == 'Product':
                            products.append(item)
                elif data.get('@type') == 'Product':
                    products.append(data)
                elif data.get('@type') == 'ItemList':
                    for element in data.get('itemListElement', []):
                        if element.get('@type') == 'Product' or element.get('item', {}).get('@type') == 'Product':
                            products.append(element.get('item', element))
            except Exception:
                continue
        return products

    def extract_product_from_json_ld(self, data: dict, base_url: str) -> Optional[dict]:
        try:
            offers = data.get('offers', {})
            if isinstance(offers, list):
                offers = offers[0] if offers else {}

            price = offers.get('price')
            price_currency = offers.get('priceCurrency', 'ARS')
            availability = offers.get('availability', '').split('/')[-1]

            original_price = None
            if 'priceSpecification' in offers:
                for spec in offers['priceSpecification'] if isinstance(offers['priceSpecification'], list) else [offers['priceSpecification']]:
                    if spec.get('priceType') == 'https://schema.org/StrikeThroughPrice':
                        original_price = spec.get('price')
                        break

            if original_price is None and 'highPrice' in offers:
                original_price = offers.get('highPrice')

            image = data.get('image')
            if isinstance(image, list):
                image = image[0] if image else None
            elif isinstance(image, dict):
                image = image.get('contentUrl') or image.get('url')

            main_entity = data.get('mainEntityOfPage', {})
            product_url = data.get('url') or (main_entity.get('@id') if isinstance(main_entity, dict) else None)

            return {
                'url': urljoin(base_url, product_url) if product_url else None,
                'title': data.get('name', ''),
                'price_cents': int(float(price) * 100) if price else 0,
                'original_price_cents': int(float(original_price) * 100) if original_price else None,
                'currency': price_currency,
                'availability': (lambda v: (Availability(v) if v in {a.value for a in Availability} else Availability.UNKNOWN))(availability),
                'image_url': urljoin(base_url, image) if image else None,
                'brand': data.get('brand', {}).get('name') if isinstance(data.get('brand'), dict) else data.get('brand'),
                'description': data.get('description'),
                'sku': data.get('sku') or data.get('gtin') or data.get('mpn'),
            }
        except Exception:
            return None


class TiendaNubeScraper(BaseScraper):
    def __init__(self, domain: str):
        if 'mitiendanube.com' in domain:
            base = f"https://{domain}"
            search = f"https://{domain}/search?q={{query}}"
        else:
            base = f"https://{domain}"
            search = f"https://{domain}/search?q={{query}}"
        config = SiteConfig(
            name="tiendanube",
            base_url=base,
            search_url_template=search,
            json_ld=True,
            rate_limit=2.0,
            requires_js=False,
        )
        super().__init__(config)
        self.domain = domain

    def _search(self, query: str, max_pages: int = 5) -> list[dict]:
        products = []
        with self.session():
            for page in range(1, max_pages + 1):
                url = self.config.search_url_template.format(query=quote_plus(query))
                if page > 1:
                    sep = '&' if '?' in url else '?'
                    url = f"{url}{sep}page={page}"
                try:
                    resp = self._get(url)
                    page_products = self.parse_json_ld_products(resp.text)
                    is_nextjs = False
                    if not page_products:
                        page_products = self._extract_nextjs_products(resp.text)
                        is_nextjs = bool(page_products)
                    if not page_products:
                        break
                    for p in page_products:
                        if isinstance(p, dict) and 'offers' in p and 'name' in p:
                            extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                        else:
                            extracted = p
                        if extracted:
                            extracted['site_name'] = 'tiendanube'
                            extracted['site_subdomain'] = self.domain
                            products.append(extracted)
                    if is_nextjs:
                        break
                except Exception:
                    break
        return products

    def _extract_nextjs_products(self, html_content: str) -> list[dict]:
        import json, re
        out = []
        for m in re.finditer(r'self\.__next_f\.push\(\[1,"(.*?viewItemList.*?)"]\)', html_content, re.S):
            chunk = m.group(1)
            try:
                unescaped = chunk.encode('utf-8').decode('unicode_escape')
            except Exception:
                unescaped = chunk
            i = unescaped.find('"products":[')
            if i == -1:
                continue
            start = unescaped.find('[', i)
            depth = 0
            j = start
            in_str = False
            esc = False
            arr_str = None
            while j < len(unescaped):
                c = unescaped[j]
                if in_str:
                    if esc:
                        esc = False
                    elif c == '\\':
                        esc = True
                    elif c == '"':
                        in_str = False
                else:
                    if c == '"':
                        in_str = True
                    elif c == '[':
                        depth += 1
                    elif c == ']':
                        depth -= 1
                        if depth == 0:
                            arr_str = unescaped[start:j+1]
                            break
                j += 1
            if not arr_str:
                continue
            try:
                arr = json.loads(arr_str)
            except Exception:
                continue
            for prod in arr:
                try:
                    name = prod.get('name')
                    if isinstance(name, dict):
                        name = name.get('es') or name.get('pt') or next(iter(name.values()), '')
                    variants = prod.get('variants') or []
                    v = variants[0] if variants else {}
                    price = v.get('price')
                    compare = v.get('compare_at_price')
                    price_cents = int(round(float(price) * 100)) if price is not None else 0
                    original_price_cents = None
                    if compare is not None:
                        try:
                            if float(compare) > float(price):
                                original_price_cents = int(round(float(compare) * 100))
                        except Exception:
                            original_price_cents = None
                    discount_pct = None
                    if original_price_cents and price_cents and original_price_cents > price_cents:
                        discount_pct = int(round((1 - price_cents / original_price_cents) * 100))
                    availability = 'InStock' if prod.get('has_stock') else 'OutOfStock'
                    images = prod.get('images') or []
                    image_url = images[0].get('src') if images and isinstance(images[0], dict) else None
                    url = prod.get('canonical_url') or prod.get('url')
                    if not url:
                        continue
                    from urllib.parse import urljoin
                    extracted = {
                        'url': urljoin(self.config.base_url, url),
                        'title': name or '',
                        'price_cents': price_cents,
                        'original_price_cents': original_price_cents,
                        'discount_pct': discount_pct,
                        'currency': 'ARS',
                        'availability': availability,
                        'image_url': image_url,
                        'brand': prod.get('brand') or None,
                        'description': (prod.get('description') or {}).get('es') if isinstance(prod.get('description'), dict) else prod.get('description'),
                            'sku': v.get('sku'),
                    }
                    out.append(extracted)
                except Exception:
                    continue
            break
        return out

    def search(self, query: str, max_pages: int = 5) -> list[dict]:
        try:
            return self._search(query, max_pages)
        except Exception as e:
            msg = str(e).lower()
            if "www." not in self.domain and ("ssl" in msg or "handshake" in msg or "connecterror" in msg or "tls" in msg):
                old = self.domain
                self.domain = "www." + old
                self.config.base_url = self.config.base_url.replace(f"https://{old}", f"https://www.{old}")
                self.config.search_url_template = self.config.search_url_template.replace(f"https://{old}", f"https://www.{old}")
                return self._search(query, max_pages)
            raise

    def get_product(self, product_url: str) -> Optional[dict]:
        with self.session():
            try:
                resp = self._get(product_url)
                page_products = self.parse_json_ld_products(resp.text)
                for p in page_products:
                    extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                    if extracted and extracted['url'] == product_url:
                        extracted['site_name'] = 'tiendanube'
                        extracted['site_subdomain'] = self.domain
                        return extracted
            except Exception:
                pass
        return None

    def get_available_sizes(self, product_url: str) -> list[str]:
        try:
            with self.session():
                resp = self._get(product_url)
        except Exception:
            return []
        import html as _html, json, re
        sizes = set()
        m = re.search(r'data-variants="([^"]+)"', resp.text)
        if m:
            try:
                variants = json.loads(_html.unescape(m.group(1)))
                for v in variants if isinstance(variants, list) else []:
                    if not v.get('available', True):
                        continue
                    if (v.get('stock') or 0) <= 0:
                        continue
                    val = v.get('option0')
                    if val is not None and str(val).strip():
                        sizes.add(str(val).strip())
            except Exception:
                pass
        if not sizes:
            for m2 in re.finditer(r'name["\']?\s*[:=]\s*["\']Talle["\'][^}]*?value["\']?\s*[:=]\s*["\']([^"\']+)["\']', resp.text, re.I):
                sizes.add(m2.group(1).strip())
        return sorted(sizes)
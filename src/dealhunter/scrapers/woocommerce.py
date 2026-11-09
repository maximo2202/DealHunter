import time
from typing import Optional
from urllib.parse import quote_plus, urljoin, urlencode

import httpx

from .base import BaseScraper, USER_AGENTS
from ..core.models import SiteConfig, Availability


class WooCommerceScraper(BaseScraper):
    def __init__(self, domain: str):
        if domain.startswith('http'):
            base = domain.rstrip('/')
        else:
            base = f"https://{domain}"
        config = SiteConfig(
            name="woocommerce",
            base_url=base,
            api_endpoint="/wp-json/wc/store/v1/products",
            rate_limit=2.0,
            requires_js=False,
        )
        super().__init__(config)
        self.domain = domain

    def search(self, query: str, max_pages: int = 5) -> list[dict]:
        products = []
        with self.session():
            for page in range(1, max_pages + 1):
                params = {
                    'search': query,
                    'per_page': 100,
                    'page': page,
                    'status': 'publish',
                }
                url = f"{self.config.base_url}{self.config.api_endpoint}?{urlencode(params)}"
                try:
                    resp = self._get(url)
                    page_products = resp.json()
                    if not page_products:
                        break
                    for p in page_products:
                        extracted = self.extract_product_from_api(p, self.config.base_url)
                        if extracted:
                            extracted['site_name'] = 'woocommerce'
                            extracted['site_subdomain'] = self.domain
                            products.append(extracted)
                except Exception:
                    break
        return products

    def extract_product_from_api(self, product: dict, base_url: str) -> Optional[dict]:
        try:
            price_html = product.get('price_html', '')
            prices = product.get('prices', {})
            price = prices.get('price', '0')
            regular_price = prices.get('regular_price')
            sale_price = prices.get('sale_price')

            availability = Availability.IN_STOCK
            if product.get('stock_status') == 'outofstock':
                availability = Availability.OUT_OF_STOCK

            images = product.get('images', [])
            image_url = images[0].get('src') if images else None

            product_url = product.get('permalink')

            return {
                'url': product_url,
                'title': product.get('name', ''),
                'price_cents': int(float(price) * 100) if price else 0,
                'original_price_cents': int(float(regular_price) * 100) if regular_price and float(regular_price) > float(price) else None,
                'currency': product.get('currency', 'ARS') or 'ARS',
                'availability': availability,
                'image_url': image_url,
                'brand': product.get('brands', [{}])[0].get('name') if product.get('brands') else None,
                'description': product.get('short_description'),
                'sku': product.get('sku'),
            }
        except Exception:
            return None

    def get_product(self, product_url: str) -> Optional[dict]:
        with self.session():
            try:
                product_id = product_url.split('product/')[-1].split('/')[0]
                url = f"{self.config.base_url}{self.config.api_endpoint}/{product_id}"
                resp = self._get(url)
                product = resp.json()
                return self.extract_product_from_api(product, self.config.base_url)
            except Exception:
                pass
        return None

    def get_available_sizes(self, product_url: str) -> list[str]:
        slug = product_url.rstrip('/').split('/')[-1]
        try:
            with self.session():
                url = f"{self.config.base_url}{self.config.api_endpoint}?slug={slug}"
                resp = self._get(url)
                data = resp.json()
                products = data if isinstance(data, list) else [data]
                product = products[0] if products else {}
        except Exception:
            return []
        sizes = set()
        for attr in product.get('attributes', []) or []:
            name = str(attr.get('name', '')).lower()
            if 'talle' in name or 'size' in name or 'tal' in name:
                for term in attr.get('terms', []) or []:
                    val = term.get('name') if isinstance(term, dict) else term
                    if val is not None and str(val).strip():
                        sizes.add(str(val).strip())
                for val in attr.get('options', []) or []:
                    if val is not None and str(val).strip():
                        sizes.add(str(val).strip())
        return sorted(sizes)
import time
from typing import Optional
from urllib.parse import quote_plus, urljoin

import httpx

from .base import BaseScraper, USER_AGENTS
from ..core.models import SiteConfig, Availability
from ..core.storage import canonicalize_url


class ShopifyScraper(BaseScraper):
    def __init__(self, domain: str):
        if domain.startswith('http'):
            base = domain.rstrip('/')
        elif 'myshopify.com' in domain:
            base = f"https://{domain}"
        else:
            base = f"https://{domain}"
        config = SiteConfig(
            name="shopify",
            base_url=base,
            api_endpoint="/products.json",
            rate_limit=1.5,
            requires_js=False,
        )
        super().__init__(config)
        self.domain = domain

    def search(self, query: str, max_pages: int = 5) -> list[dict]:
        products = []
        with self.session():
            for page in range(1, max_pages + 1):
                url = f"{self.config.base_url}{self.config.api_endpoint}?limit=250&page={page}"
                try:
                    resp = self._get(url)
                    data = resp.json()
                    page_products = data.get('products', [])
                    if not page_products:
                        break
                    for p in page_products:
                        extracted = self.extract_product_from_api(p, self.config.base_url)
                        if extracted:
                            extracted['site_name'] = 'shopify'
                            extracted['site_subdomain'] = self.domain
                            products.append(extracted)
                except Exception:
                    break
        return products

    def extract_product_from_api(self, product: dict, base_url: str) -> Optional[dict]:
        try:
            variants = product.get('variants', [])
            if not variants:
                return None

            first_variant = variants[0]
            price = first_variant.get('price', '0')
            compare_at_price = first_variant.get('compare_at_price')

            availability = Availability.IN_STOCK
            if first_variant.get('inventory_quantity', 0) <= 0 and first_variant.get('inventory_policy') == 'deny':
                availability = Availability.OUT_OF_STOCK

            images = product.get('images', [])
            image_url = images[0].get('src') if images else None

            product_url = urljoin(base_url, f"/products/{product.get('handle')}")

            return {
                'url': product_url,
                'title': product.get('title', ''),
                'price_cents': int(float(price) * 100) if price else 0,
                'original_price_cents': int(float(compare_at_price) * 100) if compare_at_price else None,
                'currency': product.get('currency', 'ARS') or 'ARS',
                'availability': availability,
                'image_url': image_url,
                'brand': product.get('vendor'),
                'description': product.get('body_html'),
                'sku': first_variant.get('sku'),
            }
        except Exception:
            return None

    def get_product(self, product_url: str) -> Optional[dict]:
        handle = product_url.split('/products/')[-1].split('?')[0]
        with self.session():
            try:
                url = f"{self.config.base_url}{self.config.api_endpoint}/{handle}.json"
                resp = self._get(url)
                data = resp.json()
                product = data.get('product')
                if product:
                    return self.extract_product_from_api(product, self.config.base_url)
            except Exception:
                pass
        return None

    def get_available_sizes(self, product_url: str) -> list[str]:
        handle = product_url.split('/products/')[-1].split('?')[0]
        try:
            with self.session():
                url = f"{self.config.base_url}{self.config.api_endpoint}/{handle}.json"
                resp = self._get(url)
                data = resp.json()
                product = data.get('product') or {}
        except Exception:
            return []
        sizes = set()
        options = product.get('options', []) or []
        size_idx = []
        for i, opt in enumerate(options):
            name = str(opt.get('name', '')).lower()
            if 'talle' in name or 'size' in name or 'tal' in name:
                size_idx.append(i)
        for v in product.get('variants', []) or []:
            if v.get('available') is False:
                continue
            if v.get('inventory_quantity', 1) == 0 and v.get('inventory_policy') == 'deny':
                continue
            for i in size_idx:
                val = v.get(f'option{i+1}')
                if val is not None and str(val).strip():
                    sizes.add(str(val).strip())
        if not sizes:
            # fallback: option values from options named size
            for opt in options:
                name = str(opt.get('name', '')).lower()
                if 'talle' in name or 'size' in name or 'tal' in name:
                    for val in opt.get('values', []) or []:
                        sizes.add(str(val).strip())
        return sorted(sizes)
from typing import Optional
from urllib.parse import quote_plus

import httpx
from lxml import html

from .base import BaseScraper, USER_AGENTS
from ..core.models import SiteConfig, Availability


class GenericJsonLdScraper(BaseScraper):
    def __init__(self, domain: str, search_url_template: str = None):
        if domain.startswith('http'):
            base = domain.rstrip('/')
        else:
            base = f"https://{domain}"

        if search_url_template:
            search = search_url_template
        else:
            search = f"{base}/search?q={{query}}"

        config = SiteConfig(
            name="generic_jsonld",
            base_url=base,
            search_url_template=search,
            json_ld=True,
            rate_limit=2.0,
            requires_js=False,
        )
        super().__init__(config)
        self.domain = domain

    def search(self, query: str, max_pages: int = 5) -> list[dict]:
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
                    if not page_products:
                        break
                    for p in page_products:
                        extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                        if extracted:
                            extracted['site_name'] = 'generic_jsonld'
                            extracted['site_subdomain'] = self.domain
                            products.append(extracted)
                except Exception:
                    break
        return products

    def get_product(self, product_url: str) -> Optional[dict]:
        with self.session():
            try:
                resp = self._get(product_url)
                page_products = self.parse_json_ld_products(resp.text)
                for p in page_products:
                    extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                    if extracted and extracted['url'] == product_url:
                        extracted['site_name'] = 'generic_jsonld'
                        extracted['site_subdomain'] = self.domain
                        return extracted
            except Exception:
                pass
        return None
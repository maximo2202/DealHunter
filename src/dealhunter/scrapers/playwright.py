"""Optional Playwright-based scraper for JS/anti-bot stores.

Import is guarded: if playwright is not installed, PLAYWRIGHT_AVAILABLE is False
and PlaywrightScraper raises a clear ImportError when instantiated.
"""
try:
    from playwright.sync_api import sync_playwright  # type: ignore
    PLAYWRIGHT_AVAILABLE = True
except Exception:
    sync_playwright = None
    PLAYWRIGHT_AVAILABLE = False

from typing import Optional
from urllib.parse import quote_plus

from .base import BaseScraper, USER_AGENTS
from ..core.models import SiteConfig, Availability


class PlaywrightScraper(BaseScraper):
    def __init__(self, domain: str, search_url_template: str = None):
        if not PLAYWRIGHT_AVAILABLE:
            raise ImportError("playwright is not installed. Run: pip install playwright && playwright install chromium")
        if domain.startswith('http'):
            base = domain.rstrip('/')
        else:
            base = f"https://{domain}"
        search = search_url_template or f"{base}/search?q={{query}}"
        config = SiteConfig(
            name="playwright",
            base_url=base,
            search_url_template=search,
            json_ld=True,
            rate_limit=3.0,
            requires_js=True,
        )
        super().__init__(config)
        self.domain = domain

    def _render(self, url: str) -> str:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                ctx = browser.new_context(user_agent=__import__("random").choice(USER_AGENTS))
                page = ctx.new_page()
                page.goto(url, wait_until="networkidle", timeout=30000)
                html_content = page.content()
                return html_content
            finally:
                browser.close()

    def search(self, query: str, max_pages: int = 3) -> list[dict]:
        products = []
        for page in range(1, max_pages + 1):
            url = self.config.search_url_template.format(query=quote_plus(query))
            if page > 1:
                sep = '&' if '?' in url else '?'
                url = f"{url}{sep}page={page}"
            try:
                html_content = self._render(url)
                page_products = self.parse_json_ld_products(html_content)
                if not page_products:
                    break
                for p in page_products:
                    extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                    if extracted:
                        extracted['site_name'] = 'playwright'
                        extracted['site_subdomain'] = self.domain
                        products.append(extracted)
            except Exception:
                break
        return products

    def get_product(self, product_url: str) -> Optional[dict]:
        try:
            html_content = self._render(product_url)
            page_products = self.parse_json_ld_products(html_content)
            for p in page_products:
                extracted = self.extract_product_from_json_ld(p, self.config.base_url)
                if extracted and extracted['url'] == product_url:
                    extracted['site_name'] = 'playwright'
                    extracted['site_subdomain'] = self.domain
                    return extracted
        except Exception:
            pass
        return None

from .base import BaseScraper, TiendaNubeScraper
from .tiendanube import TiendaNubeScraper
from .shopify import ShopifyScraper
from .woocommerce import WooCommerceScraper
from .generic_jsonld import GenericJsonLdScraper
try:
    from .playwright import PlaywrightScraper, PLAYWRIGHT_AVAILABLE
except Exception:
    PlaywrightScraper = None
    PLAYWRIGHT_AVAILABLE = False

__all__ = [
    'BaseScraper',
    'TiendaNubeScraper',
    'ShopifyScraper',
    'WooCommerceScraper',
    'GenericJsonLdScraper',
    'PlaywrightScraper',
    'PLAYWRIGHT_AVAILABLE',
]
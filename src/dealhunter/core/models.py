from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional, Union
from pydantic import BaseModel, Field, HttpUrl, field_validator


class SiteType(str, Enum):
    TIENDANUBE = "tiendanube"
    SHOPIFY = "shopify"
    WOOCOMMERCE = "woocommerce"
    SHEIN = "shein"
    GENERIC_JSONLD = "generic_jsonld"


class Availability(str, Enum):
    IN_STOCK = "InStock"
    OUT_OF_STOCK = "OutOfStock"
    PRE_ORDER = "PreOrder"
    LIMITED = "LimitedAvailability"
    UNKNOWN = "Unknown"


class Product(BaseModel):
    url: HttpUrl
    title: str
    price_cents: int = Field(ge=0)
    original_price_cents: Optional[int] = Field(default=None, ge=0)
    discount_pct: Optional[int] = Field(default=None, ge=0, le=100)
    currency: str = "ARS"
    availability: Availability = Availability.UNKNOWN
    image_url: Optional[HttpUrl] = None
    brand: Optional[str] = None
    description: Optional[str] = None
    sku: Optional[str] = None
    scraped_at: datetime = Field(default_factory=datetime.utcnow)
    site_name: str
    site_subdomain: Optional[str] = None

    @property
    def price(self) -> Decimal:
        return Decimal(self.price_cents) / 100

    @property
    def original_price(self) -> Optional[Decimal]:
        if self.original_price_cents:
            return Decimal(self.original_price_cents) / 100
        return None

    def canonical_url(self) -> str:
        from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
        parsed = urlparse(str(self.url))
        query = parse_qs(parsed.query)
        tracking_params = {k: v for k, v in query.items() if k.startswith(('utm_', 'fbclid', 'gclid', 'ref', 'source'))}
        for k in tracking_params:
            del query[k]
        new_query = urlencode(query, doseq=True)
        return urlunparse(parsed._replace(query=new_query))


class SiteConfig(BaseModel):
    name: str
    base_url: str
    search_url_template: Optional[str] = None
    api_endpoint: Optional[str] = None
    json_ld: bool = False
    rate_limit: float = 2.0
    requires_js: bool = False
    pagination: dict = Field(default_factory=dict)
    headers: dict = Field(default_factory=dict)

    @field_validator('rate_limit')
    @classmethod
    def validate_rate_limit(cls, v: float) -> float:
        if v < 0.5:
            raise ValueError('rate_limit must be >= 0.5 seconds')
        return v


class FilterRule(BaseModel):
    id: str = ""
    query: str = ""
    synonyms: list[str] = Field(default_factory=list)
    exclude: list[str] = Field(default_factory=list)
    max_price: Optional[int] = Field(default=None, ge=0)
    min_discount_pct: Optional[int] = Field(default=None, ge=0, le=100)
    sites: list[str] = Field(default_factory=list)
    schedule: str = "0 */2 * * *"
    active: bool = True
    fuzzy: bool = False
    attrs: dict = Field(default_factory=dict)

    @field_validator('id')
    @classmethod
    def validate_id(cls, v):
        if v is None or v == '':
            return v
        import re
        if not re.match(r'^[a-z0-9-]+$', v):
            raise ValueError('id must be lowercase alphanumeric with hyphens only')
        return v


class WatchlistItem(BaseModel):
    url: HttpUrl
    rule_id: str
    last_status: Availability = Availability.UNKNOWN
    last_checked: Optional[datetime] = None
    notify_on_restock: bool = True
    added_at: datetime = Field(default_factory=datetime.utcnow)


class PriceHistoryEntry(BaseModel):
    product_url: str
    price_cents: int
    original_price_cents: Optional[int] = None
    availability: Availability
    checked_at: datetime = Field(default_factory=datetime.utcnow)


class MatchResult(BaseModel):
    product: Product
    rule: Union[FilterRule, "SearchConfig"]
    matched: bool
    match_score: float = 0.0
    matched_layers: list[str] = Field(default_factory=list)
    search_config_id: Optional[str] = None
    store_id: Optional[str] = None
    notified: bool = False
    notified_at: Optional[datetime] = None


class Condition(str, Enum):
    NEW = "NEW"
    USED = "USED"
    REFURBISHED = "REFURBISHED"
    ANY = "ANY"


class SearchStatus(str, Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


class StoreType(str, Enum):
    TIENDANUBE = "tiendanube"
    SHOPIFY = "shopify"
    WOOCOMMERCE = "woocommerce"
    GENERIC_JSONLD = "generic_jsonld"
    SHEIN = "shein"


class RunTrigger(str, Enum):
    SCHEDULED = "SCHEDULED"
    MANUAL = "MANUAL"
    TEST = "TEST"


class SearchConfig(FilterRule):
    name: str = ""
    min_price: Optional[int] = Field(default=None, ge=0)
    shipping_to_mendoza: bool = True
    condition: Condition = Condition.ANY
    sizes: Optional[list[str]] = None
    brands: Optional[list[str]] = None
    schedule_cron: str = "0 */2 * * *"
    timezone: str = "America/Argentina/Buenos_Aires"
    store_ids: Optional[list[str]] = None
    status: SearchStatus = SearchStatus.ACTIVE
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    total_matches: int = 0
    total_notifications: int = 0


class Store(BaseModel):
    id: str = ""
    name: str
    type: StoreType
    domain: str
    base_url: str
    active: bool = True
    rate_limit: float = 2.0
    config: dict = Field(default_factory=dict)
    last_scraped: Optional[datetime] = None
    error_count: int = 0

    @field_validator('rate_limit')
    @classmethod
    def validate_rate_limit(cls, v: float) -> float:
        if v < 0.5:
            raise ValueError('rate_limit must be >= 0.5 seconds')
        return v


class RunRecord(BaseModel):
    id: str = ""
    search_config_id: str
    triggered_at: datetime = Field(default_factory=datetime.utcnow)
    trigger_type: RunTrigger = RunTrigger.MANUAL
    stores_scraped: int = 0
    products_found: int = 0
    matches_found: int = 0
    matches_new: int = 0
    duration_seconds: float = 0.0
    errors: list[str] = Field(default_factory=list)


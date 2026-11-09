from typing import Optional, List
from pydantic import BaseModel
from ..core.models import SearchConfig, Store, RunRecord, SearchStatus, StoreType, RunTrigger, Condition

class SearchConfigCreate(SearchConfig):
    id: Optional[str] = None

class SearchConfigUpdate(BaseModel):
    name: Optional[str] = None
    query: Optional[str] = None
    synonyms: Optional[List[str]] = None
    exclude: Optional[List[str]] = None
    max_price: Optional[int] = None
    min_price: Optional[int] = None
    min_discount_pct: Optional[int] = None
    shipping_to_mendoza: Optional[bool] = None
    condition: Optional[Condition] = None
    sizes: Optional[List[str]] = None
    brands: Optional[List[str]] = None
    schedule_cron: Optional[str] = None
    timezone: Optional[str] = None
    store_ids: Optional[List[str]] = None
    active: Optional[bool] = None
    status: Optional[SearchStatus] = None
    fuzzy: Optional[bool] = None

class StoreCreate(Store):
    id: Optional[str] = None

class StoreUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[StoreType] = None
    domain: Optional[str] = None
    base_url: Optional[str] = None
    active: Optional[bool] = None
    rate_limit: Optional[float] = None
    config: Optional[dict] = None

class RunNowRequest(BaseModel):
    config_ids: Optional[List[str]] = None
    trigger_type: RunTrigger = RunTrigger.MANUAL

class TemplateUpdate(BaseModel):
    template: str




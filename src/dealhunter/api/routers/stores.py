from fastapi import APIRouter, Depends, HTTPException
from typing import Optional
from ..auth import require_api_key
from ..schemas import StoreCreate, StoreUpdate
from ...core.models import Store, StoreType
from ...core.storage import storage
from ...scrapers import TiendaNubeScraper, ShopifyScraper, WooCommerceScraper, GenericJsonLdScraper

router = APIRouter(prefix="/stores", tags=["stores"], dependencies=[Depends(require_api_key)])

def _to_model(orm):
    return Store(
        id=orm.store_id,
        name=orm.name,
        type=orm.type,
        domain=orm.domain,
        base_url=orm.base_url,
        active=orm.active,
        rate_limit=orm.rate_limit,
        config=orm.config or {},
        last_scraped=orm.last_scraped,
        error_count=orm.error_count or 0,
    )

@router.get("")
def list_stores(active: Optional[bool] = None):
    orms = storage.get_stores(active_only=bool(active) if active is not None else False)
    return [_to_model(o) for o in orms]

@router.post("", status_code=201)
def create_store(payload: StoreCreate):
    import re, httpx
    if not payload.id:
        base = re.sub(r'[^a-z0-9]+', '-', payload.name.lower().strip())[:50].strip('-') or "store"
        payload.id = base
        counter = 1
        existing = {o.store_id for o in storage.get_stores()}
        while payload.id in existing:
            payload.id = f"{base}-{counter}"
            counter += 1
    store = Store(**payload.model_dump())
    # Validate domain / TLS and normalize www if needed
    domain = store.domain
    base_url = store.base_url or f"https://{domain}"
    blocked = False
    try:
        with httpx.Client(timeout=10, follow_redirects=True) as c:
            r = c.get(base_url)
            if r.status_code == 403:
                blocked = True
    except Exception as e:
        msg = str(e).lower()
        if ("ssl" in msg or "handshake" in msg or "tls" in msg) and "www." not in domain:
            domain = "www." + domain
            base_url = f"https://{domain}"
            store.domain = domain
            store.base_url = base_url
            try:
                with httpx.Client(timeout=10, follow_redirects=True) as c:
                    r = c.get(base_url)
                    if r.status_code == 403:
                        blocked = True
            except Exception:
                blocked = True
        else:
            blocked = True
    if blocked:
        store.active = False
        store.config = {**(store.config or {}), "blocked": True}
    orm = storage.upsert_store(store)
    return _to_model(orm)

@router.get("/{store_id}")
def get_store(store_id: str):
    orm = storage.get_store(store_id)
    if not orm:
        raise HTTPException(404, "Not found")
    return _to_model(orm)

@router.put("/{store_id}")
def update_store(store_id: str, payload: StoreUpdate):
    orm = storage.get_store(store_id)
    if not orm:
        raise HTTPException(404, "Not found")
    cur = _to_model(orm)
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(cur, k, v)
    cur.id = store_id
    storage.upsert_store(cur)
    return _to_model(storage.get_store(store_id))

@router.delete("/{store_id}")
def delete_store(store_id: str):
    if not storage.delete_store(store_id):
        raise HTTPException(404, "Not found")
    return {"deleted": store_id}

@router.post("/{store_id}/test")
def test_store(store_id: str):
    orm = storage.get_store(store_id)
    if not orm:
        raise HTTPException(404, "Not found")
    store = _to_model(orm)
    # simple fetch base_url
    import httpx
    try:
        with httpx.Client(timeout=10, follow_redirects=True) as c:
            r = c.get(store.base_url)
            return {"ok": r.status_code < 400, "status_code": r.status_code}
    except Exception as e:
        return {"ok": False, "error": str(e)}


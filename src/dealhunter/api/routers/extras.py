from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, PlainTextResponse
import os
from ..auth import require_api_key
from ...core.storage import storage
from ...core.models import SearchConfig, Store

router = APIRouter(tags=["extras"], dependencies=[Depends(require_api_key)])

@router.get("/export")
def export_all():
    configs = [storage.orm_to_search_config(o).model_dump() for o in storage.get_search_configs()]
    stores = []
    for o in storage.get_stores():
        stores.append({"id": o.store_id, "name": o.name, "type": o.type, "domain": o.domain, "base_url": o.base_url, "active": o.active, "rate_limit": o.rate_limit, "config": o.config or {}})
    return {"search_configs": configs, "stores": stores}

@router.post("/import")
def import_all(payload: dict):
    for s in payload.get("stores", []):
        storage.upsert_store(Store(**s))
    for c in payload.get("search_configs", []):
        storage.upsert_search_config(SearchConfig(**c))
    return {"imported_configs": len(payload.get("search_configs", [])), "imported_stores": len(payload.get("stores", []))}

@router.get("/dashboard", response_class=HTMLResponse)
def dashboard():
    return """<!DOCTYPE html><html><head><title>DealHunter</title></head><body>
    <h1>DealHunter Dashboard</h1>
    <pre id="out"></pre>
    <script>
    fetch('/stats', {headers:{'X-API-Key': localStorage.getItem('key')||''}}).then(r=>r.json()).then(d=>{document.getElementById('out').textContent=JSON.stringify(d,null,2)});
    </script></body></html>"""

@router.post("/cleanup-test-data")
def cleanup_test_data():
    removed_stores = []
    removed_searches = []
    for s in storage.get_stores():
        if s.store_id.startswith(("test-", "local-")) or s.name.lower().startswith("test"):
            storage.delete_store(s.store_id)
            removed_stores.append(s.store_id)
    for c in storage.get_search_configs():
        if c.rule_id.startswith(("test-", "local-")) or (c.name or "").lower().startswith("test"):
            storage.delete_search_config(c.rule_id)
            removed_searches.append(c.rule_id)
    # remove orphan matches (config no longer exists)
    removed_matches = 0
    valid = {c.rule_id for c in storage.get_search_configs()}
    with storage.session() as s:
        from ...core.storage import MatchORM
        from sqlalchemy import select, delete
        if valid:
            orphans = list(s.execute(select(MatchORM).where(MatchORM.search_config_id.notin_(valid))).scalars().all())
        else:
            orphans = list(s.execute(select(MatchORM)).scalars().all())
        for m in orphans:
            s.delete(m)
            removed_matches += 1
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
    except Exception:
        pass
    return {"removed_stores": removed_stores, "removed_searches": removed_searches, "removed_matches": removed_matches}

@router.get("/metrics", response_class=PlainTextResponse)
def metrics():
    with storage.session() as s:
        from ...core.storage import ProductORM, MatchORM
        from sqlalchemy import select, func
        p = s.execute(select(func.count(ProductORM.id))).scalar() or 0
        m = s.execute(select(func.count(MatchORM.id))).scalar() or 0
    return f"dealhunter_products_total {p}\ndealhunter_matches_total {m}\n"


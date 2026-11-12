from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from ..auth import require_api_key
from ...core.storage import storage
from ..schemas import RunNowRequest
from ..services.runner import run_search_config
from ...core.models import RunTrigger

router = APIRouter(prefix="/runs", tags=["runs"], dependencies=[Depends(require_api_key)])

# In-memory lock to prevent overlapping runs per config
_running_configs: set[str] = set()

def _to_dict(orm):
    return {
        "id": orm.id,
        "run_id": orm.run_id,
        "search_config_id": orm.search_config_id,
        "triggered_at": orm.triggered_at,
        "trigger_type": orm.trigger_type,
        "stores_scraped": orm.stores_scraped,
        "products_found": orm.products_found,
        "matches_found": orm.matches_found,
        "matches_new": orm.matches_new,
        "duration_seconds": orm.duration_seconds,
        "errors": orm.errors or [],
    }

@router.get("")
def list_runs(config_id: Optional[str] = None, limit: int = Query(50, le=500)):
    orms = storage.get_runs(search_config_id=config_id, limit=limit)
    return [_to_dict(o) for o in orms]

@router.post("/run-once")
def run_once(payload: RunNowRequest):
    from ...core.storage import storage as st
    configs = []
    if payload.config_ids:
        for cid in payload.config_ids:
            orm = st.get_search_config(cid)
            if orm:
                configs.append(st.orm_to_search_config(orm))
    else:
        for orm in st.get_search_configs(active_only=True):
            configs.append(st.orm_to_search_config(orm))
    results = []
    for c in configs:
        if c.id in _running_configs:
            results.append({"config_id": c.id, "skipped": True, "reason": "already running", "matches_found": 0, "stores_scraped": 0, "duration_seconds": 0.0})
            continue
        _running_configs.add(c.id)
        try:
            run = run_search_config(c, trigger_type=payload.trigger_type)
            results.append({"config_id": c.id, "matches_found": run.matches_found, "stores_scraped": run.stores_scraped, "duration_seconds": run.duration_seconds})
        finally:
            _running_configs.discard(c.id)
    return {"runs": results}


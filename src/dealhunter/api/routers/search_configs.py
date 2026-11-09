from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from ..auth import require_api_key
from ..schemas import SearchConfigCreate, SearchConfigUpdate
from ...core.models import SearchConfig, SearchStatus
from ...core.storage import storage

router = APIRouter(prefix="/search-configs", tags=["search-configs"], dependencies=[Depends(require_api_key)])

def _to_model(orm):
    return storage.orm_to_search_config(orm)

@router.get("")
def list_configs(active: Optional[bool] = None, status: Optional[str] = None):
    orms = storage.get_search_configs(active_only=bool(active) if active is not None else False, status=status)
    return [_to_model(o) for o in orms]

@router.post("", status_code=201)
def create_config(payload: SearchConfigCreate):
    import re
    if not payload.id:
        base = re.sub(r'[^a-z0-9]+', '-', (payload.name or payload.query).lower().strip())[:50].strip('-') or "config"
        payload.id = base
        counter = 1
        existing = {o.rule_id for o in storage.get_search_configs()}
        while payload.id in existing:
            payload.id = f"{base}-{counter}"
            counter += 1
    sc = SearchConfig(**payload.model_dump())
    orm = storage.upsert_search_config(sc)
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
    except Exception:
        pass
    return _to_model(orm)

@router.get("/{config_id}")
def get_config(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    return _to_model(orm)

@router.put("/{config_id}")
def update_config(config_id: str, payload: SearchConfigUpdate):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    cur = _to_model(orm)
    data = payload.model_dump(exclude_none=True)
    for k, v in data.items():
        setattr(cur, k, v)
    if 'active' in data:
        cur.status = SearchStatus.ACTIVE if data['active'] else SearchStatus.PAUSED
    cur.id = config_id
    cur.updated_at = __import__("datetime").datetime.utcnow()
    storage.upsert_search_config(cur)
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
    except Exception:
        pass
    return _to_model(storage.get_search_config(config_id))

@router.delete("/{config_id}")
def delete_config(config_id: str):
    if not storage.delete_search_config(config_id):
        raise HTTPException(404, "Not found")
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
    except Exception:
        pass
    return {"deleted": config_id}

@router.post("/{config_id}/toggle")
def toggle_config(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    cur = _to_model(orm)
    cur.active = not cur.active
    cur.status = SearchStatus.ACTIVE if cur.active else SearchStatus.PAUSED
    storage.upsert_search_config(cur)
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
    except Exception:
        pass
    return _to_model(storage.get_search_config(config_id))

@router.post("/{config_id}/pause")
def pause_config(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    cur = _to_model(orm)
    cur.active = False
    cur.status = SearchStatus.PAUSED
    storage.upsert_search_config(cur)
    return _to_model(storage.get_search_config(config_id))

@router.post("/{config_id}/complete")
def complete_config(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    cur = _to_model(orm)
    cur.active = False
    cur.status = SearchStatus.COMPLETED
    storage.upsert_search_config(cur)
    return _to_model(storage.get_search_config(config_id))

@router.post("/{config_id}/run-now")
def run_now(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        raise HTTPException(404, "Not found")
    config = _to_model(orm)
    from ..services.runner import run_search_config
    from ...core.models import RunTrigger
    run = run_search_config(config, trigger_type=RunTrigger.MANUAL)
    return {"run_id": None, "matches_found": run.matches_found, "stores_scraped": run.stores_scraped, "duration_seconds": run.duration_seconds}


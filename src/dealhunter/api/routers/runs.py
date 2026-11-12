import threading
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from typing import Optional
from ..auth import require_api_key
from ...core.storage import storage
from ..schemas import RunNowRequest
from ..services.runner import run_search_config
from ...core.models import RunTrigger

router = APIRouter(prefix="/runs", tags=["runs"], dependencies=[Depends(require_api_key)])

# In-memory lock to prevent overlapping runs per config
_running_configs: set[str] = set()
_running_lock = threading.Lock()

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
def run_once(payload: RunNowRequest, background_tasks: BackgroundTasks):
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

    started = []
    skipped = []
    for c in configs:
        with _running_lock:
            if c.id in _running_configs:
                skipped.append(c.id)
                continue
            _running_configs.add(c.id)

        def _worker(cfg, trigger):
            try:
                run_search_config(cfg, trigger_type=trigger)
            except Exception as e:
                from loguru import logger
                logger.error(f"Background run failed {cfg.id}: {e}")
            finally:
                with _running_lock:
                    _running_configs.discard(cfg.id)

        t = threading.Thread(target=_worker, args=(c, payload.trigger_type), daemon=True)
        t.start()
        started.append(c.id)
    return {"started": started, "skipped": skipped}


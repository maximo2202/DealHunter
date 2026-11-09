from fastapi import APIRouter, Depends
from ..auth import require_api_key
from ...core.storage import storage
from sqlalchemy import select, func
from ...core.storage import ProductORM, MatchORM, StoreORM, SearchConfigORM, RunORM

router = APIRouter(prefix="/stats", tags=["stats"], dependencies=[Depends(require_api_key)])

@router.get("")
def global_stats():
    with storage.session() as s:
        total_products = s.execute(select(func.count(ProductORM.id))).scalar() or 0
        total_matches = s.execute(select(func.count(MatchORM.id))).scalar() or 0
        total_stores = s.execute(select(func.count(StoreORM.id))).scalar() or 0
        total_configs = s.execute(select(func.count(SearchConfigORM.id))).scalar() or 0
        active_configs = s.execute(select(func.count(SearchConfigORM.id)).where(SearchConfigORM.active == True)).scalar() or 0
        total_runs = s.execute(select(func.count(RunORM.id))).scalar() or 0
    return {
        "total_products": total_products,
        "total_matches": total_matches,
        "total_stores": total_stores,
        "total_configs": total_configs,
        "active_configs": active_configs,
        "total_runs": total_runs,
    }

@router.get("/config/{config_id}")
def config_stats(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm:
        from fastapi import HTTPException
        raise HTTPException(404, "Not found")
    m = storage.get_matches(config_id=config_id, limit=10000)
    return {"config_id": config_id, "total_matches": orm.total_matches, "matches_recorded": len(m), "last_run": orm.last_run, "next_run": orm.next_run, "total_notifications": orm.total_notifications}

@router.get("/store/{store_id}")
def store_stats(store_id: str):
    orm = storage.get_store(store_id)
    if not orm:
        from fastapi import HTTPException
        raise HTTPException(404, "Not found")
    m = storage.get_matches(store_id=store_id, limit=10000)
    return {"store_id": store_id, "name": orm.name, "error_count": orm.error_count, "last_scraped": orm.last_scraped, "matches_recorded": len(m)}


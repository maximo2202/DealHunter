import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from .routers import search_configs, stores, matches, runs, stats, logs, notifications, system, extras
from ..core.storage import storage
from ..core.models import SearchConfig, RunTrigger
from .services.runner import run_search_config
from ..scrapers import *  # noqa

scheduler = None

def _job(config_id: str):
    orm = storage.get_search_config(config_id)
    if not orm or not orm.active:
        return
    config = storage.orm_to_search_config(orm)
    try:
        run_search_config(config, trigger_type=RunTrigger.SCHEDULED)
    except Exception as e:
        logger.error(f"Scheduled run failed {config_id}: {e}")

def _sync_scheduler():
    if scheduler is None:
        return
    # remove all
    for job in scheduler.get_jobs():
        scheduler.remove_job(job.id)
    for orm in storage.get_search_configs(active_only=True):
        try:
            trigger = CronTrigger.from_crontab(orm.schedule or "0 */2 * * *", timezone=orm.timezone or "UTC")
            scheduler.add_job(_job, trigger, args=[orm.rule_id], id=f"cfg_{orm.rule_id}", replace_existing=True)
        except Exception as e:
            logger.error(f"Failed schedule {orm.rule_id}: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.executors.pool import ThreadPoolExecutor
    disable = os.getenv("DEALHUNTER_DISABLE_SCHEDULER", "").lower() in ("1", "true", "yes")
    if disable:
        scheduler = None
        logger.info("Internal scheduler disabled (DEALHUNTER_DISABLE_SCHEDULER)")
    else:
        scheduler = BackgroundScheduler(executors={"default": ThreadPoolExecutor(int(os.getenv("MAX_CONCURRENT_SCRAPERS", "2")))}, timezone="UTC")
        scheduler.start()
        _sync_scheduler()
    # Seed stores from stores_seed.json (only those not already present)
    try:
        import json as _json
        seed_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "stores_seed.json")
        if os.path.exists(seed_path):
            with open(seed_path) as _f:
                _seed = _json.load(_f)
            existing_ids = {s.store_id for s in storage.get_stores()}
            from ..core.models import Store
            added = 0
            for _s in _seed.get("stores", []):
                if _s.get("id") in existing_ids:
                    continue
                try:
                    storage.upsert_store(Store(**_s))
                    existing_ids.add(_s.get("id"))
                    added += 1
                except Exception as _e:
                    logger.warning(f"Seed store failed {_s.get('id')}: {_e}")
            if added:
                logger.info(f"Seeded {added} stores from stores_seed.json")
    except Exception as _e:
        logger.warning(f"Store seeding failed: {_e}")
    if os.getenv("DATABASE_URL") and not os.getenv("DEALHUNTER_API_KEY"):
        logger.warning("DEALHUNTER_API_KEY is empty; API is unprotected in production")
    logger.info("DealHunter API started")
    yield
    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            pass

app = FastAPI(title="DealHunter API", lifespan=lifespan)

_WEB_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")
if os.path.isdir(_WEB_DIR):
    app.mount("/ui", StaticFiles(directory=_WEB_DIR, html=True), name="ui")

@app.get("/")
def root():
    return RedirectResponse(url="/ui/")

app.include_router(system.router)
app.include_router(search_configs.router)
app.include_router(stores.router)
app.include_router(matches.router)
app.include_router(runs.router)
app.include_router(stats.router)
app.include_router(logs.router)
app.include_router(notifications.router)
app.include_router(extras.router)

# sync scheduler when configs change? best-effort: re-sync on startup only; endpoints can call
@app.post("/scheduler/resync", dependencies=[])
def resync():
    _sync_scheduler()
    return {"ok": True}




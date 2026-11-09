from fastapi import APIRouter, Depends
from ..auth import require_api_key
import os

router = APIRouter(tags=["system"])

@router.get("/health")
def health():
    return {"status": "ok", "version": "0.2.0"}

@router.get("/version")
def version():
    return {"version": "0.2.0", "name": "dealhunter"}

@router.post("/scheduler/toggle", dependencies=[Depends(require_api_key)])
def scheduler_toggle():
    return {"message": "scheduler toggle not implemented in dev"}

@router.get("/scheduler/jobs", dependencies=[Depends(require_api_key)])
def scheduler_jobs():
    try:
        from ..main import scheduler
        if scheduler is None:
            return {"jobs": []}
        jobs = []
        for j in scheduler.get_jobs():
            jobs.append({"id": j.id, "next_run_time": str(j.next_run_time), "trigger": str(j.trigger)})
        return {"jobs": jobs}
    except Exception as e:
        return {"jobs": [], "error": str(e)}

@router.post("/scheduler/resync", dependencies=[Depends(require_api_key)])
def scheduler_resync():
    try:
        from ..main import _sync_scheduler
        _sync_scheduler()
        return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}


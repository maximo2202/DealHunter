from fastapi import APIRouter, Depends, Query
from typing import Optional
from ..auth import require_api_key
from ..deps import LOG_PATH

router = APIRouter(prefix="/logs", tags=["logs"], dependencies=[Depends(require_api_key)])

@router.get("")
def get_logs(lines: int = Query(100, le=1000), level: Optional[str] = None):
    if not LOG_PATH.exists():
        return {"lines": []}
    all_lines = LOG_PATH.read_text(encoding="utf-8", errors="replace").splitlines()
    tail = all_lines[-lines:]
    if level:
        tail = [l for l in tail if level.upper() in l.upper()]
    return {"lines": tail}


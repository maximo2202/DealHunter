from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional
from datetime import datetime
from ..auth import require_api_key
from ...core.storage import storage

router = APIRouter(prefix="/matches", tags=["matches"], dependencies=[Depends(require_api_key)])

def _to_dict(orm):
    return {
        "id": orm.id,
        "search_config_id": orm.search_config_id,
        "store_id": orm.store_id,
        "product_url": orm.product_url,
        "title": orm.title,
        "price_cents": orm.price_cents,
        "original_price_cents": orm.original_price_cents,
        "discount_pct": orm.discount_pct,
        "currency": orm.currency,
        "availability": orm.availability,
        "image_url": orm.image_url,
        "brand": orm.brand,
        "notified": orm.notified,
        "notified_at": orm.notified_at,
        "matched_at": orm.matched_at,
        "match_score": orm.match_score,
        "matched_layers": orm.matched_layers or [],
    }

@router.get("")
def list_matches(config_id: Optional[str] = None, store_id: Optional[str] = None, since: Optional[datetime] = None, limit: int = Query(50, le=500)):
    orms = storage.get_matches(config_id=config_id, store_id=store_id, since=since, limit=limit)
    return [_to_dict(o) for o in orms]

@router.delete("")
def delete_matches(config_id: Optional[str] = None):
    n = storage.delete_matches(config_id=config_id)
    return {"deleted": n}

@router.get("/{match_id}")
def get_match(match_id: int):
    # simple search
    for o in storage.get_matches(limit=10000):
        if o.id == match_id:
            return _to_dict(o)
    raise HTTPException(404, "Not found")

@router.delete("/{match_id}")
def delete_match(match_id: int):
    if not storage.delete_match(match_id):
        raise HTTPException(404, "Not found")
    return {"deleted": match_id}


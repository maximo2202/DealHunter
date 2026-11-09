from fastapi import APIRouter, Depends, HTTPException
from ..auth import require_api_key
from ..deps import get_template, set_template
from ..schemas import TemplateUpdate
from jinja2 import Template

router = APIRouter(prefix="/notification-template", tags=["notifications"], dependencies=[Depends(require_api_key)])

@router.get("")
def get_template_route():
    return {"template": get_template()}

@router.put("")
def put_template(payload: TemplateUpdate):
    set_template(payload.template)
    return {"updated": True}

@router.post("/preview")
def preview_template():
    tmpl = Template(get_template())
    sample = {
        "config": type("C", (), {"name": "Botines Nike 42"})(),
        "product": type("P", (), {"title": "Nike Botines Phantom", "price_cents": 9500000, "original_price_cents": 12000000, "discount_pct": 21, "store_name": "Forever", "availability": "InStock", "url": "https://example.com/p"})(),
        "run": type("R", (), {"timestamp": __import__("datetime").datetime.utcnow()})(),
        "unsubscribe_url": "#",
        "dashboard_url": "#",
    }
    return {"html": tmpl.render(**sample)}


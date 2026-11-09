import os
from pathlib import Path
from ..core.storage import storage, Storage

DATA_DIR = Path(os.getenv("DEALHUNTER_DATA_DIR", "data"))
TEMPLATE_PATH = DATA_DIR / "email_template.html"
LOG_PATH = Path(os.getenv("DEALHUNTER_LOG_PATH", "logs/dealhunter.log"))

DEFAULT_TEMPLATE = """<!DOCTYPE html>
<html>
<body style="font-family: system-ui, sans-serif; max-width: 600px; margin: 0 auto;">
  <h2 style="color: #2563eb;">DealHunter - {{ config.name }}</h2>
  <h3>{{ product.title }}</h3>
  <p style="font-size: 24px; font-weight: bold; color: #16a34a;">
    ${{ (product.price_cents / 100) | int }}
  </p>
  <a href="{{ product.url }}" style="display:inline-block;padding:12px 24px;background:#2563eb;color:white;text-decoration:none;border-radius:6px;">Ver y comprar</a>
</body>
</html>
"""
def get_template() -> str:
    if TEMPLATE_PATH.exists():
        return TEMPLATE_PATH.read_text(encoding="utf-8")
    return DEFAULT_TEMPLATE

def set_template(content: str):
    TEMPLATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    TEMPLATE_PATH.write_text(content, encoding="utf-8")



import os, httpx
from loguru import logger

NTFY_URL = os.getenv("DEALHUNTER_NTFY_URL", "")  # e.g. https://ntfy.sh/dealhunter-xxx

def send_push(title: str, message: str, url: str | None = None) -> bool:
    if not NTFY_URL:
        return False
    try:
        headers = {"Title": title}
        if url:
            headers["Click"] = url
        with httpx.Client(timeout=10) as c:
            r = c.post(NTFY_URL, content=message.encode(), headers=headers)
            return r.status_code < 300
    except Exception as e:
        logger.error(f"ntfy failed: {e}")
        return False

import os
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

EXPECTED = os.getenv("DEALHUNTER_API_KEY", "")

def require_api_key(key: str = Security(api_key_header)):
    if not EXPECTED:
        return True
    if key != EXPECTED:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return True



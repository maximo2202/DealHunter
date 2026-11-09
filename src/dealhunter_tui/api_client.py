import httpx
from .config import API_URL, API_KEY

class ApiClient:
    def __init__(self):
        self.client = httpx.AsyncClient(base_url=API_URL, headers={"X-API-Key": API_KEY}, timeout=30.0)

    async def get(self, path, **kw):
        r = await self.client.get(path, **kw)
        r.raise_for_status()
        return r.json()

    async def post(self, path, json=None):
        r = await self.client.post(path, json=json)
        r.raise_for_status()
        return r.json()

    async def put(self, path, json=None):
        r = await self.client.put(path, json=json)
        r.raise_for_status()
        return r.json()

    async def delete(self, path):
        r = await self.client.delete(path)
        r.raise_for_status()
        return r.json() if r.content else {}

    async def close(self):
        await self.client.aclose()

import os, yaml, httpx

API_URL = os.getenv("DEALHUNTER_API_URL", "http://127.0.0.1:8080").rstrip("/")
API_KEY = os.getenv("DEALHUNTER_API_KEY", "")
FILTERS = os.getenv("FILTERS_FILE", "config/filters.yaml")

def main():
    with open(FILTERS) as f:
        data = yaml.safe_load(f) or {}
    rules = data.get("filters", [])
    headers = {"X-API-Key": API_KEY}
    with httpx.Client(base_url=API_URL, headers=headers, timeout=30) as c:
        for r in rules:
            payload = {
                "id": r.get("id"),
                "name": r.get("id"),
                "query": r["query"],
                "synonyms": r.get("synonyms", []),
                "exclude": r.get("exclude", []),
                "max_price": r["max_price"],
                "min_discount_pct": r.get("min_discount_pct"),
                "schedule_cron": r.get("schedule", "0 */2 * * *"),
                "store_ids": None,
                "active": r.get("active", True),
            }
            try:
                c.post("/search-configs", json=payload).raise_for_status()
                print("migrated", r.get("id"))
            except Exception as e:
                print("failed", r.get("id"), e)

if __name__ == "__main__":
    main()

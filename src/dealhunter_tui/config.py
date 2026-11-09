import os

API_URL = os.getenv("DEALHUNTER_API_URL", "http://127.0.0.1:8080").rstrip("/")
API_KEY = os.getenv("DEALHUNTER_API_KEY", "")

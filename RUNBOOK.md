# DealHunter Pro — Runbook (local y amigos)

## Arranque (Windows)
```powershell
$env:PYTHONPATH='src'
py -m uvicorn dealhunter.api.main:app --host 0.0.0.0 --port 8080
```
Abrir: http://localhost:8080 (redirige a /ui/)

## Variables de entorno (.env por instancia)
```powershell
$env:DEALHUNTER_API_KEY="tu-api-key"
$env:DEALHUNTER_EMAIL_USER="tu@gmail.com"
$env:DEALHUNTER_EMAIL_PASS="app-password"
$env:DEALHUNTER_EMAIL_TO="destino@gmail.com"
$env:DEALHUNTER_DB_PATH="data/deals.db"
$env:DEALHUNTER_NTFY_URL="https://ntfy.sh/tu-canal"   # opcional
```

## Túnel HTTPS para celu (Cloudflare)
```powershell
cloudflared tunnel --url http://localhost:8080
```
Usar la URL https generada. Instalar PWA desde el navegador del celu (manifest incluido).

## Scheduler
- Cada SearchConfig tiene su cron (schedule_cron). Se resincroniza al crear/editar/borrar.
- Forzar resync: `POST /scheduler/resync`.
- Ver jobs: `GET /scheduler/jobs`.

## Limpieza de datos de prueba
`POST /cleanup-test-data` (borra stores/searches cuyo id o nombre empieza con test-/local-).

## Playwright (opcional, tiendas con JS/anti-bot)
```powershell
py -m pip install "dealhunter[playwright]"
py -m playwright install chromium
```
Crear tienda con type `playwright` y search_url_template.

## Decisiones
- Offline-first completo (IndexedDB + cola de sync).
- Estilo: Bootstrap 5 via CDN + CSS propio mínimo.
- Cada amigo hostea su propia instancia (.env por instancia).
- Email: credenciales por instancia via .env (no compartida).

## Deploy (Render Free + Postgres externo)
Variables de entorno en Render:
```text
DATABASE_URL=postgresql://user:pass@host:5432/dbname?sslmode=require
DEALHUNTER_API_KEY=<clave-segura>
MAX_CONCURRENT_SCRAPERS=1
PYTHONPATH=src
DEALHUNTER_DISABLE_SCHEDULER=1
```

Configuración Render:
- Web Service, Python.
- Build: `pip install -r requirements.txt`
- Start: `uvicorn dealhunter.api.main:app --host 0.0.0.0 --port $PORT`
- Health Check: `/health`

Cron externo (cron-job.org/GitHub Actions):
```text
POST https://tu-app.onrender.com/search-configs/{id}/run-now
Header: X-API-Key: <clave>
```
Agregar 2-3 retries por cold start. Runs sugeridos: 17:00 y 19:00 hora local.

Migración de datos (opcional): exportar con `/export`, importar en Render con `/import`.

Seguridad: no commitear secretos; API key obligatoria en Render; CORS no necesario (mismo dominio).

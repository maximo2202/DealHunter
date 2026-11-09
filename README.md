# DealHunter

Sistema personal para rastrear ofertas en tiendas online y alertar por email.

## Características

- **Tiendas soportadas**: TiendaNube (JSON-LD nativo), Shopify (/products.json API), WooCommerce (/wp-json/wc/store/v1/products), Shein (requiere Playwright), Genérico JSON-LD
- **Filtros flexibles**: Palabras obligatorias, sinónimos, exclusiones, precio máximo, descuento mínimo, fuzzy matching
- **Alertas**: Email (Gmail SMTP) para matches, restocks y drops nuevos
- **Scheduler**: Cada regla tiene su propio cron, máx 2 concurrentes
- **CLI**: Gestión completa via `dealhunter` command
- **Storage**: SQLite local con histórico de precios y deduplicación

## Instalación

```bash
# Clonar e instalar dependencias
pip install -e .
playwright install chromium

# Copiar config de ejemplo
cp config/filters.yaml.example config/filters.yaml
# Editar config/filters.yaml con tus reglas
# Editar variables de entorno para email (ver abajo)
```

## Configuración

### Variables de entorno (email)

```bash
export DEALHUNTER_EMAIL_USER="tu@gmail.com"
export DEALHUNTER_EMAIL_PASS="tu-app-password-gmail"
export DEALHUNTER_EMAIL_TO="destino@gmail.com"
```

> **Gmail App Password**: https://myaccount.google.com/apppasswords (no usar password normal)

### Reglas (`config/filters.yaml`)

```yaml
filters:
  - id: "nike-botines-120k"
    query: "nike botines"
    synonyms: ["botin", "futbol"]
    exclude: ["niño", "infantil", "replica"]
    max_price: 12000000
    min_discount_pct: 10
    sites: ["tiendanube:deportes-ya", "shopify:tienda-mia"]
    schedule: "0 */2 * * *"
    active: true
    fuzzy: false
```

**Campos**:
- `id`: identificador único (lowercase, hyphens)
- `query`: palabras obligatorias (AND, case-insensitive, orden libre)
- `synonyms` (querys secundarias): al menos una debe aparecer (obligatorio, OR; si ninguna aparece se descarta)
- `exclude`: si aparece alguno → descarta (opcional)
- `max_price`: centavos (ej: 12000000 = $120.000)
- `min_discount_pct`: descuento mínimo % (opcional)
- `sites`: lista de `tipo:subdominio` (ej: `tiendanube:deportes-ya`, `shopify:mi-tienda`, `woocommerce:misitio.com`)
- `schedule`: cron UTC (ej: `0 */2 * * *` = cada 2 horas)
- `active`: true/false
- `fuzzy`: matching fuzzy Levenshtein ≥85% (opcional)

### Tiendas (`config/sites.yaml`)

Preconfigurado para TiendaNube, Shopify, WooCommerce, Shein, Genérico JSON-LD.

## Uso CLI

```bash
# Reglas
dealhunter add "nike botines" --max-price 12000000 --sites "tiendanube:shop1,shopify:shop2" --schedule "0 */2 * * *"
dealhunter list
dealhunter test "nike botines" --sites "tiendanube:shop1,shopify:shop2" --max-price 12000000 --max-pages 3
dealhunter remove nike-botines-120k

# Watchlist (restock alerts)
dealhunter watchlist-add "https://shop.mitiendanube.com/producto/xyz" --rule nike-botines-120k
dealhunter watchlist-list
dealhunter watchlist-remove "https://shop.mitiendanube.com/producto/xyz"

# Base de datos
dealhunter products --limit 20 --days 7
dealhunter stats
dealhunter clean --days 90 --dry-run
dealhunter clean --days 90 --no-dry-run

# Validar config
dealhunter validate-config

# Ejecución única
dealhunter run-once --rule nike-botines-120k
dealhunter run-once  # todas las reglas activas
```

## Ejecución continua

### Desarrollo / Test
```bash
python -m dealhunter
```

### Producción (Windows Task Scheduler)

```powershell
# Opción 1: Script automático (requiere PowerShell como Admin)
.\deploy_windows.ps1 -Action Install -EmailUser "tu@gmail.com" -EmailPass "apppassword" -EmailTo "alertas@gmail.com"

# Opción 2: Manual
# 1. Abrir Task Scheduler (taskschd.msc)
# 2. Create Task → Triggers: "At startup", "On idle"
# 3. Actions: Start program: python.exe
#    Arguments: -m dealhunter
#    Start in: C:\ruta\a\dealhunter
```

### Producción (Linux/WSL systemd)

```ini
# /etc/systemd/system/dealhunter.service
[Unit]
Description=DealHunter
After=network.target

[Service]
Type=simple
User=tu_usuario
WorkingDirectory=/ruta/a/dealhunter
Environment=DEALHUNTER_EMAIL_USER=...
Environment=DEALHUNTER_EMAIL_PASS=...
Environment=DEALHUNTER_EMAIL_TO=...
ExecStart=/usr/bin/python3 -m dealhunter
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now dealhunter
```

### Oracle Cloud / VPS Deployment

```bash
# En la VM (como root)
wget https://raw.githubusercontent.com/tu-user/dealhunter/main/setup_oracle_cloud.sh
chmod +x setup_oracle_cloud.sh
./setup_oracle_cloud.sh

# Luego editar /etc/systemd/system/dealhunter.service con tus credenciales
# systemctl start dealhunter
```

## Estructura del proyecto

```
dealhunter/
├── config/
│   ├── filters.yaml          # Tus reglas (crear desde .example)
│   └── sites.yaml            # Catálogo de tiendas
├── src/
│   ├── core/
│   │   ├── models.py         # Pydantic models
│   │   ├── storage.py        # SQLite + SQLAlchemy
│   │   └── engine.py         # Matching engine (6 capas)
│   ├── scrapers/
│   │   ├── base.py           # Base scraper con httpx + rate limit
│   │   ├── tiendanube.py     # Scraper TiendaNube (JSON-LD)
│   │   ├── shopify.py        # Scraper Shopify (/products.json)
│   │   ├── woocommerce.py    # Scraper WooCommerce (Store API)
│   │   └── generic_jsonld.py # Scraper genérico JSON-LD
│   ├── notifiers/
│   │   └── email.py          # Gmail SMTP
│   ├── scheduler.py          # APScheduler
│   ├── cli.py                # Typer CLI
│   └── main.py               # Orquestador principal
├── data/deals.db             # SQLite (auto)
├── logs/dealhunter.log       # Logs rotativos (10MB, 30 días)
├── deploy_windows.py         # Windows Task Scheduler installer
├── deploy_windows.ps1        # PowerShell wrapper
├── dealhunter.service        # Systemd service file
├── setup_oracle_cloud.sh     # Oracle Cloud / Linux setup
├── pyproject.toml
└── README.md
```

## Matching Engine (6 capas)

1. **Required words**: Todas las palabras del `query` deben estar en el título
2. **Secondary (OR)**: Al menos 1 query secundaria presente (obligatorio, suma score)
3. **Exclude**: Cualquier palabra de `exclude` → descarta
4. **Price**: `price_cents <= max_price`
5. **Discount** (opcional): `discount_pct >= min_discount_pct`
6. **Fuzzy** (opcional): Levenshtein ≥ 85% para typos

## Precios

Siempre en **centavos** (enteros). $123.456 → `12345600`. Sin floats.

## Deduplicación

Por URL canónica (sin query params tracking: `utm_*`, `fbclid`, `gclid`, `ref`, `source`, `aff`).

## Histórico de precios

Tabla `price_history` para detectar "nueva baja histórica" y caídas de precio.

## Rate limits

Conservadores: 1.5-3 seg entre requests, máx 2 scrapers concurrentes (configurable en `sites.yaml`).

## User-Agent rotation

Lista de 20+ UAs reales rotados por request.

## Licencia

Uso personal.
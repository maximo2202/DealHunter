# DealHunter Pro - Guía de Usuario

## Inicio rápido
1. Configurar `.env` con credenciales Gmail y API key.
2. Iniciar API: `uvicorn dealhunter.api.main:app --host 0.0.0.0 --port 8080`
3. Ejecutar TUI: `dealhunter-tui` (o `python -m dealhunter_tui`)

## Gestión
- Tiendas: pantalla 4, agregar dominios.
- Búsquedas: pantalla 2, crear/editar, cron personalizado.
- Matches: pantalla 3.
- Template email: pantalla 7.

## Backup
`python tools/backup_db.py` (cron diario sugerido).

## Deploy Oracle
Ver `deploy_oracle.sh`.

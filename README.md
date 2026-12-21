# TRIA

Aplicación de registro, control de acceso y agendamiento de estudiantes del Politécnico Santiago Mariño.

El protocolo del proyecto está en https://claude.ai/artifact/CsQ4TARRABuy2bvDcdWViN y las decisiones y reglas por defecto en [`docs/decisiones.md`](docs/decisiones.md).

## Estado

- **Paso 1, base de datos:** tablas `escuelas`, `estudiantes`, `citas` y `registros_acceso`, creadas con Alembic.
- **Paso 2, control de acceso:** `POST /acceso/validar` valida el carné por NFC, código de barras o app, y registra cada intento.
- **Estructura lista, lógica pendiente:** registro (paso 3), enlace seguro (paso 4), citas (paso 5). Sus endpoints responden 501 y tienen su lugar en el código.
- **Pendiente:** interfaz web (paso 6) y carné digital con documentación (paso 7).

## Puesta en marcha

```bash
docker compose up -d                                  # PostgreSQL en localhost:5432
python -m venv .venv
source .venv/bin/activate                             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head                                  # crea las tablas
uvicorn app.main:app --reload                         # API en http://localhost:8000/docs
docker compose exec db createdb -U tria tria_test     # base de pruebas (una vez)
python -m pytest                                      # pruebas
```

Las pruebas usan `tria_test` (o `TEST_DATABASE_URL`), borran y recrean sus tablas, y cada prueba se revierte. No tocan la base de desarrollo.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/main.py` | Instancia de FastAPI, routers y `/health` |
| `app/config.py` | Variables de entorno (`DATABASE_URL`, `SECRET_KEY`, `ENLACE_EXPIRA_MINUTOS`) |
| `app/database.py` | Engine, sesión por petición y base declarativa |
| `app/models.py` | Escuelas, estudiantes, citas y registros de acceso |
| `app/routers/registro.py` | Registro: QR, formulario y enlace (pendiente) |
| `app/routers/citas.py` | Citas y vista de jefes de escuela (pendiente) |
| `app/routers/acceso.py` | Endpoint de validación de acceso |
| `app/services/verificacion.py` | Lógica de validación de la credencial |
| `app/services/enlaces.py` | Enlace seguro con vencimiento (pendiente) |
| `app/templates/` | Plantilla base de las pantallas web (paso 6) |
| `migrations/` | Migraciones de Alembic |
| `tests/` | Pruebas automatizadas |
| `docs/decisiones.md` | Decisiones, reglas por defecto y puntos pendientes |

# TRIA

Aplicación de registro, control de acceso y agendamiento de estudiantes del Politécnico Santiago Mariño.

El protocolo del proyecto está en https://claude.ai/artifact/CsQ4TARRABuy2bvDcdWViN y las decisiones y reglas en [`docs/decisiones.md`](docs/decisiones.md).

## Estado

- **Paso 1, base de datos:** tablas `escuelas`, `estudiantes`, `citas` y `registros_acceso`, creadas con Alembic.
- **Paso 2, control de acceso:** `POST /acceso/validar` valida el carné NFC, el código de barras o la app, y registra cada intento.
- **Paso 3, registro:** QR de la institución, formulario, verificación del correo institucional con código de 6 dígitos, y activación del estudiante.
- **Pendiente:** enlace seguro (paso 4), citas y vista de jefes de escuela (paso 5), interfaz web completa (paso 6) y carné digital con documentación (paso 7).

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

Sin `SMTP_HOST` configurado, los correos (incluido el código de verificación) se escriben en la consola del servidor. Esto es para desarrollo.

Las pruebas usan `tria_test` (o `TEST_DATABASE_URL`), borran y recrean sus tablas, y cada prueba se revierte. No tocan la base de desarrollo.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/main.py` | Instancia de FastAPI, routers y `/health` |
| `app/config.py` | Variables de entorno (base de datos, dominio de correo, SMTP, plazos) |
| `app/database.py` | Engine, sesión por petición y base declarativa |
| `app/models.py` | Escuelas, estudiantes, citas y registros de acceso |
| `app/routers/registro.py` | QR, formulario, verificación y reenvío de código |
| `app/routers/acceso.py` | Endpoint de validación de acceso |
| `app/routers/citas.py` | Citas y vista de jefes de escuela (pendiente) |
| `app/services/registro.py` | Reglas del registro y de la verificación |
| `app/services/verificacion.py` | Reglas del control de acceso |
| `app/services/correo.py` | Envío de correos (consola en desarrollo, SMTP en producción) |
| `app/services/enlaces.py` | Enlace seguro con vencimiento (pendiente) |
| `app/templates/` | Pantallas del registro y plantilla base |
| `migrations/` | Migraciones de Alembic |
| `tests/` | Pruebas automatizadas |
| `docs/decisiones.md` | Decisiones, reglas y puntos pendientes |

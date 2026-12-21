# TRIA

Aplicación de registro, control de acceso y agendamiento de estudiantes del Politécnico Santiago Mariño.

Versión inicial: API de verificación con esquema tipo CRM, sin verificación biométrica. El carné con chip NFC o código de barras es el método principal, y la aplicación funciona como respaldo digital. El alcance y las decisiones se describen en el protocolo del proyecto (Claude Docs: https://claude.ai/artifact/CsQ4TARRABuy2bvDcdWViN).

## Stack

- Python 3.10 o superior con FastAPI (API REST)
- PostgreSQL 16 con SQLAlchemy 2
- PyJWT para el enlace seguro que recibe el estudiante
- Pytest para las pruebas

## Puesta en marcha

```bash
docker compose up -d                 # PostgreSQL en localhost:5432
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # ajustar SECRET_KEY
alembic upgrade head                 # crea las tablas
uvicorn app.main:app --reload        # documentación en http://localhost:8000/docs
python -m pytest                     # pruebas
```

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/main.py` | Instancia de FastAPI, registro de routers y `/health` |
| `app/config.py` | Variables de entorno (`DATABASE_URL`, `SECRET_KEY`, `ENLACE_EXPIRA_MINUTOS`) |
| `app/database.py` | Engine, sesión por petición y base declarativa |
| `app/models.py` | Escuelas, estudiantes, citas y registros de acceso |
| `migrations/` | Migraciones de Alembic (esquema de la base de datos) |
| `app/routers/registro.py` | Pasos 1, 2 y 5 del flujo: QR, formulario y enlace seguro |
| `app/routers/citas.py` | Pasos 6 a 8 del flujo: motivo, agendamiento y vista de jefes de escuela |
| `app/routers/acceso.py` | Control de acceso: validación de carné o código |
| `app/services/verificacion.py` | Lógica de validación de la credencial |
| `app/services/enlaces.py` | Generación y validación del enlace seguro |
| `tests/` | Pruebas automatizadas |
| `docker-compose.yml` | Servicio de PostgreSQL para desarrollo |

## Estado

- Implementado: esqueleto del proyecto, modelos de datos, migración inicial con Alembic (`migrations/`), `/health` y su prueba.
- Pendiente: los endpoints marcados con 501 y su lógica de negocio, y las plantillas web.

## Decisiones pendientes

Los puntos que aún deben confirmarse (alcance definitivo, momento del registro, campos obligatorios, método de verificación del paso 3 y hardware) están en la sección 5 del protocolo.

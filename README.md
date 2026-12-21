# TRIA

Aplicación de registro, control de acceso y agendamiento de estudiantes del Politécnico Santiago Mariño.

Esta rama reinicia el proyecto desde el paso 1: la base de datos. El protocolo del proyecto está en https://claude.ai/artifact/CsQ4TARRABuy2bvDcdWViN y las decisiones en `docs/decisiones.md`.

## Paso 1: base de datos

Tablas: `escuelas`, `estudiantes`, `citas` y `registros_acceso`, creadas con Alembic.

```bash
docker compose up -d                 # PostgreSQL en localhost:5432
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                 # si existe; si no, define DATABASE_URL
alembic upgrade head                 # crea las tablas
alembic check                        # confirma que los modelos y la base coinciden
```

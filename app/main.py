"""Punto de entrada de la API de TRIA.

Las tablas se crean con migraciones de Alembic: `alembic upgrade head`.
"""
from fastapi import FastAPI

from app.routers import acceso, citas, registro

app = FastAPI(title="TRIA", version="0.1.0")

app.include_router(registro.router)
app.include_router(citas.router)
app.include_router(acceso.router)


@app.get("/health", tags=["sistema"])
def health() -> dict[str, str]:
    return {"estado": "ok"}

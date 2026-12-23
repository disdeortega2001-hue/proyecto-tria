"""Página de inicio con los accesos a cada parte del sistema."""
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["inicio"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("/", include_in_schema=False)
def inicio(request: Request):
    return plantillas.TemplateResponse(request, "inicio.html", {})

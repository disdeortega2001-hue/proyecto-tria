"""Ingreso del estudiante con su cédula y un código enviado a su correo (protocolo, sección 3).

La sesión queda en una cookie HttpOnly. En producción, `cookie_segura=True` (solo HTTPS).
"""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.services import ingreso as servicio
from app.services.ingreso import IngresoError

router = APIRouter(prefix="/ingreso", tags=["ingreso"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

COOKIE_SESION = "tria_sesion"


@router.get("")
def formulario(request: Request):
    return plantillas.TemplateResponse(request, "ingreso/formulario.html", {})


@router.post("")
def solicitar_codigo(request: Request, documento: str = Form(..., min_length=5, max_length=30), db: Session = Depends(get_db)):
    documento = documento.strip()
    servicio.solicitar_codigo(db, documento)
    return plantillas.TemplateResponse(
        request, "ingreso/codigo.html", {"documento": documento, "mensaje": servicio.MENSAJE_SOLICITUD}
    )


@router.post("/codigo")
def confirmar_codigo(
    request: Request,
    documento: str = Form(...),
    codigo: str = Form(..., min_length=6, max_length=6),
    db: Session = Depends(get_db),
):
    try:
        token = servicio.iniciar_sesion(db, documento.strip(), codigo.strip())
    except IngresoError as error:
        return plantillas.TemplateResponse(
            request, "ingreso/codigo.html", {"documento": documento, "error": error.mensaje}, status_code=error.codigo_http
        )

    respuesta = RedirectResponse("/carne", status_code=303)
    respuesta.set_cookie(
        COOKIE_SESION,
        token,
        max_age=settings.sesion_expira_horas * 3600,
        httponly=True,
        secure=settings.cookie_segura,
        samesite="lax",
    )
    return respuesta


@router.post("/salir")
def salir(request: Request, db: Session = Depends(get_db)):
    servicio.cerrar_sesion(db, request.cookies.get(COOKIE_SESION))
    respuesta = RedirectResponse("/ingreso", status_code=303)
    respuesta.delete_cookie(COOKIE_SESION)
    return respuesta

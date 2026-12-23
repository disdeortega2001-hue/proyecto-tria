"""Agenda de citas para los jefes de escuela (paso 7). Acceso con correo y contraseña."""
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.services import citas as servicio_citas
from app.services import jefes as servicio
from app.services.citas import CitaError

router = APIRouter(prefix="/jefes", tags=["jefes"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))

COOKIE_JEFE = "tria_jefe"


@router.get("/ingreso")
def formulario_ingreso(request: Request):
    return plantillas.TemplateResponse(request, "jefes/ingreso.html", {})


@router.post("/ingreso")
def ingresar(
    request: Request,
    correo: str = Form(...),
    clave: str = Form(...),
    db: Session = Depends(get_db),
):
    jefe = servicio.autenticar(db, correo, clave)
    if jefe is None:
        return plantillas.TemplateResponse(
            request, "jefes/ingreso.html", {"error": servicio.MENSAJE_INGRESO, "correo": correo}, status_code=400
        )

    respuesta = RedirectResponse("/jefes/agenda", status_code=303)
    respuesta.set_cookie(
        COOKIE_JEFE,
        servicio.crear_sesion(jefe.id, jefe.sesion_version),
        max_age=settings.sesion_jefe_horas * 3600,
        httponly=True,
        secure=settings.cookie_segura,
        samesite="lax",
    )
    return respuesta


@router.post("/salir")
def salir(request: Request, db: Session = Depends(get_db)):
    servicio.cerrar_sesion(db, request.cookies.get(COOKIE_JEFE))
    respuesta = RedirectResponse("/jefes/ingreso", status_code=303)
    respuesta.delete_cookie(COOKIE_JEFE)
    return respuesta


@router.get("/agenda")
def agenda(request: Request, fecha: str = "", db: Session = Depends(get_db)):
    jefe = servicio.jefe_de_sesion(db, request.cookies.get(COOKIE_JEFE))
    if jefe is None:
        return RedirectResponse("/jefes/ingreso", status_code=303)

    dia = _fecha_o_hoy(fecha)
    filas = [
        {
            "id": c.id,
            "hora": servicio_citas.hora_corta(c.fecha_hora),
            "nombre": f"{c.estudiante.nombres} {c.estudiante.apellidos}",
            "motivo": c.motivo,
            "estado": c.estado,
        }
        for c in servicio_citas.citas_del_dia(db, jefe.escuela_id, dia)
    ]
    return plantillas.TemplateResponse(
        request,
        "jefes/agenda.html",
        {"nombre": jefe.nombres, "escuela": jefe.escuela.nombre, "fecha": dia.isoformat(), "filas": filas},
    )


@router.post("/citas/{cita_id}/estado")
def cambiar_estado(
    request: Request,
    cita_id: int,
    estado: str = Form(...),
    fecha: str = Form(""),
    db: Session = Depends(get_db),
):
    jefe = servicio.jefe_de_sesion(db, request.cookies.get(COOKIE_JEFE))
    if jefe is None:
        return RedirectResponse("/jefes/ingreso", status_code=303)
    try:
        servicio_citas.cambiar_estado(db, jefe.escuela_id, cita_id, estado, jefe.id)
    except CitaError as error:
        return plantillas.TemplateResponse(
            request, "jefes/error.html", {"error": error.mensaje}, status_code=error.codigo_http
        )
    return RedirectResponse(f"/jefes/agenda?fecha={_fecha_o_hoy(fecha).isoformat()}", status_code=303)


def _fecha_o_hoy(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return datetime.now(servicio_citas.zona()).date()

"""Agendamiento de citas por el estudiante, con enlace seguro de un solo uso (pasos 5 y 6).

Flujo: el estudiante pide el enlace con su cédula -> llega a su correo -> lo abre en el teléfono
-> elige horario y escribe el motivo -> recibe la confirmación.
"""
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import citas as servicio
from app.services.citas import CitaError

router = APIRouter(prefix="/citas", tags=["citas"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


def _horarios(db: Session, escuela_id: int) -> list[dict]:
    return [
        {"valor": servicio.formatear_horario(h), "texto": servicio.texto_horario(h)}
        for h in servicio.horarios_disponibles(db, escuela_id)
    ]


def _pantalla_nueva(request: Request, db: Session, enlace: str, codigo: int = 200, **extra):
    try:
        estudiante = servicio.estudiante_del_enlace(db, enlace)
    except CitaError as error:
        return plantillas.TemplateResponse(
            request, "citas/nueva.html", {"error_enlace": error.mensaje}, status_code=400
        )
    contexto = {
        "enlace": enlace,
        "nombre": estudiante.nombres,
        "horarios": _horarios(db, estudiante.escuela_id),
        **extra,
    }
    return plantillas.TemplateResponse(request, "citas/nueva.html", contexto, status_code=codigo)


@router.get("/solicitar")
def formulario_solicitud(request: Request):
    return plantillas.TemplateResponse(request, "citas/solicitar.html", {})


@router.post("/solicitar")
def solicitar_enlace(request: Request, documento: str = Form(..., min_length=5, max_length=30), db: Session = Depends(get_db)):
    servicio.solicitar_enlace(db, documento.strip())
    return plantillas.TemplateResponse(
        request, "citas/solicitar.html", {"mensaje": servicio.MENSAJE_SOLICITUD}
    )


@router.get("/nueva")
def formulario_cita(request: Request, enlace: str = "", db: Session = Depends(get_db)):
    return _pantalla_nueva(request, db, enlace)


@router.post("")
def programar_cita(
    request: Request,
    enlace: str = Form(...),
    horario: str = Form(""),
    motivo: str = Form(""),
    db: Session = Depends(get_db),
):
    try:
        cita = servicio.crear_cita(db, enlace, horario, motivo)
    except CitaError as error:
        if error.de_enlace:
            return _pantalla_nueva(request, db, enlace, error.codigo_http)
        return _pantalla_nueva(
            request, db, enlace, error.codigo_http, error=error.mensaje, motivo_escrito=motivo
        )

    return plantillas.TemplateResponse(
        request,
        "citas/confirmada.html",
        {"cuando": servicio.texto_horario(cita.fecha_hora), "motivo": cita.motivo},
    )

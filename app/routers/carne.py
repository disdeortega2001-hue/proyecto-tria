"""Carné digital del estudiante: muestra un QR que cambia cada minuto (paso 7).

El QR lleva "CODIGO_BARRAS-CODIGO6" y lo valida el servicio de acceso (metodo "app").
Solo lo ve quien tiene sesión; nunca se guarda en caché.
"""
from io import BytesIO
from pathlib import Path

import segno
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_db
from app.routers.ingreso import COOKIE_SESION
from app.services import citas as servicio_citas
from app.services import ingreso
from app.services.seguridad import codigo_rotativo, ventana_actual

router = APIRouter(prefix="/carne", tags=["carne"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("")
def carne(request: Request, db: Session = Depends(get_db)):
    estudiante = ingreso.estudiante_de_sesion(db, request.cookies.get(COOKIE_SESION))
    if estudiante is None:
        return RedirectResponse("/ingreso", status_code=303)
    return plantillas.TemplateResponse(
        request,
        "carne/carne.html",
        {"estudiante": estudiante, "escuela": estudiante.escuela.nombre},
    )


@router.post("/agendar")
def pedir_enlace_de_cita(request: Request, db: Session = Depends(get_db)):
    """Envía al correo institucional el enlace para agendar la cita (el estudiante ya tiene sesión)."""
    estudiante = ingreso.estudiante_de_sesion(db, request.cookies.get(COOKIE_SESION))
    if estudiante is None:
        return RedirectResponse("/ingreso", status_code=303)
    servicio_citas.solicitar_enlace(db, estudiante.documento)
    return plantillas.TemplateResponse(
        request,
        "carne/carne.html",
        {
            "estudiante": estudiante,
            "escuela": estudiante.escuela.nombre,
            "mensaje": "Si tu registro está verificado, te enviamos el enlace para agendar a tu correo institucional.",
        },
    )


@router.get("/qr")
def qr(request: Request, db: Session = Depends(get_db)) -> Response:
    estudiante = ingreso.estudiante_de_sesion(db, request.cookies.get(COOKIE_SESION))
    if estudiante is None:
        return Response(status_code=401)

    valor = f"{estudiante.codigo_barras}-{codigo_rotativo(estudiante.codigo_barras, ventana_actual())}"
    buffer = BytesIO()
    segno.make(valor, error="m").save(buffer, kind="svg", scale=8)
    return Response(
        buffer.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "no-store"},
    )

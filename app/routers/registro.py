"""Flujo de registro: QR, formulario, verificación del correo (protocolo, sección 2).

El QR de la institución apunta al formulario. Es fijo porque el estudiante aún
no tiene registro cuando lo escanea.
"""
from io import BytesIO
from pathlib import Path

import segno
from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Escuela
from app.services import registro as servicio
from app.services.registro import RegistroError

router = APIRouter(prefix="/registro", tags=["registro"])
plantillas = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


def _error(request: Request, plantilla: str, contexto: dict, error: RegistroError):
    return plantillas.TemplateResponse(
        request, plantilla, {**contexto, "error": error.mensaje}, status_code=error.codigo_http
    )


@router.get("/qr")
def generar_qr() -> Response:
    """Paso 1: código QR que lleva al formulario de registro."""
    qr = segno.make(f"{settings.base_url}/registro/formulario", error="m")
    buffer = BytesIO()
    qr.save(buffer, kind="svg", scale=8)
    return Response(buffer.getvalue(), media_type="image/svg+xml")


@router.get("/formulario")
def formulario(request: Request, db: Session = Depends(get_db)):
    """Paso 2: formulario con datos personales, académicos y la escuela."""
    escuelas = db.scalars(select(Escuela).order_by(Escuela.nombre)).all()
    return plantillas.TemplateResponse(request, "registro/formulario.html", {"escuelas": escuelas})


@router.post("/formulario")
def enviar_formulario(
    request: Request,
    documento: str = Form(..., min_length=5, max_length=30),
    nombres: str = Form(..., min_length=2, max_length=120),
    apellidos: str = Form(..., min_length=2, max_length=120),
    correo: str = Form(..., max_length=160),
    telefono: str = Form("", max_length=30),
    escuela_id: int = Form(...),
    semestre: int = Form(..., ge=1, le=20),
    db: Session = Depends(get_db),
):
    """Pasos 2 y 4: crea el registro, identifica la escuela y envía el código al correo."""
    datos = {
        "documento": documento.strip(),
        "nombres": nombres.strip(),
        "apellidos": apellidos.strip(),
        "correo": correo.strip(),
        "telefono": telefono.strip(),
        "escuela_id": escuela_id,
        "semestre": semestre,
    }
    try:
        servicio.crear_estudiante(db, datos)
    except RegistroError as error:
        escuelas = db.scalars(select(Escuela).order_by(Escuela.nombre)).all()
        return _error(request, "registro/formulario.html", {"escuelas": escuelas}, error)

    return plantillas.TemplateResponse(
        request, "registro/verificar.html", {"documento": datos["documento"], "mensaje": "Te enviamos un código a tu correo institucional."}
    )


@router.post("/verificar")
def verificar(
    request: Request,
    documento: str = Form(...),
    codigo: str = Form(..., min_length=6, max_length=6),
    db: Session = Depends(get_db),
):
    """Paso 3: verifica el código del correo y activa al estudiante."""
    try:
        servicio.verificar_codigo(db, documento.strip(), codigo.strip())
    except RegistroError as error:
        return _error(request, "registro/verificar.html", {"documento": documento}, error)

    return plantillas.TemplateResponse(request, "registro/confirmado.html", {})


@router.post("/reenviar")
def reenviar(request: Request, documento: str = Form(...), db: Session = Depends(get_db)):
    """Envía un código nuevo y reinicia los intentos."""
    try:
        servicio.reenviar_codigo(db, documento.strip())
    except RegistroError as error:
        return _error(request, "registro/verificar.html", {"documento": documento}, error)

    return plantillas.TemplateResponse(
        request, "registro/verificar.html", {"documento": documento, "mensaje": "Enviamos un código nuevo a tu correo."}
    )

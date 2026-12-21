"""Flujo de registro: QR, formulario web y enlace seguro (protocolo, sección 2).

Endpoints pendientes de implementar (pasos 3 y 4 del desarrollo).
"""
from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/registro", tags=["registro"])


@router.get("/qr")
def generar_qr() -> None:
    """Paso 1 del flujo: genera el código QR único que el estudiante escanea con su teléfono."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")


@router.post("/formulario")
def guardar_formulario() -> None:
    """Paso 2 del flujo: recibe los datos personales y académicos, e identifica la escuela (paso 4)."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")


@router.post("/enlace")
def enviar_enlace() -> None:
    """Paso 5 del flujo: envía al teléfono del estudiante el enlace seguro para detallar la cita."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")

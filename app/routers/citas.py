"""Agendamiento de citas (protocolo, sección 2, pasos 6 a 8).

Endpoints pendientes de implementar (paso 5 del desarrollo).
"""
from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/citas", tags=["citas"])


@router.post("")
def crear_cita() -> None:
    """Pasos 6 y 7 del flujo: registra el motivo de la consulta y programa la cita en el servidor."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")


@router.get("/escuela/{escuela_id}")
def citas_de_escuela(escuela_id: int) -> None:
    """Lista las citas de una escuela para la computadora del jefe de escuela (paso 7)."""
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")

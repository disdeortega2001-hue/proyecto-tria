"""Control de acceso: valida el carné (NFC o código de barras) o el carné digital de la app (protocolo, sección 3)."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.verificacion import validar_credencial

router = APIRouter(prefix="/acceso", tags=["acceso"])


class Lectura(BaseModel):
    """Dato leído en el terminal o enviado desde la app."""

    valor: str
    metodo: Literal["nfc", "codigo_barras", "app"]


@router.post("/validar")
def validar(lectura: Lectura, db: Session = Depends(get_db)) -> dict:
    """Valida la credencial y devuelve el estado del estudiante para mostrarlo en pantalla."""
    try:
        return validar_credencial(db, lectura.valor, lectura.metodo)
    except NotImplementedError:
        raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "Pendiente de implementar")

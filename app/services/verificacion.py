"""Validación de la credencial: carné NFC, código de barras o carné digital de la app."""
from sqlalchemy.orm import Session


def validar_credencial(db: Session, valor: str, metodo: str) -> dict:
    """Busca al estudiante por el valor leído y devuelve su estado de acceso.

    Debe devolver el estado activo o inactivo, si es nuevo ingreso o regular,
    y el horario académico (protocolo, sección 3). También debe guardar el
    intento en registros_acceso.
    """
    raise NotImplementedError

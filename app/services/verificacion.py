"""Validación de la credencial: carné NFC, código de barras o carné digital de la app.

Reglas por defecto (ver docs/decisiones.md):
- El acceso se concede si la credencial existe y el estudiante está activo.
- El código de barras y el carné digital de la app usan el mismo campo `codigo_barras`.
"""
from datetime import datetime, timezone
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Estudiante, RegistroAcceso

Metodo = Literal["nfc", "codigo_barras", "app"]


def _buscar_estudiante(db: Session, valor: str, metodo: Metodo) -> Estudiante | None:
    campo = Estudiante.nfc_uid if metodo == "nfc" else Estudiante.codigo_barras
    return db.scalars(select(Estudiante).where(campo == valor)).first()


def validar_credencial(db: Session, valor: str, metodo: Metodo) -> dict:
    """Busca al estudiante por el valor leído, guarda el intento y devuelve el resultado.

    Si la credencial no existe, devuelve permitido=False y estudiante=None.
    Si existe, devuelve el estado (activo o inactivo), si es nuevo ingreso o
    regular, y el horario académico (protocolo, sección 3).
    """
    estudiante = _buscar_estudiante(db, valor, metodo)
    permitido = estudiante is not None and bool(estudiante.activo)

    db.add(
        RegistroAcceso(
            estudiante_id=estudiante.id if estudiante else None,
            metodo=metodo,
            permitido=permitido,
            fecha_hora=datetime.now(timezone.utc),
        )
    )
    db.commit()

    if estudiante is None:
        return {"permitido": False, "motivo": "credencial no encontrada", "estudiante": None}

    return {
        "permitido": permitido,
        "motivo": None if permitido else "estudiante inactivo",
        "estudiante": {
            "estado": "activo" if estudiante.activo else "inactivo",
            "tipo": "nuevo_ingreso" if estudiante.es_nuevo_ingreso else "regular",
            "horario_academico": estudiante.horario_academico,
        },
    }

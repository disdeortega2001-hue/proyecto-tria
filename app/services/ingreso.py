"""Ingreso del estudiante al portal y al carné digital.

Usuario: la cédula. Segundo factor: un código de 6 dígitos enviado al correo institucional.
- La cédula sola nunca da acceso.
- Las respuestas no revelan si la cédula existe.
- La sesión es un JWT firmado en una cookie HttpOnly, con vencimiento configurable.
"""
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Estudiante
from app.services import codigos
from app.services import correo as servicio_correo
from app.services import bitacora

PROPOSITO = "sesion"
ALGORITMO = "HS256"
MENSAJE_SOLICITUD = "Si la cédula está registrada y verificada, te enviamos un código a tu correo institucional."


class IngresoError(Exception):
    def __init__(self, mensaje: str, codigo_http: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_http = codigo_http


def _activo_verificado(db: Session, documento: str) -> Estudiante | None:
    estudiante = db.scalar(select(Estudiante).where(Estudiante.documento == documento))
    if estudiante is None or not estudiante.correo_verificado or not estudiante.activo:
        return None
    return estudiante


def solicitar_codigo(db: Session, documento: str) -> None:
    estudiante = _activo_verificado(db, documento)
    if estudiante is None or codigos.en_espera(estudiante):
        return
    codigo = codigos.preparar(estudiante)
    db.commit()
    servicio_correo.enviar(
        estudiante.correo,
        "Código de ingreso a TRIA",
        f"Tu código de ingreso es {codigo}. Vence en {settings.codigo_expira_minutos} minutos.",
    )


def iniciar_sesion(db: Session, documento: str, codigo: str) -> str:
    estudiante = _activo_verificado(db, documento)
    if estudiante is None:
        raise IngresoError(codigos.MENSAJE_CODIGO)
    if estudiante.codigo_intentos >= settings.codigo_max_intentos:
        raise IngresoError("Demasiados intentos. Solicita un código nuevo.", 429)
    if not codigos.comprobar(db, estudiante, codigo):
        raise IngresoError(codigos.MENSAJE_CODIGO)
    bitacora.registrar(db, "estudiante", "ingreso", estudiante.id)
    db.commit()
    return crear_sesion(estudiante.id, estudiante.sesion_version)


def crear_sesion(estudiante_id: int, version: int = 0) -> str:
    ahora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "tipo": PROPOSITO,
            "sub": str(estudiante_id),
            "ver": version,
            "iat": ahora,
            "exp": ahora + timedelta(hours=settings.sesion_expira_horas),
        },
        settings.secret_key,
        algorithm=ALGORITMO,
    )


def estudiante_de_sesion(db: Session, token: str | None) -> Estudiante | None:
    if not token:
        return None
    try:
        datos = jwt.decode(token, settings.secret_key, algorithms=[ALGORITMO])
    except jwt.PyJWTError:
        return None
    if datos.get("tipo") != PROPOSITO:
        return None
    estudiante = db.get(Estudiante, int(datos["sub"]))
    if estudiante is None or not estudiante.activo:
        return None
    if datos.get("ver") != estudiante.sesion_version:
        return None  # la sesión se cerró en otro momento
    return estudiante


def cerrar_sesion(db: Session, token: str | None) -> None:
    """Invalida todas las sesiones del estudiante, incluida esta."""
    estudiante = estudiante_de_sesion(db, token)
    if estudiante is not None:
        estudiante.sesion_version += 1
        db.commit()

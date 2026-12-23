"""Enlace seguro que recibe el estudiante en su teléfono para agendar una cita (paso 4).

Reglas (ver docs/decisiones.md):
- El token es un JWT firmado con `secret_key`, con propósito "cita" y vencimiento corto.
- Cada token tiene un identificador (jti) guardado en la base. Se puede consumir una sola vez.
- `validar_enlace` no consume el token (la pantalla puede recargarse).
- `consumir_enlace` lo marca como usado; se llama al confirmar la cita.
"""
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import settings
from app.models import EnlaceSeguro, Estudiante

PROPOSITO = "cita"
ALGORITMO = "HS256"


class EnlaceError(Exception):
    pass


def generar_enlace(db: Session, estudiante_id: int) -> str:
    """Crea un token firmado que vence según settings.enlace_expira_minutos."""
    ahora = datetime.now(timezone.utc)
    expira = ahora + timedelta(minutes=settings.enlace_expira_minutos)
    jti = secrets.token_urlsafe(16)

    db.add(EnlaceSeguro(jti=jti, estudiante_id=estudiante_id, expira_en=expira, creado_en=ahora))
    db.commit()

    return jwt.encode(
        {"tipo": PROPOSITO, "sub": str(estudiante_id), "jti": jti, "iat": ahora, "exp": expira},
        settings.secret_key,
        algorithm=ALGORITMO,
    )


def _decodificar(token: str) -> dict:
    try:
        datos = jwt.decode(token, settings.secret_key, algorithms=[ALGORITMO])
    except jwt.PyJWTError as error:
        raise EnlaceError("El enlace no es válido o venció.") from error
    if datos.get("tipo") != PROPOSITO:
        raise EnlaceError("El enlace no es válido o venció.")
    return datos


def validar_enlace(db: Session, token: str) -> int:
    """Devuelve el estudiante_id si el token es válido, no venció y no se ha usado."""
    datos = _decodificar(token)
    registro = db.get(EnlaceSeguro, datos["jti"], populate_existing=True)
    if registro is None or registro.usado_en is not None:
        raise EnlaceError("El enlace no es válido o venció.")

    estudiante = db.get(Estudiante, registro.estudiante_id)
    if estudiante is None or not estudiante.activo:
        raise EnlaceError("El enlace no es válido o venció.")
    return estudiante.id


def consumir_enlace(db: Session, token: str) -> int:
    """Marca el token como usado. No hace commit: lo confirma quien llama, junto con su operación."""
    estudiante_id = validar_enlace(db, token)
    datos = _decodificar(token)
    resultado = db.execute(
        update(EnlaceSeguro)
        .where(EnlaceSeguro.jti == datos["jti"], EnlaceSeguro.usado_en.is_(None))
        .values(usado_en=datetime.now(timezone.utc))
        .execution_options(synchronize_session=False)
    )
    if resultado.rowcount != 1:
        raise EnlaceError("El enlace no es válido o venció.")
    db.flush()
    return estudiante_id

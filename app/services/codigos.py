"""Códigos de un solo uso enviados al correo (registro e ingreso).

- Son de 6 dígitos y se guardan firmados, nunca en texto plano.
- Vencen en `codigo_expira_minutos`.
- Tras `codigo_max_intentos` errores quedan bloqueados hasta pedir uno nuevo.
- Al usarse correctamente, se borran.
"""
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Estudiante
from app.services.seguridad import firmar

MENSAJE_CODIGO = "El código no es válido o venció. Solicita uno nuevo."
COOLDOWN = timedelta(seconds=60)  # tiempo mínimo entre dos códigos para la misma cédula


def generar_codigo() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def en_espera(estudiante: Estudiante) -> bool:
    """True si se envió un código hace menos de COOLDOWN. Quien llama no debe enviar otro."""
    if estudiante.codigo_enviado_en is None:
        return False
    return datetime.now(timezone.utc) - estudiante.codigo_enviado_en < COOLDOWN


def preparar(estudiante: Estudiante) -> str:
    """Crea un código nuevo para el estudiante. El llamador debe hacer commit."""
    ahora = datetime.now(timezone.utc)
    codigo = generar_codigo()
    estudiante.codigo_hash = firmar(f"codigo:{codigo}")
    estudiante.codigo_expira = ahora + timedelta(minutes=settings.codigo_expira_minutos)
    estudiante.codigo_intentos = 0
    estudiante.codigo_enviado_en = ahora
    return codigo


def comprobar(db: Session, estudiante: Estudiante, codigo: str) -> bool:
    if estudiante.codigo_hash is None or estudiante.codigo_expira is None:
        return False
    if estudiante.codigo_intentos >= settings.codigo_max_intentos:
        return False
    if datetime.now(timezone.utc) > estudiante.codigo_expira:
        return False

    if not hmac.compare_digest(estudiante.codigo_hash, firmar(f"codigo:{codigo}")):
        estudiante.codigo_intentos += 1
        db.commit()
        return False

    estudiante.codigo_hash = None
    estudiante.codigo_expira = None
    estudiante.codigo_intentos = 0
    db.commit()
    return True

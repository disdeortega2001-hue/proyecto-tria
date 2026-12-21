"""Registro del estudiante: datos, verificación del correo institucional y activación.

Reglas (ver docs/decisiones.md):
- El correo debe pertenecer al dominio institucional.
- El código de verificación de 6 dígitos vence en `codigo_expira_minutos`.
- Después de `codigo_max_intentos` errores, el código queda bloqueado hasta reenviarlo.
- El estudiante queda activo solo cuando verifica su correo.
- El código se guarda con HMAC, nunca en texto plano.
"""
import hmac
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Escuela, Estudiante
from app.services import correo as servicio_correo


class RegistroError(Exception):
    def __init__(self, mensaje: str, codigo_http: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_http = codigo_http


def generar_codigo() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _firmar(codigo: str) -> str:
    return hmac.new(settings.secret_key.encode(), codigo.encode(), hashlib.sha256).hexdigest()


def _correo_institucional(correo: str) -> bool:
    return correo.lower().endswith("@" + settings.dominio_correo.lower())


def _preparar_codigo(estudiante: Estudiante) -> str:
    codigo = generar_codigo()
    estudiante.codigo_hash = _firmar(codigo)
    estudiante.codigo_expira = datetime.now(timezone.utc) + timedelta(minutes=settings.codigo_expira_minutos)
    estudiante.codigo_intentos = 0
    return codigo


def _enviar_codigo(estudiante: Estudiante, codigo: str) -> None:
    servicio_correo.enviar(
        estudiante.correo,
        "Código de verificación de TRIA",
        f"Tu código de verificación es {codigo}. Vence en {settings.codigo_expira_minutos} minutos.",
    )


def crear_estudiante(db: Session, datos: dict) -> Estudiante:
    if not _correo_institucional(datos["correo"]):
        raise RegistroError(f"El correo debe terminar en @{settings.dominio_correo}")

    if db.scalar(select(Estudiante.id).where(Estudiante.documento == datos["documento"])):
        raise RegistroError("Ya existe un registro con ese documento", 409)

    if db.get(Escuela, datos["escuela_id"]) is None:
        raise RegistroError("La escuela seleccionada no existe")

    estudiante = Estudiante(
        documento=datos["documento"],
        nombres=datos["nombres"],
        apellidos=datos["apellidos"],
        correo=datos["correo"].lower(),
        telefono=datos.get("telefono") or None,
        escuela_id=datos["escuela_id"],
        semestre=datos["semestre"],
        codigo_barras=datos["documento"],  # regla por defecto: el código de barras es el documento
    )
    db.add(estudiante)
    db.flush()

    codigo = _preparar_codigo(estudiante)
    db.commit()
    _enviar_codigo(estudiante, codigo)
    return estudiante


def reenviar_codigo(db: Session, documento: str) -> None:
    estudiante = _buscar_pendiente(db, documento)
    codigo = _preparar_codigo(estudiante)
    db.commit()
    _enviar_codigo(estudiante, codigo)


def verificar_codigo(db: Session, documento: str, codigo: str) -> Estudiante:
    estudiante = _buscar_pendiente(db, documento)

    if estudiante.codigo_hash is None or estudiante.codigo_expira is None:
        raise RegistroError("No hay un código pendiente. Solicita uno nuevo.")

    if estudiante.codigo_intentos >= settings.codigo_max_intentos:
        raise RegistroError("Demasiados intentos. Solicita un código nuevo.", 429)

    if datetime.now(timezone.utc) > estudiante.codigo_expira:
        raise RegistroError("El código venció. Solicita uno nuevo.")

    if not hmac.compare_digest(estudiante.codigo_hash, _firmar(codigo)):
        estudiante.codigo_intentos += 1
        db.commit()
        raise RegistroError("Código incorrecto.")

    estudiante.correo_verificado = True
    estudiante.activo = True
    estudiante.codigo_hash = None
    estudiante.codigo_expira = None
    estudiante.codigo_intentos = 0
    db.commit()
    return estudiante


def _buscar_pendiente(db: Session, documento: str) -> Estudiante:
    estudiante = db.scalar(select(Estudiante).where(Estudiante.documento == documento))
    if estudiante is None:
        raise RegistroError("No existe un registro con ese documento", 404)
    if estudiante.correo_verificado:
        raise RegistroError("Este correo ya fue verificado.")
    return estudiante

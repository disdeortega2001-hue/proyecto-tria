"""Registro del estudiante: datos, verificación del correo institucional y activación.

Reglas (ver docs/decisiones.md):
- El correo debe pertenecer al dominio institucional.
- El estudiante queda activo solo cuando verifica su correo.
- Ninguna respuesta revela si un documento ya está registrado (evita enumeración).
- El código de barras es un identificador aleatorio, nunca la cédula.
"""
import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Escuela, Estudiante
from app.services import codigos
from app.services import correo as servicio_correo

MENSAJE_ENVIADO = "Te enviamos un código a tu correo institucional."
MENSAJE_REENVIO = "Si el documento tiene un registro pendiente, enviamos un código nuevo a su correo."


class RegistroError(Exception):
    def __init__(self, mensaje: str, codigo_http: int = 400):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_http = codigo_http


def _correo_institucional(correo: str) -> bool:
    return correo.lower().endswith("@" + settings.dominio_correo.lower())


def _enviar_codigo(estudiante: Estudiante, codigo: str) -> None:
    servicio_correo.enviar(
        estudiante.correo,
        "Código de verificación de TRIA",
        f"Tu código de verificación es {codigo}. Vence en {settings.codigo_expira_minutos} minutos.",
    )


def _nuevo_codigo_barras(db: Session) -> str:
    while True:
        valor = secrets.token_hex(5).upper()  # 10 caracteres, sin relación con la cédula
        if db.scalar(select(Estudiante.id).where(Estudiante.codigo_barras == valor)) is None:
            return valor


def _buscar_pendiente(db: Session, documento: str) -> Estudiante | None:
    estudiante = db.scalar(select(Estudiante).where(Estudiante.documento == documento))
    if estudiante is None or estudiante.correo_verificado:
        return None
    return estudiante


def crear_estudiante(db: Session, datos: dict) -> None:
    """Registra al estudiante y envía el código. Si el documento ya existe, la respuesta es igual.

    Si el registro existe pero aún no está verificado, se reenvía el código al correo
    que quedó guardado. Nunca se crea un duplicado ni se revela la existencia.
    """
    if not _correo_institucional(datos["correo"]):
        raise RegistroError(f"El correo debe terminar en @{settings.dominio_correo}")

    if db.get(Escuela, datos["escuela_id"]) is None:
        raise RegistroError("La escuela seleccionada no existe")

    existente = db.scalar(select(Estudiante).where(Estudiante.documento == datos["documento"]))
    if existente is not None:
        if not existente.correo_verificado and not codigos.en_espera(existente):
            codigo = codigos.preparar(existente)
            db.commit()
            _enviar_codigo(existente, codigo)
        return

    estudiante = Estudiante(
        documento=datos["documento"],
        nombres=datos["nombres"],
        apellidos=datos["apellidos"],
        correo=datos["correo"].lower(),
        telefono=datos.get("telefono") or None,
        escuela_id=datos["escuela_id"],
        semestre=datos["semestre"],
        codigo_barras=_nuevo_codigo_barras(db),
    )
    db.add(estudiante)
    db.flush()

    codigo = codigos.preparar(estudiante)
    db.commit()
    _enviar_codigo(estudiante, codigo)


def reenviar_codigo(db: Session, documento: str) -> None:
    """No informa si el documento existe: solo actúa si hay un registro pendiente."""
    estudiante = _buscar_pendiente(db, documento)
    if estudiante is None or codigos.en_espera(estudiante):
        return
    codigo = codigos.preparar(estudiante)
    db.commit()
    _enviar_codigo(estudiante, codigo)


def verificar_codigo(db: Session, documento: str, codigo: str) -> Estudiante:
    estudiante = _buscar_pendiente(db, documento)
    if estudiante is None:
        raise RegistroError(codigos.MENSAJE_CODIGO)

    if estudiante.codigo_intentos >= settings.codigo_max_intentos:
        raise RegistroError("Demasiados intentos. Solicita un código nuevo.", 429)

    if not codigos.comprobar(db, estudiante, codigo):
        raise RegistroError(codigos.MENSAJE_CODIGO)

    estudiante.correo_verificado = True
    estudiante.activo = True
    db.commit()
    return estudiante

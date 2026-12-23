"""Acceso de los jefes de escuela: correo y contraseña, con bloqueo temporal tras varios errores.

Reglas (ver docs/decisiones.md):
- Las cuentas las crea administración (app/admin.py). No hay registro libre.
- Los errores de ingreso no revelan si el correo existe ni si la cuenta está bloqueada.
- Un jefe solo ve y cambia las citas de su propia escuela.
- La sesión es un JWT firmado en cookie HttpOnly.
"""
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import JefeEscuela
from app.services import bitacora
from app.services.contrasenas import verificar_contrasena

PROPOSITO = "jefe"
ALGORITMO = "HS256"
MENSAJE_INGRESO = "Correo o contraseña incorrectos, o la cuenta está bloqueada temporalmente."

# Hash ficticio para que un correo inexistente tarde lo mismo que uno real.
_HASH_FICTICIO = "scrypt$16384$8$1$00000000000000000000000000000000$" + "00" * 32


def autenticar(db: Session, correo: str, clave: str) -> JefeEscuela | None:
    jefe = db.scalar(select(JefeEscuela).where(JefeEscuela.correo == correo.strip().lower()))
    ahora = datetime.now(timezone.utc)

    if jefe is None:
        verificar_contrasena(_HASH_FICTICIO, clave)
        bitacora.registrar(db, "jefe", "ingreso_fallido", None, f"correo no registrado: {correo.strip().lower()}")
        db.commit()
        return None

    bloqueado = jefe.bloqueado_hasta is not None and jefe.bloqueado_hasta > ahora
    if not jefe.activo or bloqueado:
        verificar_contrasena(_HASH_FICTICIO, clave)
        bitacora.registrar(db, "jefe", "ingreso_bloqueado", jefe.id)
        db.commit()
        return None

    if verificar_contrasena(jefe.contrasena_hash, clave):
        jefe.intentos_fallidos = 0
        jefe.bloqueado_hasta = None
        bitacora.registrar(db, "jefe", "ingreso", jefe.id)
        db.commit()
        return jefe

    jefe.intentos_fallidos += 1
    bitacora.registrar(db, "jefe", "ingreso_fallido", jefe.id)
    if jefe.intentos_fallidos >= settings.jefe_intentos_max:
        jefe.bloqueado_hasta = ahora + timedelta(minutes=settings.jefe_bloqueo_minutos)
        jefe.intentos_fallidos = 0
        bitacora.registrar(db, "jefe", "bloqueo", jefe.id)
    db.commit()
    return None


def crear_sesion(jefe_id: int, version: int = 0) -> str:
    ahora = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "tipo": PROPOSITO,
            "sub": str(jefe_id),
            "ver": version,
            "iat": ahora,
            "exp": ahora + timedelta(hours=settings.sesion_jefe_horas),
        },
        settings.secret_key,
        algorithm=ALGORITMO,
    )


def jefe_de_sesion(db: Session, token: str | None) -> JefeEscuela | None:
    if not token:
        return None
    try:
        datos = jwt.decode(token, settings.secret_key, algorithms=[ALGORITMO])
    except jwt.PyJWTError:
        return None
    if datos.get("tipo") != PROPOSITO:
        return None
    jefe = db.get(JefeEscuela, int(datos["sub"]))
    if jefe is None or not jefe.activo:
        return None
    if datos.get("ver") != jefe.sesion_version:
        return None
    return jefe


def cerrar_sesion(db: Session, token: str | None) -> None:
    jefe = jefe_de_sesion(db, token)
    if jefe is not None:
        jefe.sesion_version += 1
        db.commit()

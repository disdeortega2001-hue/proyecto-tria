"""Funciones criptográficas compartidas. Nunca se guarda un secreto en texto plano.

Cada uso lleva un prefijo distinto, para que un valor firmado en un contexto
no sirva en otro.
"""
import hashlib
import hmac
import time

from app.config import settings


def firmar(texto: str) -> str:
    return hmac.new(settings.secret_key.encode(), texto.encode(), hashlib.sha256).hexdigest()


def a_seis_digitos(firma: str) -> str:
    return f"{int(firma[:12], 16) % 1_000_000:06d}"


def ventana_actual() -> int:
    return int(time.time()) // settings.codigo_rotativo_segundos


def codigo_rotativo(identificador: str, ventana: int) -> str:
    """Código de 6 dígitos del carné digital, válido durante una ventana de tiempo."""
    return a_seis_digitos(firmar(f"rot:{identificador}:{ventana}"))


def codigo_app_valido(identificador: str, codigo: str) -> bool:
    """Acepta el código de la ventana actual o de la anterior (tolera el cambio de minuto)."""
    if len(codigo) != 6 or not codigo.isdigit():
        return False
    ventana = ventana_actual()
    return any(
        hmac.compare_digest(codigo_rotativo(identificador, v), codigo) for v in (ventana, ventana - 1)
    )

"""Hash de contraseñas con scrypt (biblioteca estándar de Python). Nunca se guarda la contraseña.

Formato guardado: scrypt$N$r$p$sal_hex$hash_hex
"""
import hashlib
import hmac
import os

N, R, P = 2**14, 8, 1
LONGITUD_MINIMA = 12


def hash_contrasena(clave: str) -> str:
    sal = os.urandom(16)
    digesto = hashlib.scrypt(clave.encode(), salt=sal, n=N, r=R, p=P, dklen=32)
    return f"scrypt${N}${R}${P}${sal.hex()}${digesto.hex()}"


def verificar_contrasena(guardada: str, clave: str) -> bool:
    try:
        _, n, r, p, sal_hex, digesto_hex = guardada.split("$")
        calculado = hashlib.scrypt(
            clave.encode(), salt=bytes.fromhex(sal_hex), n=int(n), r=int(r), p=int(p), dklen=32
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(calculado, bytes.fromhex(digesto_hex))

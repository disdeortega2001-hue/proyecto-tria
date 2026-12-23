"""Herramientas de administración desde la terminal (solo para el personal de Sistemas).

Uso:
    python -m app.admin escuelas
    python -m app.admin crear-jefe --correo jefe@ejemplo.edu --nombres "Ana Pérez" --escuela-id 1

La contraseña se pide por teclado y nunca aparece en el historial de comandos.
"""
import argparse
import getpass
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Escuela, JefeEscuela
from app.services import bitacora
from app.services.contrasenas import LONGITUD_MINIMA, hash_contrasena


def crear_jefe(db: Session, correo: str, nombres: str, escuela_id: int, clave: str) -> JefeEscuela:
    correo = correo.strip().lower()
    if db.get(Escuela, escuela_id) is None:
        raise ValueError(f"No existe la escuela con id {escuela_id}.")
    if db.scalar(select(JefeEscuela.id).where(JefeEscuela.correo == correo)) is not None:
        raise ValueError("Ya existe una cuenta con ese correo.")
    if len(clave) < LONGITUD_MINIMA:
        raise ValueError(f"La contraseña debe tener al menos {LONGITUD_MINIMA} caracteres.")

    jefe = JefeEscuela(
        correo=correo,
        nombres=nombres.strip(),
        escuela_id=escuela_id,
        contrasena_hash=hash_contrasena(clave),
    )
    db.add(jefe)
    db.flush()
    bitacora.registrar(db, "administracion", "crear_jefe", jefe.id, f"correo {correo}")
    db.commit()
    return jefe


def _listar_escuelas(db: Session) -> None:
    for escuela in db.scalars(select(Escuela).order_by(Escuela.id)).all():
        print(f"{escuela.id}\t{escuela.nombre}")


def _mostrar_bitacora(db: Session, limite: int) -> None:
    for registro in bitacora.ultimos(db, limite):
        fecha = registro.fecha_hora.astimezone().strftime("%Y-%m-%d %H:%M:%S")
        print(f"{fecha}\t{registro.actor}\t{registro.actor_id or '-'}\t{registro.accion}\t{registro.detalle or ''}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.admin", description="Administración de TRIA")
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("escuelas", help="Lista las escuelas y sus ids")
    registro = sub.add_parser("bitacora", help="Muestra los últimos registros de auditoría")
    registro.add_argument("--limite", type=int, default=50)

    jefe = sub.add_parser("crear-jefe", help="Crea la cuenta de un jefe de escuela")
    jefe.add_argument("--correo", required=True)
    jefe.add_argument("--nombres", required=True)
    jefe.add_argument("--escuela-id", type=int, required=True)

    argumentos = parser.parse_args(argv)
    db = SessionLocal()
    try:
        if argumentos.comando == "escuelas":
            _listar_escuelas(db)
            return 0
        if argumentos.comando == "bitacora":
            _mostrar_bitacora(db, argumentos.limite)
            return 0

        clave = getpass.getpass("Contraseña del jefe: ")
        if clave != getpass.getpass("Repite la contraseña: "):
            print("Las contraseñas no coinciden.", file=sys.stderr)
            return 1
        crear_jefe(db, argumentos.correo, argumentos.nombres, argumentos.escuela_id, clave)
        print(f"Cuenta creada para {argumentos.correo.strip().lower()}.")
        return 0
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

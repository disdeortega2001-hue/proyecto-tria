"""Auditoría: registra quién hizo qué y cuándo. Quien llama debe confirmar con commit."""
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Bitacora


def registrar(db: Session, actor: str, accion: str, actor_id: int | None = None, detalle: str | None = None) -> None:
    db.add(
        Bitacora(
            fecha_hora=datetime.now(timezone.utc),
            actor=actor,
            actor_id=actor_id,
            accion=accion,
            detalle=detalle,
        )
    )


def ultimos(db: Session, limite: int = 50) -> list[Bitacora]:
    return list(db.scalars(select(Bitacora).order_by(Bitacora.id.desc()).limit(limite)).all())

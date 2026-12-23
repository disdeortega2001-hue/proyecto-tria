"""Agenda de citas: horarios, solicitud del enlace, programación y atención (pasos 5 a 7).

Reglas (ver docs/decisiones.md):
- El estudiante pide su enlace con la cédula. El enlace llega por correo y vence en 30 minutos.
- Con el enlace elige un horario de la agenda de su escuela y escribe el motivo.
- Un horario solo lo ocupa una cita programada. Un índice único en la base impide dobles reservas.
- Un estudiante no puede tener dos citas programadas a la vez.
- Horarios en hora de Venezuela, de lunes a viernes, con al menos una hora de aviso.
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Cita, EnlaceSeguro, Estudiante
from app.services import bitacora
from app.services import correo as servicio_correo
from app.services import enlaces
from app.services.codigos import COOLDOWN
from app.services.enlaces import EnlaceError

AVISO_MINIMO = timedelta(hours=1)
MOTIVO_MAXIMO = 500
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MENSAJE_SOLICITUD = "Si la cédula está registrada y verificada, te enviamos un enlace a tu correo institucional."


class CitaError(Exception):
    def __init__(self, mensaje: str, codigo_http: int = 400, de_enlace: bool = False):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo_http = codigo_http
        self.de_enlace = de_enlace  # True si el problema es el enlace (vencido, usado o alterado)


def zona() -> ZoneInfo:
    return ZoneInfo(settings.zona_horaria)


def horarios_posibles(ahora: datetime) -> list[datetime]:
    """Todos los horarios de la agenda en los próximos días hábiles, sin tener en cuenta citas."""
    tz = zona()
    limite = ahora + AVISO_MINIMO
    primer_dia = ahora.astimezone(tz).date()
    horarios: list[datetime] = []
    for dia in range(settings.citas_dias):
        fecha: date = primer_dia + timedelta(days=dia)
        if fecha.weekday() >= 5:
            continue
        minutos = settings.citas_hora_inicio * 60
        while minutos < settings.citas_hora_fin * 60:
            inicio = datetime.combine(fecha, time(minutos // 60, minutos % 60), tzinfo=tz)
            if inicio >= limite:
                horarios.append(inicio)
            minutos += settings.citas_duracion_minutos
    return horarios


def horarios_disponibles(db: Session, escuela_id: int, ahora: datetime | None = None) -> list[datetime]:
    ahora = ahora or datetime.now(zona())
    posibles = horarios_posibles(ahora)
    if not posibles:
        return []
    ocupados = set(
        db.scalars(
            select(Cita.fecha_hora).where(
                Cita.escuela_id == escuela_id,
                Cita.estado == "programada",
                Cita.fecha_hora >= posibles[0],
                Cita.fecha_hora <= posibles[-1],
            )
        ).all()
    )
    return [h for h in posibles if h not in ocupados]


def texto_horario(inicio: datetime) -> str:
    local = inicio.astimezone(zona())
    return f"{DIAS[local.weekday()]} {local:%d/%m} · {local:%I:%M} {'a. m.' if local.hour < 12 else 'p. m.'}"


def hora_corta(inicio: datetime) -> str:
    return f"{inicio.astimezone(zona()):%H:%M}"


def formatear_horario(inicio: datetime) -> str:
    """Valor que se envía en el formulario: AAAA-MM-DD HH:MM, hora local."""
    return f"{inicio.astimezone(zona()):%Y-%m-%d %H:%M}"


def _interpretar_horario(valor: str) -> datetime:
    try:
        return datetime.strptime(valor, "%Y-%m-%d %H:%M").replace(tzinfo=zona())
    except (ValueError, TypeError) as error:
        raise CitaError("Elige un horario de la lista.") from error


def solicitar_enlace(db: Session, documento: str) -> None:
    """Envía el enlace al correo del estudiante. No informa si la cédula existe."""
    estudiante = db.scalar(select(Estudiante).where(Estudiante.documento == documento))
    if estudiante is None or not estudiante.correo_verificado or not estudiante.activo:
        return
    ultimo = db.scalar(select(func.max(EnlaceSeguro.creado_en)).where(EnlaceSeguro.estudiante_id == estudiante.id))
    if ultimo is not None and datetime.now(ultimo.tzinfo) - ultimo < COOLDOWN:
        return  # ya se envió un enlace hace poco
    token = enlaces.generar_enlace(db, estudiante.id)
    url = f"{settings.base_url}/citas/nueva?enlace={token}"
    servicio_correo.enviar(
        estudiante.correo,
        "Agenda tu cita en TRIA",
        (
            "Usa este enlace para agendar tu cita. Vence en "
            f"{settings.enlace_expira_minutos} minutos y solo sirve una vez:\n{url}"
        ),
    )


def estudiante_del_enlace(db: Session, token: str) -> Estudiante:
    try:
        estudiante_id = enlaces.validar_enlace(db, token)
    except EnlaceError as error:
        raise CitaError(str(error), 400, de_enlace=True) from error
    return db.get(Estudiante, estudiante_id)


def tiene_cita_vigente(db: Session, estudiante_id: int, ahora: datetime) -> bool:
    return (
        db.scalar(
            select(Cita.id).where(
                Cita.estudiante_id == estudiante_id,
                Cita.estado == "programada",
                Cita.fecha_hora >= ahora,
            )
        )
        is not None
    )


def crear_cita(db: Session, token: str, horario: str, motivo: str) -> Cita:
    estudiante = estudiante_del_enlace(db, token)
    motivo = (motivo or "").strip()
    if not 5 <= len(motivo) <= MOTIVO_MAXIMO:
        raise CitaError(f"Escribe el motivo de la consulta (entre 5 y {MOTIVO_MAXIMO} caracteres).")

    inicio = _interpretar_horario(horario)
    ahora = datetime.now(zona())
    if inicio not in set(horarios_disponibles(db, estudiante.escuela_id, ahora)):
        raise CitaError("Ese horario ya no está disponible. Elige otro de la lista.", 409)
    if tiene_cita_vigente(db, estudiante.id, ahora):
        raise CitaError("Ya tienes una cita programada. Puedes agendar otra cuando se atienda la actual.", 409)

    try:
        enlaces.consumir_enlace(db, token)
        cita = Cita(
            estudiante_id=estudiante.id,
            escuela_id=estudiante.escuela_id,
            motivo=motivo,
            fecha_hora=inicio,
            estado="programada",
        )
        db.add(cita)
        db.flush()
    except EnlaceError as error:
        db.rollback()
        raise CitaError(str(error), 400, de_enlace=True) from error
    except IntegrityError as error:
        db.rollback()
        raise CitaError("Ese horario acaba de ser tomado. Elige otro de la lista.", 409) from error

    db.commit()
    servicio_correo.enviar(
        estudiante.correo,
        "Cita confirmada en TRIA",
        f"Tu cita está programada para el {texto_horario(inicio)} (hora de Venezuela).",
    )
    return cita


def citas_del_dia(db: Session, escuela_id: int, dia: date) -> list[Cita]:
    tz = zona()
    inicio = datetime.combine(dia, time(0, 0), tzinfo=tz)
    fin = inicio + timedelta(days=1)
    return list(
        db.scalars(
            select(Cita)
            .where(Cita.escuela_id == escuela_id, Cita.fecha_hora >= inicio, Cita.fecha_hora < fin)
            .order_by(Cita.fecha_hora)
        ).all()
    )


def cambiar_estado(db: Session, escuela_id: int, cita_id: int, estado: str, jefe_id: int) -> Cita:
    cita = db.get(Cita, cita_id)
    if cita is None or cita.escuela_id != escuela_id:
        raise CitaError("La cita no existe.", 404)
    if estado not in ("atendida", "cancelada"):
        raise CitaError("Estado no válido.")
    if cita.estado != "programada":
        raise CitaError("Solo se cambia una cita programada.", 409)
    cita.estado = estado
    bitacora.registrar(db, "jefe", f"cita_{estado}", jefe_id, f"cita {cita.id}")
    db.commit()

    if estado == "cancelada":
        estudiante = cita.estudiante
        servicio_correo.enviar(
            estudiante.correo,
            "Tu cita en TRIA fue cancelada",
            (
                f"La escuela canceló tu cita del {texto_horario(cita.fecha_hora)}. "
                "Puedes pedir un enlace nuevo para agendar otra cita."
            ),
        )
    return cita

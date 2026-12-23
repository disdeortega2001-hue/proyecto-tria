"""Modelos de datos de TRIA.

Los campos exactos siguen pendientes de confirmar (sección 5 del protocolo).
"""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Escuela(Base):
    """Carrera o departamento al que pertenece el estudiante."""

    __tablename__ = "escuelas"

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120), unique=True)

    estudiantes: Mapped[list["Estudiante"]] = relationship(back_populates="escuela")


class Estudiante(Base):
    __tablename__ = "estudiantes"

    id: Mapped[int] = mapped_column(primary_key=True)
    documento: Mapped[str] = mapped_column(String(30), unique=True)
    nombres: Mapped[str] = mapped_column(String(120))
    apellidos: Mapped[str] = mapped_column(String(120))
    correo: Mapped[str] = mapped_column(String(160))
    telefono: Mapped[str | None] = mapped_column(String(30))
    escuela_id: Mapped[int | None] = mapped_column(ForeignKey("escuelas.id"))
    semestre: Mapped[int | None] = mapped_column(Integer)
    es_nuevo_ingreso: Mapped[bool] = mapped_column(Boolean, default=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=False)  # se activa al verificar el correo
    horario_academico: Mapped[str | None] = mapped_column(Text)  # formato pendiente
    codigo_barras: Mapped[str] = mapped_column(String(64), unique=True)
    nfc_uid: Mapped[str | None] = mapped_column(String(64), unique=True)  # UID del chip del carné NFC

    correo_verificado: Mapped[bool] = mapped_column(Boolean, default=False)
    codigo_hash: Mapped[str | None] = mapped_column(String(128))  # HMAC del código, nunca el código
    codigo_expira: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    codigo_intentos: Mapped[int] = mapped_column(Integer, default=0)
    codigo_enviado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # para el límite de envíos
    sesion_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")  # cambia al cerrar sesión

    escuela: Mapped[Escuela | None] = relationship(back_populates="estudiantes")
    citas: Mapped[list["Cita"]] = relationship(back_populates="estudiante")


class Cita(Base):
    __tablename__ = "citas"
    # Dos citas activas no pueden ocupar el mismo horario en la misma escuela.
    # Las canceladas o atendidas no bloquean el horario.
    __table_args__ = (
        Index(
            "uq_cita_programada_escuela_horario",
            "escuela_id",
            "fecha_hora",
            unique=True,
            postgresql_where=text("estado = 'programada'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    estudiante_id: Mapped[int] = mapped_column(ForeignKey("estudiantes.id"))
    escuela_id: Mapped[int] = mapped_column(ForeignKey("escuelas.id"))
    motivo: Mapped[str] = mapped_column(Text)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    estado: Mapped[str] = mapped_column(String(20), default="programada")  # programada | atendida | cancelada

    estudiante: Mapped[Estudiante] = relationship(back_populates="citas")


class JefeEscuela(Base):
    """Cuenta de un jefe de escuela. La crea administración; la contraseña se guarda con hash."""

    __tablename__ = "jefes_escuela"

    id: Mapped[int] = mapped_column(primary_key=True)
    correo: Mapped[str] = mapped_column(String(160), unique=True)
    nombres: Mapped[str] = mapped_column(String(120))
    contrasena_hash: Mapped[str] = mapped_column(String(255))
    escuela_id: Mapped[int] = mapped_column(ForeignKey("escuelas.id"))
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    intentos_fallidos: Mapped[int] = mapped_column(Integer, default=0)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sesion_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

    escuela: Mapped[Escuela] = relationship()


class EnlaceSeguro(Base):
    """Enlace de un solo uso para agendar la cita. Solo guarda el identificador (jti)."""

    __tablename__ = "enlaces_seguros"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    estudiante_id: Mapped[int] = mapped_column(ForeignKey("estudiantes.id"))
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    usado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    creado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # para el límite de envíos


class Bitacora(Base):
    """Registro de auditoría: quién hizo qué y cuándo (ingresos, cambios de citas, cuentas)."""

    __tablename__ = "bitacora"

    id: Mapped[int] = mapped_column(primary_key=True)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    actor: Mapped[str] = mapped_column(String(20))  # estudiante | jefe | administracion | sistema
    actor_id: Mapped[int | None] = mapped_column(Integer)
    accion: Mapped[str] = mapped_column(String(60))
    detalle: Mapped[str | None] = mapped_column(Text)


class RegistroAcceso(Base):
    __tablename__ = "registros_acceso"

    id: Mapped[int] = mapped_column(primary_key=True)
    estudiante_id: Mapped[int | None] = mapped_column(ForeignKey("estudiantes.id"))
    metodo: Mapped[str] = mapped_column(String(20))  # nfc | codigo_barras | app
    permitido: Mapped[bool] = mapped_column(Boolean)
    fecha_hora: Mapped[datetime] = mapped_column(DateTime(timezone=True))

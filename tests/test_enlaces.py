import pytest

from app.config import settings
from app.models import Escuela, Estudiante
from app.services import enlaces, ingreso


def _estudiante(db, activo: bool = True) -> Estudiante:
    escuela = Escuela(nombre="Ingeniería de Sistemas")
    db.add(escuela)
    db.flush()
    estudiante = Estudiante(
        documento="V-11111111",
        nombres="Carlos",
        apellidos="Rojas",
        correo="carlos.rojas@ejemplo.edu",
        escuela_id=escuela.id,
        semestre=4,
        codigo_barras="0F0F0F0F0F",
        activo=activo,
        correo_verificado=True,
    )
    db.add(estudiante)
    db.commit()
    return estudiante


def test_enlace_valido_devuelve_al_estudiante(db):
    estudiante = _estudiante(db)
    token = enlaces.generar_enlace(db, estudiante.id)

    assert enlaces.validar_enlace(db, token) == estudiante.id


def test_validar_no_consume_el_enlace(db):
    estudiante = _estudiante(db)
    token = enlaces.generar_enlace(db, estudiante.id)

    enlaces.validar_enlace(db, token)

    assert enlaces.validar_enlace(db, token) == estudiante.id


def test_enlace_se_puede_consumir_una_sola_vez(db):
    estudiante = _estudiante(db)
    token = enlaces.generar_enlace(db, estudiante.id)

    assert enlaces.consumir_enlace(db, token) == estudiante.id
    with pytest.raises(enlaces.EnlaceError):
        enlaces.consumir_enlace(db, token)
    with pytest.raises(enlaces.EnlaceError):
        enlaces.validar_enlace(db, token)


def test_enlace_vencido_no_sirve(db, monkeypatch):
    estudiante = _estudiante(db)
    monkeypatch.setattr(settings, "enlace_expira_minutos", -1)
    token = enlaces.generar_enlace(db, estudiante.id)

    with pytest.raises(enlaces.EnlaceError):
        enlaces.validar_enlace(db, token)


def test_enlace_alterado_no_sirve(db):
    estudiante = _estudiante(db)
    token = enlaces.generar_enlace(db, estudiante.id)

    with pytest.raises(enlaces.EnlaceError):
        enlaces.validar_enlace(db, token[:-2] + "xx")


def test_token_de_sesion_no_sirve_como_enlace_de_cita(db):
    estudiante = _estudiante(db)
    sesion = ingreso.crear_sesion(estudiante.id)

    with pytest.raises(enlaces.EnlaceError):
        enlaces.validar_enlace(db, sesion)


def test_enlace_de_estudiante_inactivo_no_sirve(db):
    estudiante = _estudiante(db)
    token = enlaces.generar_enlace(db, estudiante.id)
    estudiante.activo = False
    db.commit()

    with pytest.raises(enlaces.EnlaceError):
        enlaces.validar_enlace(db, token)

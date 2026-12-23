from datetime import datetime, time, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models import Cita, Escuela, Estudiante
from app.services import citas as servicio
from app.services import correo, enlaces

MOTIVO = "Revisar la materia de Bases de Datos"


def _escuela(db, nombre="Ingeniería de Sistemas") -> Escuela:
    escuela = Escuela(nombre=nombre)
    db.add(escuela)
    db.flush()
    return escuela


def _estudiante(db, escuela, documento="V-20111222", nombres="Ana", verificado=True, activo=True) -> Estudiante:
    estudiante = Estudiante(
        documento=documento,
        nombres=nombres,
        apellidos="Pérez",
        correo=f"{nombres.lower()}.{documento}@ejemplo.edu",
        escuela_id=escuela.id,
        semestre=2,
        codigo_barras=f"BAR{documento}",
        activo=activo,
        correo_verificado=verificado,
    )
    db.add(estudiante)
    db.commit()
    return estudiante


def _proximo_habil(hora: int = 9, minuto: int = 0) -> datetime:
    tz = servicio.zona()
    dia = datetime.now(tz).date() + timedelta(days=1)
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return datetime.combine(dia, time(hora, minuto), tzinfo=tz)


def _capturar_correos(monkeypatch) -> list:
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda destino, asunto, cuerpo: enviados.append((destino, asunto, cuerpo)))
    return enviados


def _programar(cliente, token: str, inicio: datetime, motivo: str = MOTIVO):
    return cliente.post(
        "/citas",
        data={"enlace": token, "horario": servicio.formatear_horario(inicio), "motivo": motivo},
    )


def test_solicitar_envia_el_enlace_al_correo_del_estudiante(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    enviados = _capturar_correos(monkeypatch)

    respuesta = cliente.post("/citas/solicitar", data={"documento": estudiante.documento})

    assert respuesta.status_code == 200
    assert "Si la cédula está registrada" in respuesta.text
    assert len(enviados) == 1
    assert enviados[0][0] == estudiante.correo
    assert "/citas/nueva?enlace=" in enviados[0][2]


def test_solicitar_responde_igual_si_la_cedula_no_existe(cliente, db, monkeypatch):
    _escuela(db)
    enviados = _capturar_correos(monkeypatch)

    respuesta = cliente.post("/citas/solicitar", data={"documento": "V-00000000"})

    assert respuesta.status_code == 200
    assert "Si la cédula está registrada" in respuesta.text
    assert enviados == []


def test_solicitar_no_envia_enlace_si_el_correo_no_esta_verificado(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db), verificado=False, activo=False)
    enviados = _capturar_correos(monkeypatch)

    cliente.post("/citas/solicitar", data={"documento": estudiante.documento})

    assert enviados == []


def test_formulario_muestra_los_horarios_disponibles(cliente, db):
    estudiante = _estudiante(db, _escuela(db))
    token = enlaces.generar_enlace(db, estudiante.id)
    horario = servicio.formatear_horario(_proximo_habil())

    respuesta = cliente.get("/citas/nueva", params={"enlace": token})

    assert respuesta.status_code == 200
    assert "Horarios disponibles" in respuesta.text
    assert f'value="{horario}"' in respuesta.text


def test_programar_la_cita_y_consumir_el_enlace(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    token = enlaces.generar_enlace(db, estudiante.id)
    enviados = _capturar_correos(monkeypatch)

    respuesta = _programar(cliente, token, _proximo_habil())

    assert respuesta.status_code == 200
    assert "Cita confirmada" in respuesta.text
    cita = db.scalars(select(Cita)).one()
    assert cita.estudiante_id == estudiante.id
    assert cita.escuela_id == estudiante.escuela_id
    assert cita.estado == "programada"
    assert cita.motivo == MOTIVO
    assert any("Cita confirmada" in asunto for _, asunto, _ in enviados)

    repetida = _programar(cliente, token, _proximo_habil(10))
    assert repetida.status_code == 400
    assert len(db.scalars(select(Cita)).all()) == 1


def test_horario_tomado_por_otro_estudiante_se_rechaza_sin_gastar_su_enlace(cliente, db, monkeypatch):
    escuela = _escuela(db)
    primera = _estudiante(db, escuela, documento="V-1", nombres="Ana")
    segundo = _estudiante(db, escuela, documento="V-2", nombres="Bruno")
    _capturar_correos(monkeypatch)
    _programar(cliente, enlaces.generar_enlace(db, primera.id), _proximo_habil())
    token_segundo = enlaces.generar_enlace(db, segundo.id)

    respuesta = _programar(cliente, token_segundo, _proximo_habil())

    assert respuesta.status_code == 409
    assert "ya no está disponible" in respuesta.text
    assert enlaces.validar_enlace(db, token_segundo) == segundo.id


def test_horario_fuera_de_la_agenda_se_rechaza(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    token = enlaces.generar_enlace(db, estudiante.id)
    _capturar_correos(monkeypatch)

    respuesta = _programar(cliente, token, _proximo_habil(hora=3))

    assert respuesta.status_code == 409
    assert enlaces.validar_enlace(db, token) == estudiante.id


def test_motivo_vacio_no_gasta_el_enlace(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    token = enlaces.generar_enlace(db, estudiante.id)
    _capturar_correos(monkeypatch)

    respuesta = _programar(cliente, token, _proximo_habil(), motivo="   ")

    assert respuesta.status_code == 400
    assert "Escribe el motivo" in respuesta.text
    assert enlaces.validar_enlace(db, token) == estudiante.id


def test_un_estudiante_no_tiene_dos_citas_programadas(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    _capturar_correos(monkeypatch)
    _programar(cliente, enlaces.generar_enlace(db, estudiante.id), _proximo_habil(9))

    respuesta = _programar(cliente, enlaces.generar_enlace(db, estudiante.id), _proximo_habil(10))

    assert respuesta.status_code == 409
    assert "Ya tienes una cita programada" in respuesta.text


def test_enlace_vencido_no_abre_el_formulario(cliente, db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    monkeypatch.setattr(settings, "enlace_expira_minutos", -1)
    token = enlaces.generar_enlace(db, estudiante.id)

    respuesta = cliente.get("/citas/nueva", params={"enlace": token})

    assert respuesta.status_code == 400
    assert "no es válido o venció" in respuesta.text


def test_horarios_posibles_solo_en_dias_habiles_y_con_aviso(db):
    ahora = datetime(2026, 12, 21, 10, 0, tzinfo=servicio.zona())  # lunes 10:00

    horarios = servicio.horarios_posibles(ahora)

    assert all(h.weekday() < 5 for h in horarios)
    assert horarios[0] == datetime(2026, 12, 21, 11, 0, tzinfo=servicio.zona())
    assert all(h >= ahora + servicio.AVISO_MINIMO for h in horarios)
    assert all(settings.citas_hora_inicio <= h.hour < settings.citas_hora_fin for h in horarios)


def test_horarios_disponibles_excluye_solo_las_citas_programadas(db):
    escuela = _escuela(db)
    estudiante = _estudiante(db, escuela)
    ahora = datetime(2026, 12, 21, 7, 0, tzinfo=servicio.zona())
    ocupado = datetime(2026, 12, 22, 9, 0, tzinfo=servicio.zona())
    cancelado = datetime(2026, 12, 22, 9, 20, tzinfo=servicio.zona())
    db.add_all(
        [
            Cita(estudiante_id=estudiante.id, escuela_id=escuela.id, motivo=MOTIVO, fecha_hora=ocupado, estado="programada"),
            Cita(estudiante_id=estudiante.id, escuela_id=escuela.id, motivo=MOTIVO, fecha_hora=cancelado, estado="cancelada"),
        ]
    )
    db.flush()

    disponibles = servicio.horarios_disponibles(db, escuela.id, ahora)

    assert ocupado not in disponibles
    assert cancelado in disponibles


def test_indice_impide_dos_citas_programadas_en_el_mismo_horario(db):
    escuela = _escuela(db)
    ana = _estudiante(db, escuela, documento="V-1", nombres="Ana")
    bruno = _estudiante(db, escuela, documento="V-2", nombres="Bruno")
    horario = _proximo_habil()
    db.add(Cita(estudiante_id=ana.id, escuela_id=escuela.id, motivo=MOTIVO, fecha_hora=horario, estado="programada"))
    db.flush()
    db.add(Cita(estudiante_id=bruno.id, escuela_id=escuela.id, motivo=MOTIVO, fecha_hora=horario, estado="programada"))

    with pytest.raises(IntegrityError):
        db.flush()


def test_segundo_enlace_dentro_de_un_minuto_no_se_envia(db, monkeypatch):
    estudiante = _estudiante(db, _escuela(db))
    enviados = _capturar_correos(monkeypatch)

    servicio.solicitar_enlace(db, estudiante.documento)
    servicio.solicitar_enlace(db, estudiante.documento)

    assert len(enviados) == 1

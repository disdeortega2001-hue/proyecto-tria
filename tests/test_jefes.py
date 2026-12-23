from datetime import datetime, time, timedelta

import pytest

from app.admin import crear_jefe
from app.models import Cita, Escuela, Estudiante, JefeEscuela
from app.services import citas as servicio_citas
from app.services import jefes as servicio
from app.services.contrasenas import hash_contrasena, verificar_contrasena

CLAVE = "clave-muy-segura-2026"
CORREO = "jefe@ejemplo.edu"


def _escuela(db, nombre="Ingeniería de Sistemas") -> Escuela:
    escuela = Escuela(nombre=nombre)
    db.add(escuela)
    db.flush()
    return escuela


def _jefe(db, escuela, correo: str = CORREO) -> JefeEscuela:
    return crear_jefe(db, correo, "Carlos Ruiz", escuela.id, CLAVE)


def _estudiante(db, escuela, documento: str, nombres: str) -> Estudiante:
    estudiante = Estudiante(
        documento=documento,
        nombres=nombres,
        apellidos="Pérez",
        correo=f"{nombres.lower()}@ejemplo.edu",
        escuela_id=escuela.id,
        semestre=3,
        codigo_barras=f"BAR{documento}",
        activo=True,
        correo_verificado=True,
    )
    db.add(estudiante)
    db.flush()
    return estudiante


def _proximo_habil(hora: int = 9) -> datetime:
    tz = servicio_citas.zona()
    dia = datetime.now(tz).date() + timedelta(days=1)
    while dia.weekday() >= 5:
        dia += timedelta(days=1)
    return datetime.combine(dia, time(hora, 0), tzinfo=tz)


def _cita(db, escuela, estudiante, inicio: datetime, estado: str = "programada") -> Cita:
    cita = Cita(estudiante_id=estudiante.id, escuela_id=escuela.id, motivo="Consulta de notas", fecha_hora=inicio, estado=estado)
    db.add(cita)
    db.commit()
    return cita


def _entrar(cliente, correo: str = CORREO, clave: str = CLAVE):
    return cliente.post("/jefes/ingreso", data={"correo": correo, "clave": clave}, follow_redirects=False)


def test_la_contrasena_se_guarda_con_hash(db):
    jefe = _jefe(db, _escuela(db))

    assert CLAVE not in jefe.contrasena_hash
    assert verificar_contrasena(jefe.contrasena_hash, CLAVE)
    assert not verificar_contrasena(jefe.contrasena_hash, "otra-clave-distinta")


def test_login_correcto_abre_la_agenda(cliente, db):
    escuela = _escuela(db)
    _jefe(db, escuela)

    respuesta = _entrar(cliente)

    assert respuesta.status_code == 303
    assert respuesta.headers["location"] == "/jefes/agenda"
    assert "tria_jefe" in respuesta.headers["set-cookie"]
    agenda = cliente.get("/jefes/agenda")
    assert agenda.status_code == 200
    assert escuela.nombre in agenda.text


def test_error_de_ingreso_es_igual_para_correo_inexistente_y_clave_mala(cliente, db):
    _jefe(db, _escuela(db))

    clave_mala = _entrar(cliente, clave="clave-incorrecta-123")
    correo_inexistente = _entrar(cliente, correo="nadie@ejemplo.edu")

    assert clave_mala.status_code == correo_inexistente.status_code == 400
    assert servicio.MENSAJE_INGRESO in clave_mala.text
    assert servicio.MENSAJE_INGRESO in correo_inexistente.text


def test_cuenta_se_bloquea_tras_cinco_errores(cliente, db):
    jefe = _jefe(db, _escuela(db))

    for _ in range(5):
        _entrar(cliente, clave="clave-incorrecta-123")

    bloqueada = _entrar(cliente)

    assert bloqueada.status_code == 400
    assert servicio.MENSAJE_INGRESO in bloqueada.text
    db.refresh(jefe)
    assert jefe.bloqueado_hasta is not None


def test_agenda_sin_sesion_redirige_al_ingreso(cliente):
    respuesta = cliente.get("/jefes/agenda", follow_redirects=False)

    assert respuesta.status_code == 303
    assert respuesta.headers["location"] == "/jefes/ingreso"


def test_agenda_muestra_solo_las_citas_de_su_escuela(cliente, db):
    sistemas = _escuela(db, "Ingeniería de Sistemas")
    civil = _escuela(db, "Ingeniería Civil")
    _jefe(db, sistemas)
    ana = _estudiante(db, sistemas, "V-1", "Ana")
    bruno = _estudiante(db, civil, "V-2", "Bruno")
    inicio = _proximo_habil()
    _cita(db, sistemas, ana, inicio)
    _cita(db, civil, bruno, inicio)
    _entrar(cliente)

    respuesta = cliente.get("/jefes/agenda", params={"fecha": inicio.date().isoformat()})

    assert respuesta.status_code == 200
    assert "Ana Pérez" in respuesta.text
    assert "Bruno" not in respuesta.text


def test_jefe_marca_la_cita_como_atendida(cliente, db):
    escuela = _escuela(db)
    _jefe(db, escuela)
    cita = _cita(db, escuela, _estudiante(db, escuela, "V-1", "Ana"), _proximo_habil())
    _entrar(cliente)

    respuesta = cliente.post(
        f"/jefes/citas/{cita.id}/estado", data={"estado": "atendida", "fecha": cita.fecha_hora.date().isoformat()}, follow_redirects=False
    )

    assert respuesta.status_code == 303
    db.refresh(cita)
    assert cita.estado == "atendida"


def test_jefe_no_puede_cambiar_citas_de_otra_escuela(cliente, db):
    sistemas = _escuela(db, "Ingeniería de Sistemas")
    civil = _escuela(db, "Ingeniería Civil")
    _jefe(db, sistemas)
    cita = _cita(db, civil, _estudiante(db, civil, "V-2", "Bruno"), _proximo_habil())
    _entrar(cliente)

    respuesta = cliente.post(f"/jefes/citas/{cita.id}/estado", data={"estado": "cancelada"})

    assert respuesta.status_code == 404
    db.refresh(cita)
    assert cita.estado == "programada"


def test_cancelar_una_cita_libera_su_horario(db):
    escuela = _escuela(db)
    estudiante = _estudiante(db, escuela, "V-1", "Ana")
    ahora = datetime(2026, 12, 21, 7, 0, tzinfo=servicio_citas.zona())
    inicio = datetime(2026, 12, 22, 9, 0, tzinfo=servicio_citas.zona())
    cita = _cita(db, escuela, estudiante, inicio)
    assert inicio not in servicio_citas.horarios_disponibles(db, escuela.id, ahora)

    servicio_citas.cambiar_estado(db, escuela.id, cita.id, "cancelada", jefe_id=0)

    assert inicio in servicio_citas.horarios_disponibles(db, escuela.id, ahora)


def test_admin_rechaza_clave_corta_y_correo_repetido(db):
    escuela = _escuela(db)
    _jefe(db, escuela)

    with pytest.raises(ValueError):
        crear_jefe(db, "otro@ejemplo.edu", "Eva", escuela.id, "corta")
    with pytest.raises(ValueError):
        crear_jefe(db, CORREO, "Eva", escuela.id, CLAVE)


def test_contrasena_mal_guardada_no_verifica():
    assert not verificar_contrasena("texto-cualquiera", CLAVE)
    assert verificar_contrasena(hash_contrasena(CLAVE), CLAVE)


def test_cerrar_sesion_invalida_el_token_anterior(cliente, db):
    _jefe(db, _escuela(db))
    _entrar(cliente)
    token = cliente.cookies.get("tria_jefe")

    cliente.post("/jefes/salir", follow_redirects=False)
    cliente.cookies.set("tria_jefe", token)

    assert cliente.get("/jefes/agenda", follow_redirects=False).status_code == 303


def test_el_ingreso_y_los_bloqueos_quedan_en_la_bitacora(cliente, db):
    from app.models import Bitacora
    from sqlalchemy import select

    _jefe(db, _escuela(db))
    for _ in range(5):
        _entrar(cliente, clave="clave-incorrecta-123")
    _entrar(cliente)

    acciones = [b.accion for b in db.scalars(select(Bitacora).order_by(Bitacora.id)).all()]
    assert acciones.count("ingreso_fallido") == 5
    assert "bloqueo" in acciones
    assert "ingreso_bloqueado" in acciones


def test_cancelar_avisa_al_estudiante_y_queda_en_la_bitacora(db, monkeypatch):
    from app.models import Bitacora
    from app.services import correo
    from sqlalchemy import select

    escuela = _escuela(db)
    jefe = _jefe(db, escuela)
    estudiante = _estudiante(db, escuela, "V-1", "Ana")
    cita = _cita(db, escuela, estudiante, _proximo_habil())
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda destino, asunto, cuerpo: enviados.append((destino, asunto)))

    servicio_citas.cambiar_estado(db, escuela.id, cita.id, "cancelada", jefe.id)

    assert enviados == [(estudiante.correo, "Tu cita en TRIA fue cancelada")]
    registro = db.scalars(select(Bitacora).where(Bitacora.accion == "cita_cancelada")).one()
    assert registro.actor == "jefe" and registro.actor_id == jefe.id

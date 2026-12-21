from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Escuela, Estudiante
from app.services import registro as servicio

CODIGO = "123456"


def _escuela(db) -> Escuela:
    escuela = db.scalars(select(Escuela).limit(1)).first()
    if escuela is None:
        escuela = Escuela(nombre="Ingeniería de Sistemas")
        db.add(escuela)
        db.flush()
    return escuela


def _datos(escuela_id: int, **cambios) -> dict:
    datos = {
        "documento": "V-20111222",
        "nombres": "Luis",
        "apellidos": "Martínez",
        "correo": "luis.martinez@ejemplo.edu",
        "telefono": "0414-1234567",
        "escuela_id": escuela_id,
        "semestre": "3",
    }
    datos.update(cambios)
    return datos


def _registrar(cliente, db, monkeypatch, **cambios):
    monkeypatch.setattr(servicio, "generar_codigo", lambda: CODIGO)
    escuela = _escuela(db)
    return cliente.post("/registro/formulario", data=_datos(escuela.id, **cambios))


def _estudiante(db) -> Estudiante:
    return db.scalars(select(Estudiante).where(Estudiante.documento == "V-20111222")).one()


def test_qr_devuelve_svg(cliente):
    respuesta = cliente.get("/registro/qr")

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "image/svg+xml"
    assert "<svg" in respuesta.text


def test_formulario_muestra_las_escuelas(cliente, db):
    escuela = _escuela(db)

    respuesta = cliente.get("/registro/formulario")

    assert respuesta.status_code == 200
    assert escuela.nombre in respuesta.text


def test_registro_crea_estudiante_inactivo_con_codigo_firmado(cliente, db, monkeypatch):
    respuesta = _registrar(cliente, db, monkeypatch)

    assert respuesta.status_code == 200
    assert "Te enviamos un código" in respuesta.text
    estudiante = _estudiante(db)
    assert estudiante.activo is False
    assert estudiante.correo_verificado is False
    assert estudiante.codigo_barras == "V-20111222"
    assert estudiante.semestre == 3
    assert estudiante.codigo_hash is not None
    assert estudiante.codigo_hash != CODIGO


def test_correo_fuera_del_dominio_institucional_se_rechaza(cliente, db, monkeypatch):
    respuesta = _registrar(cliente, db, monkeypatch, correo="luis@gmail.com")

    assert respuesta.status_code == 400
    assert "@ejemplo.edu" in respuesta.text
    assert db.scalars(select(Estudiante)).all() == []


def test_documento_repetido_se_rechaza(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    respuesta = _registrar(cliente, db, monkeypatch, correo="otro@ejemplo.edu")

    assert respuesta.status_code == 409
    assert "Ya existe" in respuesta.text


def test_codigo_correcto_activa_al_estudiante(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    respuesta = cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": CODIGO})

    assert respuesta.status_code == 200
    assert "Correo verificado" in respuesta.text
    estudiante = _estudiante(db)
    assert estudiante.activo is True
    assert estudiante.correo_verificado is True
    assert estudiante.codigo_hash is None


def test_codigo_incorrecto_suma_intentos_y_luego_bloquea(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    for _ in range(5):
        respuesta = cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": "000000"})
        assert respuesta.status_code == 400

    bloqueado = cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": CODIGO})

    assert bloqueado.status_code == 429
    assert "Demasiados intentos" in bloqueado.text
    estudiante = _estudiante(db)
    assert estudiante.activo is False
    assert estudiante.codigo_intentos == 5


def test_codigo_vencido_no_sirve(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)
    estudiante = _estudiante(db)
    estudiante.codigo_expira = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    respuesta = cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": CODIGO})

    assert respuesta.status_code == 400
    assert "venció" in respuesta.text
    assert _estudiante(db).activo is False


def test_reenviar_reinicia_los_intentos(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)
    for _ in range(5):
        cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": "000000"})

    respuesta = cliente.post("/registro/reenviar", data={"documento": "V-20111222"})
    aceptado = cliente.post("/registro/verificar", data={"documento": "V-20111222", "codigo": CODIGO})

    assert respuesta.status_code == 200
    assert aceptado.status_code == 200
    assert _estudiante(db).activo is True


def test_verificar_sin_registro_responde_404(cliente):
    respuesta = cliente.post("/registro/verificar", data={"documento": "V-99999999", "codigo": CODIGO})

    assert respuesta.status_code == 404

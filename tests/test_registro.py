from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Escuela, Estudiante
from app.services import codigos, correo

CODIGO = "123456"
DOCUMENTO = "V-20111222"


def _escuela(db) -> Escuela:
    escuela = db.scalars(select(Escuela).limit(1)).first()
    if escuela is None:
        escuela = Escuela(nombre="Ingeniería de Sistemas")
        db.add(escuela)
        db.flush()
    return escuela


def _datos(escuela_id: int, **cambios) -> dict:
    datos = {
        "documento": DOCUMENTO,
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
    monkeypatch.setattr(codigos, "generar_codigo", lambda: CODIGO)
    escuela = _escuela(db)
    return cliente.post("/registro/formulario", data=_datos(escuela.id, **cambios))


def _estudiante(db, documento: str = DOCUMENTO) -> Estudiante:
    return db.scalars(select(Estudiante).where(Estudiante.documento == documento)).one()


def _total_estudiantes(db) -> int:
    return len(db.scalars(select(Estudiante)).all())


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
    assert estudiante.semestre == 3
    assert estudiante.codigo_hash is not None
    assert CODIGO not in estudiante.codigo_hash


def test_codigo_de_barras_es_aleatorio_y_no_la_cedula(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    estudiante = _estudiante(db)
    assert estudiante.codigo_barras != DOCUMENTO
    assert DOCUMENTO not in estudiante.codigo_barras
    assert len(estudiante.codigo_barras) == 10


def test_correo_fuera_del_dominio_institucional_se_rechaza(cliente, db, monkeypatch):
    respuesta = _registrar(cliente, db, monkeypatch, correo="luis@gmail.com")

    assert respuesta.status_code == 400
    assert "@ejemplo.edu" in respuesta.text
    assert _total_estudiantes(db) == 0


def test_documento_repetido_responde_igual_y_no_duplica(cliente, db, monkeypatch):
    primera = _registrar(cliente, db, monkeypatch)
    segunda = _registrar(cliente, db, monkeypatch, correo="otro@ejemplo.edu")

    assert segunda.status_code == primera.status_code == 200
    assert "Te enviamos un código" in segunda.text
    assert "Ya existe" not in segunda.text
    assert _total_estudiantes(db) == 1
    assert _estudiante(db).correo == "luis.martinez@ejemplo.edu"


def test_documento_ya_verificado_no_reenvia_codigo(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)
    cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": CODIGO})
    antes = _estudiante(db).codigo_hash

    _registrar(cliente, db, monkeypatch)

    assert _estudiante(db).codigo_hash == antes
    assert _estudiante(db).activo is True


def test_codigo_correcto_activa_al_estudiante(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    respuesta = cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": CODIGO})

    assert respuesta.status_code == 200
    assert "Correo verificado" in respuesta.text
    estudiante = _estudiante(db)
    assert estudiante.activo is True
    assert estudiante.correo_verificado is True
    assert estudiante.codigo_hash is None


def test_codigo_incorrecto_suma_intentos_y_luego_bloquea(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)

    for _ in range(5):
        respuesta = cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": "000000"})
        assert respuesta.status_code == 400

    bloqueado = cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": CODIGO})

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

    respuesta = cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": CODIGO})

    assert respuesta.status_code == 400
    assert "venció" in respuesta.text
    assert _estudiante(db).activo is False


def test_reenviar_reinicia_los_intentos(cliente, db, monkeypatch):
    _registrar(cliente, db, monkeypatch)
    for _ in range(5):
        cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": "000000"})
    _esperar_cooldown(db)

    respuesta = cliente.post("/registro/reenviar", data={"documento": DOCUMENTO})
    aceptado = cliente.post("/registro/verificar", data={"documento": DOCUMENTO, "codigo": CODIGO})

    assert respuesta.status_code == 200
    assert aceptado.status_code == 200
    assert _estudiante(db).activo is True


def _esperar_cooldown(db):
    """Simula que ya pasó el minuto de espera entre dos códigos."""
    estudiante = _estudiante(db)
    estudiante.codigo_enviado_en = datetime.now(timezone.utc) - timedelta(minutes=2)
    db.commit()


def test_reenviar_dentro_de_un_minuto_no_envia_otro_codigo(cliente, db, monkeypatch):
    enviados = []
    monkeypatch.setattr(correo, "enviar", lambda destino, asunto, cuerpo: enviados.append(cuerpo))
    _registrar(cliente, db, monkeypatch)
    antes = _estudiante(db).codigo_hash

    respuesta = cliente.post("/registro/reenviar", data={"documento": DOCUMENTO})

    assert respuesta.status_code == 200
    assert _estudiante(db).codigo_hash == antes
    assert len(enviados) == 1  # solo el del registro


def test_verificar_documento_desconocido_responde_generico(cliente):
    respuesta = cliente.post("/registro/verificar", data={"documento": "V-99999999", "codigo": CODIGO})

    assert respuesta.status_code == 400
    assert "no es válido o venció" in respuesta.text
    assert "No existe" not in respuesta.text


def test_reenviar_documento_desconocido_responde_igual(cliente):
    respuesta = cliente.post("/registro/reenviar", data={"documento": "V-99999999"})

    assert respuesta.status_code == 200
    assert "Si el documento tiene un registro pendiente" in respuesta.text

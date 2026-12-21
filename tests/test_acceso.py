from sqlalchemy import func, select

from app.models import Escuela, Estudiante, RegistroAcceso


def _estudiante(db, **campos) -> Estudiante:
    escuela = db.scalars(select(Escuela).limit(1)).first()
    if escuela is None:
        escuela = Escuela(nombre="Ingeniería de Sistemas")
        db.add(escuela)
        db.flush()
    datos = {
        "documento": "V-12345678",
        "nombres": "Ana",
        "apellidos": "Pérez",
        "correo": "ana@example.com",
        "escuela_id": escuela.id,
        "es_nuevo_ingreso": False,
        "activo": True,
        "horario_academico": "Lunes y miércoles 08:00-10:00",
        "codigo_barras": "V-12345678",
        "nfc_uid": "04A1B2C3",
    }
    datos.update(campos)
    estudiante = Estudiante(**datos)
    db.add(estudiante)
    db.flush()
    return estudiante


def test_codigo_de_barras_activo_permite_el_acceso(cliente, db):
    _estudiante(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": "V-12345678", "metodo": "codigo_barras"})

    assert respuesta.status_code == 200
    cuerpo = respuesta.json()
    assert cuerpo["permitido"] is True
    assert cuerpo["estudiante"] == {
        "estado": "activo",
        "tipo": "regular",
        "horario_academico": "Lunes y miércoles 08:00-10:00",
    }


def test_nfc_permite_el_acceso(cliente, db):
    _estudiante(db)

    cuerpo = cliente.post("/acceso/validar", json={"valor": "04A1B2C3", "metodo": "nfc"}).json()

    assert cuerpo["permitido"] is True


def test_estudiante_inactivo_muestra_estado_y_niega_el_acceso(cliente, db):
    _estudiante(db, activo=False)

    cuerpo = cliente.post("/acceso/validar", json={"valor": "V-12345678", "metodo": "codigo_barras"}).json()

    assert cuerpo["permitido"] is False
    assert cuerpo["motivo"] == "estudiante inactivo"
    assert cuerpo["estudiante"]["estado"] == "inactivo"


def test_nuevo_ingreso_se_informa(cliente, db):
    _estudiante(db, es_nuevo_ingreso=True)

    cuerpo = cliente.post("/acceso/validar", json={"valor": "V-12345678", "metodo": "codigo_barras"}).json()

    assert cuerpo["estudiante"]["tipo"] == "nuevo_ingreso"


def test_credencial_desconocida_niega_el_acceso(cliente, db):
    cuerpo = cliente.post("/acceso/validar", json={"valor": "no-existe", "metodo": "codigo_barras"}).json()

    assert cuerpo == {"permitido": False, "motivo": "credencial no encontrada", "estudiante": None}


def test_cada_intento_queda_registrado(cliente, db):
    _estudiante(db)

    cliente.post("/acceso/validar", json={"valor": "V-12345678", "metodo": "codigo_barras"})
    cliente.post("/acceso/validar", json={"valor": "no-existe", "metodo": "nfc"})

    registros = db.scalars(select(RegistroAcceso).order_by(RegistroAcceso.id)).all()
    assert [(r.metodo, r.permitido) for r in registros] == [("codigo_barras", True), ("nfc", False)]
    assert registros[1].estudiante_id is None
    assert db.scalar(select(func.count()).select_from(RegistroAcceso)) == 2


def test_metodo_invalido_se_rechaza(cliente):
    respuesta = cliente.post("/acceso/validar", json={"valor": "x", "metodo": "huella"})

    assert respuesta.status_code == 422

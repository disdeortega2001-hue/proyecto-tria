from app.models import Escuela, Estudiante
from app.services import codigos
from app.services.seguridad import codigo_rotativo, ventana_actual

DOCUMENTO = "V-12345678"
IDENTIFICADOR = "A1B2C3D4E5"
CODIGO_INGRESO = "654321"


def _verificado(db, **cambios) -> Estudiante:
    escuela = Escuela(nombre="Ingeniería de Sistemas")
    db.add(escuela)
    db.flush()
    datos = {
        "documento": DOCUMENTO,
        "nombres": "Ana",
        "apellidos": "Pérez",
        "correo": "ana.perez@ejemplo.edu",
        "escuela_id": escuela.id,
        "semestre": 2,
        "codigo_barras": IDENTIFICADOR,
        "activo": True,
        "correo_verificado": True,
    }
    datos.update(cambios)
    estudiante = Estudiante(**datos)
    db.add(estudiante)
    db.commit()
    return estudiante


def _pedir_codigo(cliente, monkeypatch, documento: str = DOCUMENTO):
    monkeypatch.setattr(codigos, "generar_codigo", lambda: CODIGO_INGRESO)
    return cliente.post("/ingreso", data={"documento": documento})


def _entrar(cliente, monkeypatch, codigo: str = CODIGO_INGRESO):
    _pedir_codigo(cliente, monkeypatch)
    return cliente.post("/ingreso/codigo", data={"documento": DOCUMENTO, "codigo": codigo}, follow_redirects=False)


def _qr_valor(ventana: int | None = None) -> str:
    if ventana is None:
        ventana = ventana_actual()
    return f"{IDENTIFICADOR}-{codigo_rotativo(IDENTIFICADOR, ventana)}"


def test_solicitar_codigo_responde_igual_aunque_la_cedula_no_exista(cliente):
    respuesta = cliente.post("/ingreso", data={"documento": "V-00000000"})

    assert respuesta.status_code == 200
    assert "Si la cédula está registrada" in respuesta.text


def test_codigo_correcto_abre_sesion_y_muestra_el_carne(cliente, db, monkeypatch):
    _verificado(db)

    respuesta = _entrar(cliente, monkeypatch)

    assert respuesta.status_code == 303
    assert respuesta.headers["location"] == "/carne"
    assert "tria_sesion" in respuesta.headers["set-cookie"]
    assert "HttpOnly" in respuesta.headers["set-cookie"]
    carne = cliente.get("/carne")
    assert carne.status_code == 200
    assert "Ana" in carne.text
    assert "Ingeniería de Sistemas" in carne.text


def test_la_cedula_sola_no_da_acceso_al_carne(cliente, db):
    _verificado(db)

    respuesta = cliente.get("/carne", follow_redirects=False)

    assert respuesta.status_code == 303
    assert respuesta.headers["location"] == "/ingreso"


def test_codigo_incorrecto_no_abre_sesion(cliente, db, monkeypatch):
    _verificado(db)

    respuesta = _entrar(cliente, monkeypatch, codigo="000000")

    assert respuesta.status_code == 400
    assert "tria_sesion" not in respuesta.headers.get("set-cookie", "")


def test_estudiante_no_verificado_no_recibe_codigo(cliente, db, monkeypatch):
    _verificado(db, correo_verificado=False, activo=False)

    respuesta = _entrar(cliente, monkeypatch)

    assert respuesta.status_code == 400


def test_sesion_deja_de_servir_si_el_estudiante_queda_inactivo(cliente, db, monkeypatch):
    estudiante = _verificado(db)
    _entrar(cliente, monkeypatch)
    estudiante.activo = False
    db.commit()

    respuesta = cliente.get("/carne", follow_redirects=False)

    assert respuesta.status_code == 303


def test_qr_del_carne_requiere_sesion(cliente, db):
    _verificado(db)

    respuesta = cliente.get("/carne/qr")

    assert respuesta.status_code == 401


def test_qr_del_carne_no_se_guarda_en_cache(cliente, db, monkeypatch):
    _verificado(db)
    _entrar(cliente, monkeypatch)

    respuesta = cliente.get("/carne/qr")

    assert respuesta.status_code == 200
    assert respuesta.headers["content-type"] == "image/svg+xml"
    assert respuesta.headers["cache-control"] == "no-store"


def test_codigo_del_carne_abre_la_puerta(cliente, db):
    _verificado(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": _qr_valor(), "metodo": "app"})

    assert respuesta.json()["permitido"] is True


def test_codigo_del_carne_de_dos_minutos_atras_ya_no_sirve(cliente, db):
    _verificado(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": _qr_valor(ventana_actual() - 2), "metodo": "app"})

    assert respuesta.json()["permitido"] is False


def test_codigo_del_carne_con_digitos_inventados_no_abre(cliente, db):
    _verificado(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": f"{IDENTIFICADOR}-000000", "metodo": "app"})

    assert respuesta.json()["permitido"] is False


def test_solo_el_identificador_no_abre_por_la_app(cliente, db):
    _verificado(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": IDENTIFICADOR, "metodo": "app"})

    assert respuesta.json()["permitido"] is False


def test_carne_de_estudiante_inactivo_no_abre_la_puerta(cliente, db):
    _verificado(db, activo=False)

    respuesta = cliente.post("/acceso/validar", json={"valor": _qr_valor(), "metodo": "app"})

    assert respuesta.json()["permitido"] is False
    assert respuesta.json()["motivo"] == "estudiante inactivo"


def test_codigo_de_barras_sigue_funcionando(cliente, db):
    _verificado(db)

    respuesta = cliente.post("/acceso/validar", json={"valor": IDENTIFICADOR, "metodo": "codigo_barras"})

    assert respuesta.json()["permitido"] is True


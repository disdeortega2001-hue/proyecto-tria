from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_health_responde_ok():
    respuesta = cliente.get("/health")
    assert respuesta.status_code == 200
    assert respuesta.json() == {"estado": "ok"}


def test_endpoints_pendientes_responden_501():
    assert cliente.get("/registro/qr").status_code == 501
    assert cliente.post("/registro/formulario").status_code == 501
    assert cliente.post("/registro/enlace").status_code == 501
    assert cliente.post("/citas").status_code == 501
    assert cliente.get("/citas/escuela/1").status_code == 501

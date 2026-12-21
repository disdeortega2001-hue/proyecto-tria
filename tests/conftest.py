"""Fixtures de prueba: base de datos PostgreSQL separada, con cada prueba dentro de una transacción."""
import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base, get_db
from app.main import app
from app import models  # noqa: F401  (registra las tablas en Base.metadata)

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+psycopg://tria:tria@localhost:5432/tria_test"
)


@pytest.fixture(scope="session")
def engine():
    motor = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(motor)
    Base.metadata.create_all(motor)
    yield motor
    Base.metadata.drop_all(motor)
    motor.dispose()


@pytest.fixture
def db(engine) -> Iterator[Session]:
    conexion = engine.connect()
    transaccion = conexion.begin()
    sesion = Session(bind=conexion)
    yield sesion
    sesion.close()
    transaccion.rollback()
    conexion.close()


@pytest.fixture
def cliente(db) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()

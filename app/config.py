"""Configuración de TRIA, leída desde variables de entorno o desde el archivo .env."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://tria:tria@localhost:5432/tria"
    secret_key: str = "cambiar-en-produccion"
    base_url: str = "http://localhost:8000"
    enlace_expira_minutos: int = 30

    # Registro: solo se aceptan correos del dominio institucional
    dominio_correo: str = "ejemplo.edu"
    codigo_expira_minutos: int = 15
    codigo_max_intentos: int = 5

    # Correo saliente. Sin smtp_host, los mensajes se muestran en la consola (desarrollo).
    smtp_host: str | None = None
    smtp_puerto: int = 587
    smtp_usuario: str | None = None
    smtp_clave: str | None = None
    smtp_remitente: str = "tria@ejemplo.edu"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

"""Configuración de TRIA, leída desde variables de entorno o desde el archivo .env."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://tria:tria@localhost:5432/tria"
    secret_key: str = "cambiar-en-produccion"
    enlace_expira_minutos: int = 30

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()

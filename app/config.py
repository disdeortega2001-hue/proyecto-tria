"""Configuración de TRIA, leída desde variables de entorno o desde el archivo .env."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://tria:tria@localhost:5432/tria"
    # Clave de firma (códigos, enlaces y sesiones). En producción debe definirse en .env con al menos 32 caracteres.
    secret_key: str = "desarrollo-solo-cambiar-por-una-clave-de-32-o-mas-caracteres"
    base_url: str = "http://localhost:8000"
    enlace_expira_minutos: int = 30  # enlace de la cita: un solo uso

    # Sesión del estudiante (carné digital)
    sesion_expira_horas: int = 12
    cookie_segura: bool = False  # en producción, True (solo HTTPS)
    codigo_rotativo_segundos: int = 60  # el código del carné digital cambia cada minuto

    # Agenda de citas (hora local de Venezuela)
    zona_horaria: str = "America/Caracas"
    citas_hora_inicio: int = 8  # 08:00
    citas_hora_fin: int = 17  # hasta las 17:00 (no inclusive)
    citas_duracion_minutos: int = 20
    citas_dias: int = 10  # días hábiles que se muestran al estudiante

    # Jefes de escuela
    sesion_jefe_horas: int = 8
    jefe_intentos_max: int = 5
    jefe_bloqueo_minutos: int = 15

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

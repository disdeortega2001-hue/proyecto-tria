"""Enlace seguro que recibe el estudiante en su teléfono (paso 4 del desarrollo)."""


def generar_enlace(estudiante_id: int) -> str:
    """Crea un token firmado que vence según settings.enlace_expira_minutos."""
    raise NotImplementedError


def validar_enlace(token: str) -> int:
    """Devuelve el estudiante_id si el token es válido y no ha vencido."""
    raise NotImplementedError

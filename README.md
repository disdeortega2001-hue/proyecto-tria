# TRIA

Aplicación de registro, control de acceso y agendamiento de estudiantes del Politécnico Santiago Mariño.

El protocolo del proyecto está en https://claude.ai/artifact/CsQ4TARRABuy2bvDcdWViN y las decisiones y reglas en [`docs/decisiones.md`](docs/decisiones.md).

## Estado

- **Paso 1, base de datos:** tablas `escuelas`, `estudiantes`, `citas` y `registros_acceso`, creadas con Alembic.
- **Paso 2, control de acceso:** `POST /acceso/validar` valida el carné NFC, el código de barras o la app, y registra cada intento.
- **Paso 3, registro:** QR de la institución, formulario, verificación del correo institucional con código de 6 dígitos, y activación del estudiante. Las respuestas no revelan si una cédula ya está registrada.
- **Paso 4, enlace seguro:** token JWT de un solo uso (30 minutos), con `validar_enlace` y `consumir_enlace`.
- **Ingreso y carné digital:** el estudiante entra con su cédula y un código al correo (`/ingreso`). Luego ve su QR en `/carne`, que cambia cada 60 segundos y se valida en `/acceso/validar` con el método `app`.
- **Paso 5, citas:** el estudiante pide su enlace con la cédula, lo recibe por correo, elige un horario de la agenda y escribe el motivo. Un índice único impide dobles reservas.
- **Paso 5, agenda de jefes:** los jefes de escuela entran con correo y contraseña y ven solo las citas de su escuela. Se pueden marcar como atendidas o canceladas.
- **Administración:** `python -m app.admin crear-jefe ...` crea las cuentas de jefes desde la terminal.
- **Paso 6, interfaz y seguridad:** página de inicio con los accesos, navegación común, pedido de enlace desde el carné, cierre de sesión que invalida la cookie, límite de un envío por minuto, aviso al estudiante cuando se cancela su cita, y bitácora de auditoría (`python -m app.admin bitacora`).
- **Pendiente:** documentación final y pruebas funcionales de punta a punta (paso 7 del desarrollo).
- **Antes de producción:** definir `SECRET_KEY` (32 caracteres o más) y `COOKIE_SEGURA=true` en `.env`, con HTTPS.

## Puesta en marcha

```bash
docker compose up -d                                  # PostgreSQL en localhost:5432
python -m venv .venv
source .venv/bin/activate                             # Windows: .venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head                                  # crea las tablas
uvicorn app.main:app --reload                         # API en http://localhost:8000/docs
docker compose exec db createdb -U tria tria_test     # base de pruebas (una vez)
python -m pytest                                      # pruebas
```

Sin `SMTP_HOST` configurado, los correos (incluido el código de verificación) se escriben en la consola del servidor. Esto es para desarrollo.

Las pruebas usan `tria_test` (o `TEST_DATABASE_URL`), borran y recrean sus tablas, y cada prueba se revierte. No tocan la base de desarrollo.

## Estructura

| Ruta | Contenido |
| --- | --- |
| `app/main.py` | Instancia de FastAPI, routers y `/health` |
| `app/config.py` | Variables de entorno (base de datos, dominio de correo, SMTP, plazos) |
| `app/database.py` | Engine, sesión por petición y base declarativa |
| `app/models.py` | Escuelas, estudiantes, citas y registros de acceso |
| `app/routers/registro.py` | QR, formulario, verificación y reenvío de código |
| `app/routers/ingreso.py` | Ingreso con cédula y código al correo; cookie de sesión |
| `app/routers/carne.py` | Carné digital con QR rotativo |
| `app/routers/acceso.py` | Endpoint de validación de acceso |
| `app/routers/citas.py` | Solicitud del enlace, horarios y programación de la cita |
| `app/routers/jefes.py` | Ingreso de jefes y agenda por escuela |
| `app/admin.py` | Herramientas de administración (cuentas de jefes, bitácora) |
| `app/routers/inicio.py` | Página de inicio |
| `app/services/bitacora.py` | Registro de auditoría |
| `app/services/citas.py` | Horarios, reservas y cambios de estado de las citas |
| `app/services/jefes.py` | Acceso y sesiones de los jefes de escuela |
| `app/services/contrasenas.py` | Hash de contraseñas con scrypt |
| `app/services/codigos.py` | Códigos de 6 dígitos firmados, con vencimiento y bloqueo |
| `app/services/seguridad.py` | Firmas HMAC y código rotativo del carné |
| `app/services/registro.py` | Reglas del registro y de la verificación |
| `app/services/ingreso.py` | Ingreso del estudiante y sesiones |
| `app/services/verificacion.py` | Reglas del control de acceso |
| `app/services/correo.py` | Envío de correos (consola en desarrollo, SMTP en producción) |
| `app/services/enlaces.py` | Enlace seguro de un solo uso para la cita |
| `app/templates/` | Pantallas del registro y plantilla base |
| `migrations/` | Migraciones de Alembic |
| `tests/` | Pruebas automatizadas |
| `docs/decisiones.md` | Decisiones, reglas y puntos pendientes |

# Decisiones del proyecto TRIA

Este archivo registra las decisiones técnicas y las reglas por defecto. Cada decisión puede cambiarse, pero debe quedar escrita aquí y en el protocolo.

## Decisiones acordadas con el equipo

| Fecha | Decisión | Fuente |
| --- | --- | --- |
| 2026-12-21 | Sin verificación por huella dactilar | Protocolo, sección 2.1 |
| 2026-12-21 | Acceso con carné NFC como método principal; código de barras como respaldo; la app como respaldo digital | Protocolo, sección 3, y confirmación del equipo |
| 2026-12-21 | Alcance inicial: API de verificación con esquema tipo CRM | Protocolo, sección 1 |
| 2026-12-21 | Usuario del estudiante: su número de cédula. Entra con su cédula y un código de 6 dígitos enviado a su correo institucional. La cédula sola nunca da acceso. | Indicación del equipo |
| 2026-12-21 | Stack: Python 3.10+, FastAPI, PostgreSQL 16, SQLAlchemy 2, Alembic, PyJWT, Pytest | Propuesta del equipo de desarrollo |

## Decisiones tomadas por el desarrollo

El equipo delegó estas decisiones en el desarrollo. Pueden cambiar sin rehacer la base de datos.

| Tema | Decisión | Motivo |
| --- | --- | --- |
| Momento del registro | El registro crea al estudiante. Cuando exista la integración con Control de Estudios (fase 3), el formulario validará la inscripción. | En la fase 1 no hay integración, y el registro no puede depender de ella. |
| Verificación de identidad (paso 3) | Código de 6 dígitos enviado al correo institucional. Vence en 15 minutos, se bloquea tras 5 errores y se reenvía con un botón. | Reemplaza la huella sin hardware adicional. El correo institucional limita quién puede registrarse. |
| Dominio de correo | Solo correos del dominio institucional (`DOMINIO_CORREO`). | Evita registros con correos ajenos a la universidad. |
| Campos obligatorios | Documento, nombres, apellidos, correo institucional, escuela y semestre. El teléfono es opcional. | El enlace seguro llega por correo; el teléfono no es imprescindible. |
| Activación | El estudiante queda activo solo cuando verifica su correo. | Garantiza que el correo sea real antes de permitir el acceso. |
| Código de QR | Uno solo para la institución, que apunta al formulario. | El estudiante aún no tiene registro cuando escanea el QR. |
| Estudiante inactivo | Se bloquea el acceso y se muestra su estado. | Es lo más seguro. |
| Código de barras | Identificador aleatorio de 10 caracteres, generado al registrar. Nunca es la cédula. | Si la cédula fuera el código de barras, una foto del carné daría acceso. |
| Respuestas sin enumeración | Registrar una cédula existente, reenviar un código o verificar una cédula desconocida responden igual que un caso normal. | Evita que alguien descubra quién está registrado. |
| Código del carné digital | Formato `IDENTIFICADOR-CODIGO`. El código de 6 dígitos cambia cada 60 segundos, se firma con HMAC y acepta la ventana actual y la anterior. | Una captura de pantalla sirve solo unos segundos. |
| Sesión del estudiante | JWT firmado en cookie HttpOnly, SameSite=Lax, con vencimiento de 12 horas. La cookie es segura (solo HTTPS) cuando `COOKIE_SEGURA=true`. | El código por correo se pide una vez por sesión; no se guarda contraseña. |
| Enlace de cita | JWT con propósito `cita`, vence en 30 minutos. Su identificador queda en `enlaces_seguros` y se consume una sola vez. `validar_enlace` no consume; `consumir_enlace` sí. | La pantalla puede recargarse sin perder el enlace, y la confirmación lo gasta una sola vez. |
| Clave de firma | `SECRET_KEY` en `.env`, de al menos 32 caracteres en producción. | Firma códigos, sesiones y enlaces. |
| Flujo de la cita | El estudiante pide el enlace con su cédula; llega por correo; elige horario y escribe el motivo. La cita se crea en el servidor y queda `programada`. | El enlace llega al correo institucional, así que la cita solo la agenda quien puede leer ese correo. |
| Horarios | Lunes a viernes, de 08:00 a 17:00, bloques de 20 minutos, hora de Venezuela, con al menos una hora de aviso. Se muestran los próximos 10 días hábiles. | Valores en `.env` (`CITAS_*`, `ZONA_HORARIA`) para ajustarlos sin cambiar código. |
| Horario único | Un índice único en la base impide dos citas programadas en el mismo horario de la misma escuela. Las canceladas y atendidas no ocupan el horario. | La regla no depende de que dos peticiones no coincidan en el tiempo. |
| Una cita vigente por estudiante | Un estudiante no puede tener dos citas programadas a la vez. | Evita que una persona acapare la agenda. |
| Enlace y cita en una sola operación | Al confirmar la cita se marca el enlace como usado en la misma transacción. Si la cita falla, el enlace sigue sirviendo. | Nunca se pierde el enlace por un error de horario tomado. |
| Cuentas de jefes | Las crea administración con `python -m app.admin crear-jefe`. La contraseña se pide por teclado y se guarda con scrypt (16 MB de memoria, sal única). Mínimo 12 caracteres. | No hay registro libre. La contraseña nunca queda en el historial de comandos. |
| Bloqueo de jefes | Cinco errores bloquean la cuenta 15 minutos. Los mensajes no revelan si el correo existe ni si la cuenta está bloqueada. | Frena la adivinación sin dar pistas a un atacante. |
| Agenda del jefe | Solo muestra y cambia las citas de su escuela. Estados: programada, atendida o cancelada. | Separación por escuela, como pide el protocolo. |
| Sesión del jefe | JWT en cookie HttpOnly, 8 horas. Cerrar sesión cambia una versión guardada en la base: el token anterior deja de servir. | Cerrar sesión debe servir de verdad, también en otros dispositivos. |
| Sesión del estudiante | Igual que la del jefe: al cerrar sesión cambia `sesion_version`. | Mismo comportamiento para todos los usuarios. |
| Límite de envíos | Un código o un enlace por cédula cada 60 segundos. La respuesta no cambia, así que no revela nada. | Evita llenar el correo de un estudiante. |
| Auditoría | Tabla `bitacora`: ingresos y bloqueos, cambios de citas y cuentas creadas. | Permite revisar quién hizo qué. |
| Aviso de cancelación | Si el jefe cancela una cita, el estudiante recibe un correo. | Evita que se entere al llegar a la portería. |
| Carné NFC | Se lee por `estudiantes.nfc_uid`. La institución registra el UID al emitir el carné (fase 2). | Es el método principal confirmado por el equipo. |
| Acceso de los jefes de escuela | Cuentas creadas por administración, con contraseña guardada con hash. | Evita registros libres de personas sin autorización. |
| Notificación de la cita | Correo institucional. SMS solo si hay presupuesto. | Sin costo adicional para la institución. |
| Despliegue | Servidor institucional con HTTPS. Terminal de portería en la red interna. | El enlace seguro debe abrirse desde el teléfono del estudiante. |

## Principio rector: seguridad sin complicar el uso

Cada control de seguridad debe tener un costo de uso mínimo para el estudiante. Si una medida obliga a memorizar o hacer pasos extra sin un beneficio real, se rediseña.

| Quién | Cómo entra | Seguridad | Facilidad |
| --- | --- | --- | --- |
| Estudiante | Código de 6 dígitos al correo institucional, sin contraseña | Código con vencimiento y bloqueo; solo correos institucionales | Un código por correo, sin crear contraseñas |
| Estudiante (enlace de cita) | Enlace que llega por correo | Un solo uso, vence a los 30 minutos, sin datos personales en la dirección | Abre directo en el teléfono |
| Estudiante (carné digital) | Sesión con código por correo; se recuerda en el dispositivo | Sesión corta; el carné no muestra datos personales | No necesita volver a escribir el código en cada visita |
| Jefe de escuela | Correo institucional y contraseña | Hash de contraseña, bloqueo tras varios intentos, cierre por inactividad | Pantalla de inicio simple; mensajes claros |
| Portería (terminal) | Clave propia del terminal | Solo puede validar; no puede listar estudiantes; límites de uso | Escanear y leer, sin iniciar sesión por cada persona |
| Administración | Correo institucional, contraseña y código al correo | Doble factor obligatorio | Solo para pocas personas |

Reglas comunes: HTTPS en todo el sistema; errores que no revelen si un documento existe; la portería solo ve estado, tipo de ingreso y horario, nunca dirección ni teléfono; todas las acciones sensibles quedan en auditoría.

## Reglas de acceso (paso 2)

| Regla | Valor | Dónde está en el código |
| --- | --- | --- |
| Carné NFC | Se lee por `estudiantes.nfc_uid` | `app/services/verificacion.py` |
| Código de barras | Valor de `estudiantes.codigo_barras` (identificador aleatorio) | `app/services/verificacion.py` |
| Carné digital (app) | `IDENTIFICADOR-CODIGO`; el código debe ser de la ventana actual o la anterior | `app/services/verificacion.py`, `app/services/seguridad.py` |
| Ingreso del estudiante | Cédula + código por correo; cookie de sesión; `GET /carne` muestra el QR | `app/routers/ingreso.py`, `app/routers/carne.py` |
| Citas | Paso 5 | `app/services/citas.py`, `app/routers/citas.py` |
| Agenda de jefes | Paso 5 | `app/services/jefes.py`, `app/routers/jefes.py` |
| Administración | Cuentas de jefes (escuelas pendientes) | `app/admin.py` |
| Permiso de acceso | Se concede si la credencial existe y el estudiante está activo | `app/services/verificacion.py` |
| Horario académico | Texto libre hasta que se defina su formato | `estudiantes.horario_academico` |
| Registro de intentos | Cada validación, permitida o no, queda en `registros_acceso` | `app/services/verificacion.py` |

## Puntos que siguen abiertos

1. Alcance definitivo: si incluye módulos de consulta interna y externa, y el enlace con Control de Estudios. Recomendación: no en la fase 1.
2. Pagos y materias: si el acceso depende de validar pagos. Recomendación: fase 3.
3. Formato del horario académico.
4. Modelo del lector y del terminal de portería.
5. Servidor institucional: si existe y quién lo administra.
6. Enlace en la dirección: el token viaja en la URL de `/citas/nueva`. La página la quita de la barra con `replaceState`, pero el servidor la registra en sus logs de acceso. Opción: que el enlace solo tenga el identificador corto y el token se intercambie por una cookie.
7. Bloqueo por intentos: 5 códigos errados bloquean ese código, y un atacante podría bloquear a un estudiante a propósito. Es un compromiso aceptado; se revisará con la portería.
8. Límite de envíos: un código o enlace por cédula cada 60 segundos. Un atacante puede igual hacer una petición cada minuto; un límite por dirección IP requiere un proxy institucional.
9. Auditoría: se registran ingresos (de jefes y de estudiantes), bloqueos, cambios de citas y cuentas creadas. Pendiente: que la bitácora tenga una vista para Sistemas y retención de 12 meses.

## Resuelto en el paso 6

- Límite de envíos de códigos y enlaces por cédula (60 segundos).
- Cerrar sesión invalida la cookie en el servidor, tanto para estudiantes como para jefes.
- El estudiante recibe correo cuando el jefe cancela su cita.
- Bitácora de auditoría (`python -m app.admin bitacora`).
- Página de inicio y navegación común; el carné permite pedir el enlace para agendar.

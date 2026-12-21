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
| Código de barras | Es el número de documento del estudiante. | Un solo dato para identificar al estudiante en el carné y en la app. |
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
| Código de barras y carné digital | Usan `estudiantes.codigo_barras` (el documento) | `app/services/verificacion.py` |
| Permiso de acceso | Se concede si la credencial existe y el estudiante está activo | `app/services/verificacion.py` |
| Horario académico | Texto libre hasta que se defina su formato | `estudiantes.horario_academico` |
| Registro de intentos | Cada validación, permitida o no, queda en `registros_acceso` | `app/services/verificacion.py` |

## Puntos que siguen abiertos

1. Alcance definitivo: si incluye módulos de consulta interna y externa, y el enlace con Control de Estudios. Recomendación: no en la fase 1.
2. Pagos y materias: si el acceso depende de validar pagos. Recomendación: fase 3.
3. Formato del horario académico.
4. Modelo del lector y del terminal de portería.
5. Servidor institucional: si existe y quién lo administra.

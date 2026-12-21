# Decisiones del proyecto TRIA

Este archivo registra las decisiones técnicas y las reglas por defecto. Cada decisión puede cambiarse, pero debe quedar escrita aquí y en el protocolo.

## Decisiones acordadas

| Fecha | Decisión | Fuente |
| --- | --- | --- |
| 2026-12-21 | Sin verificación por huella dactilar | Protocolo, sección 2.1 |
| 2026-12-21 | Acceso con carné NFC y código de barras; la app es respaldo digital | Protocolo, sección 3 |
| 2026-12-21 | Alcance inicial: API de verificación con esquema tipo CRM | Protocolo, sección 1 |
| 2026-12-21 | Stack: Python 3.10+, FastAPI, PostgreSQL 16, SQLAlchemy 2, Alembic, PyJWT, Pytest | Propuesta del equipo de desarrollo, pendiente de confirmar |

## Reglas por defecto (paso 2: control de acceso)

Estas reglas las eligió el desarrollo para avanzar. Pueden cambiar sin rehacer la base de datos.

| Regla | Valor por defecto | Dónde está en el código |
| --- | --- | --- |
| Código de barras | Es el número de documento del estudiante | `estudiantes.codigo_barras` |
| Carné NFC | Se lee por `estudiantes.nfc_uid`, solo si el terminal lo soporta | `estudiantes.nfc_uid` |
| Carné digital de la app | Muestra el mismo código de barras | Método `app` en `/acceso/validar` |
| Estado activo | Viene del campo `activo` | `estudiantes.activo` |
| Permiso de acceso | Se concede si la credencial existe y el estudiante está activo | `app/services/verificacion.py` |
| Horario académico | Texto libre hasta que se defina su formato | `estudiantes.horario_academico` |
| Registro de intentos | Cada validación, permitida o no, queda en `registros_acceso` | `app/services/verificacion.py` |

## Puntos pendientes (sección 5 del protocolo)

1. Alcance definitivo: si incluye módulos de consulta interna y externa, y el enlace con Control de Estudios.
2. Momento del registro: si el estudiante se registra antes o después de inscribirse.
3. Campos obligatorios: qué se valida (pagos, materias, semestres cursados, citas).
4. Paso 3 del registro: qué método de verificación de identidad reemplaza la huella.
5. Hardware: qué lector NFC/RFID, lector de código de barras y pantalla estarán disponibles.
6. Confirmar si una credencial de un estudiante inactivo debe denegar el acceso, como indica la regla por defecto, o solo mostrar su estado.

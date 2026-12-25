"""Traduce los errores de PostgreSQL a respuestas HTTP con un mensaje que se pueda enseñar.

Así los endpoints no repiten try/except: las reglas las hace cumplir la base de datos
(claves únicas, claves foráneas, CHECK, triggers) y aquí solo se decide qué devolver.

Postgres explica el error en inglés ('Key (codigo)=(FI) already exists.'). De ahí se
sacan las columnas, los valores y la tabla para dar un mensaje en castellano que el
front enseña tal cual: «Ya existe uno con el mismo código: FI».
"""

import re

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

errs = psycopg.errors

# Nombres de columnas y tablas tal como se dicen en la pantalla.
COLUMNAS = {
    "codigo": "código",
    "nombre": "nombre",
    "email": "email",
    "pais": "país",
    "programa_id": "programa",
    "paso_id": "paso",
    "requiere_paso_id": "paso requerido",
    "profe_id": "profe",
    "recurso_id": "recurso",
    "tipo_documento_id": "tipo de documento",
    "orientadora_id": "orientadora",
    "asignatura": "asignatura",
    "orden": "orden",
    "url": "URL",
}
TABLAS = {
    "pais": "país",
    "programa": "programas",
    "paso": "pasos",
    "paso_dependencia": "dependencias entre pasos",
    "paso_documento_requerido": "pasos que lo piden",
    "tipo_documento": "tipo de documento",
    "recurso": "recursos",
    "profe": "profes",
    "profe_recurso": "recursos asignados",
    "profe_asignatura": "asignaturas",
    "evento_paso": "eventos registrados",
    "documento": "documentos subidos",
    "miembro_equipo": "equipo",
}

# 'Key (pais, codigo)=(IE, creche) already exists.'
# 'Key (codigo)=(IE) is still referenced from table "programa".'
# 'Key (programa_id)=(9999) is not present in table "programa".'
_CLAVE = re.compile(
    r'Key \((?P<columnas>[^)]*)\)=\((?P<valores>.*)\)(?: .*table "(?P<tabla>\w+)")?'
)


def _columnas(texto: str) -> str:
    nombres = [COLUMNAS.get(c.strip(), c.strip().replace("_", " ")) for c in texto.split(",")]
    return " y ".join([", ".join(nombres[:-1]), nombres[-1]]) if len(nombres) > 1 else nombres[0]


def _clave(exc: psycopg.Error) -> re.Match | None:
    return _CLAVE.search(exc.diag.message_detail or "")


def _respuesta(estado: int, mensaje: str) -> JSONResponse:
    return JSONResponse(status_code=estado, content={"detail": mensaje})


async def _unico(_: Request, exc: psycopg.Error) -> JSONResponse:
    clave = _clave(exc)
    if clave is None:
        return _respuesta(409, "Ya existe un registro con esos datos")
    return _respuesta(
        409, f"Ya existe uno con el mismo {_columnas(clave['columnas'])}: {clave['valores']}"
    )


async def _clave_foranea(_: Request, exc: psycopg.Error) -> JSONResponse:
    clave = _clave(exc)
    tabla = clave and clave["tabla"]
    if "still referenced" in (exc.diag.message_detail or ""):
        en_uso = f" (tiene {TABLAS.get(tabla, tabla)})" if tabla else ""
        return _respuesta(409, f"No se puede borrar: está en uso{en_uso}")
    if clave is None:
        return _respuesta(422, "Hace referencia a algo que no existe")
    return _respuesta(422, f"No existe ese {_columnas(clave['columnas'])}: {clave['valores']}")


async def _obligatorio(_: Request, exc: psycopg.Error) -> JSONResponse:
    columna = exc.diag.column_name or ""
    return _respuesta(422, f"Falta un dato obligatorio: {COLUMNAS.get(columna, columna)}")


async def _dato_no_valido(_: Request, exc: psycopg.Error) -> JSONResponse:
    # El nombre de la regla (p. ej. pais_codigo_check) ayuda a saber qué dato es.
    regla = exc.diag.constraint_name
    return _respuesta(422, f"Dato no válido{f' (regla {regla})' if regla else ''}")


async def _regla(_: Request, exc: psycopg.Error) -> JSONResponse:
    # Los triggers (dependencias circulares, eventos inmutables…) ya dan el mensaje en español.
    return _respuesta(422, exc.diag.message_primary or str(exc))


def registrar(app: FastAPI) -> None:
    app.add_exception_handler(errs.UniqueViolation, _unico)
    app.add_exception_handler(errs.ForeignKeyViolation, _clave_foranea)
    app.add_exception_handler(errs.CheckViolation, _dato_no_valido)
    app.add_exception_handler(errs.NotNullViolation, _obligatorio)
    app.add_exception_handler(errs.RaiseException, _regla)

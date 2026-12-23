"""Traduce los errores de PostgreSQL a respuestas HTTP con un mensaje que se pueda enseñar.

Así los endpoints no repiten try/except: las reglas las hace cumplir la base de datos
(claves únicas, claves foráneas, CHECK, triggers) y aquí solo se decide qué devolver.
"""

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

errs = psycopg.errors


def _detalle(exc: psycopg.Error) -> str:
    return exc.diag.message_detail or exc.diag.message_primary or str(exc)


def _respuesta(estado: int, mensaje: str) -> JSONResponse:
    return JSONResponse(status_code=estado, content={"detail": mensaje})


async def _unico(_: Request, exc: psycopg.Error) -> JSONResponse:
    return _respuesta(409, f"Ya existe un registro con esos datos. {_detalle(exc)}")


async def _clave_foranea(_: Request, exc: psycopg.Error) -> JSONResponse:
    if "still referenced" in _detalle(exc):
        return _respuesta(409, f"No se puede borrar: está en uso. {_detalle(exc)}")
    return _respuesta(422, f"Hace referencia a algo que no existe. {_detalle(exc)}")


async def _dato_no_valido(_: Request, exc: psycopg.Error) -> JSONResponse:
    return _respuesta(422, f"Dato no válido. {_detalle(exc)}")


async def _regla(_: Request, exc: psycopg.Error) -> JSONResponse:
    # Los triggers (dependencias circulares, eventos inmutables…) ya dan el mensaje en español.
    return _respuesta(422, exc.diag.message_primary or str(exc))


def registrar(app: FastAPI) -> None:
    app.add_exception_handler(errs.UniqueViolation, _unico)
    app.add_exception_handler(errs.ForeignKeyViolation, _clave_foranea)
    app.add_exception_handler(errs.CheckViolation, _dato_no_valido)
    app.add_exception_handler(errs.NotNullViolation, _dato_no_valido)
    app.add_exception_handler(errs.RaiseException, _regla)

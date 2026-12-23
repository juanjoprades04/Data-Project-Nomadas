"""Ficheros de los documentos (CV, guías docentes…) en Cloud Storage.

El mismo código sirve en local y en la nube:
  * Local y CI: STORAGE_EMULATOR_HOST apunta al emulador (fake-gcs-server de
    docker-compose); no hace falta cuenta de Google y el bucket se crea solo.
  * Cloud Run: sin esa variable, la librería usa el bucket real con la cuenta de
    servicio del despliegue.
La base de datos solo guarda la ruta (gs://bucket/...), nunca el fichero.
"""

import os
from functools import cache

from google.auth.credentials import AnonymousCredentials
from google.cloud import storage


def _nombre_bucket() -> str:
    bucket = os.environ.get("GCS_BUCKET")
    if not bucket:
        raise RuntimeError("Falta la variable de entorno GCS_BUCKET")
    return bucket


@cache
def _bucket() -> storage.Bucket:
    emulador = os.environ.get("STORAGE_EMULATOR_HOST")
    if emulador:
        cliente = storage.Client(
            project="local",
            credentials=AnonymousCredentials(),
            client_options={"api_endpoint": emulador},
        )
        bucket = cliente.bucket(_nombre_bucket())
        if not bucket.exists():
            bucket.create()
        return bucket
    return storage.Client().bucket(_nombre_bucket())


def _blob(uri: str) -> storage.Blob:
    prefijo = f"gs://{_nombre_bucket()}/"
    if not uri.startswith(prefijo):
        raise ValueError(f"La ruta no es de este bucket: {uri}")
    return _bucket().blob(uri.removeprefix(prefijo))


def subir(ruta: str, contenido: bytes, mime_type: str) -> str:
    """Guarda el fichero en `ruta` dentro del bucket y devuelve su gs://…"""
    _bucket().blob(ruta).upload_from_string(contenido, content_type=mime_type)
    return f"gs://{_nombre_bucket()}/{ruta}"


def descargar(uri: str) -> bytes:
    return _blob(uri).download_as_bytes()


def borrar(uri: str) -> None:
    """Borra el fichero; si ya no estaba, no pasa nada."""
    blob = _blob(uri)
    if blob.exists():
        blob.delete()

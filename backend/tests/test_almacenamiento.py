"""Tests del almacenamiento contra el emulador de Cloud Storage (fake-gcs-server).

Se saltan si no hay STORAGE_EMULATOR_HOST. En la CI los lanza el job `api`.
"""

import os
import uuid

import pytest
from google.api_core.exceptions import NotFound

from app import almacenamiento

pytestmark = pytest.mark.skipif(
    not os.environ.get("STORAGE_EMULATOR_HOST"), reason="sin emulador de Cloud Storage"
)


def test_subir_descargar_y_borrar():
    ruta = f"tests/{uuid.uuid4()}/cv.pdf"
    uri = almacenamiento.subir(ruta, b"%PDF-1.4 prueba", "application/pdf")
    assert uri == f"gs://{os.environ['GCS_BUCKET']}/{ruta}"
    assert almacenamiento.descargar(uri) == b"%PDF-1.4 prueba"

    almacenamiento.borrar(uri)
    almacenamiento.borrar(uri)  # borrar dos veces no falla
    with pytest.raises(NotFound):
        almacenamiento.descargar(uri)


def test_rechaza_rutas_de_otro_bucket():
    with pytest.raises(ValueError):
        almacenamiento.descargar("gs://otro-bucket/cv.pdf")

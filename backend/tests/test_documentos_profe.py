"""Tests de los documentos de la profe: subir, listar, descargar, revisar y borrar.

Necesitan base de datos y el emulador de Cloud Storage; sin emulador se saltan.
"""

import os
from datetime import date, timedelta

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("STORAGE_EMULATOR_HOST"), reason="sin emulador de Cloud Storage"
)

PDF = b"%PDF-1.4 curriculum de prueba"


@pytest.fixture
def profe(client):
    """URL de documentos de una profe nueva de primaria y su programa."""
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    profe_id = client.post("/profes", json={"programa_id": primaria["id"]}).json()["id"]
    return f"/profes/{profe_id}/documentos", primaria


def _tipo(client, codigo):
    return next(t["id"] for t in client.get("/tipos-documento").json() if t["codigo"] == codigo)


def _subir(
    client, url, tipo, nombre="Mi CV (final).pdf", contenido=PDF, mime="application/pdf", **form
):
    return client.post(
        url,
        files={"fichero": (nombre, contenido, mime)},
        data={"tipo_documento_id": tipo, **form},
    )


def test_subir_listar_y_descargar(client, profe):
    url, _ = profe
    r = _subir(client, url, _tipo(client, "titulo"))
    assert r.status_code == 201
    doc = r.json()
    assert doc["nombre_archivo"] == "Mi_CV_final_.pdf"
    assert doc["tipo"] == "Título universitario"
    assert (doc["estado"], doc["tamano_bytes"]) == ("subido", len(PDF))

    assert [d["id"] for d in client.get(url).json()] == [doc["id"]]
    fichero = client.get(f"{url}/{doc['id']}/fichero")
    assert fichero.content == PDF
    assert fichero.headers["content-type"] == "application/pdf"
    assert "Mi_CV_final_.pdf" in fichero.headers["content-disposition"]


def test_varias_guias_docentes_del_mismo_tipo(client, profe):
    url, _ = profe
    guias = _tipo(client, "guias_docentes")
    for n in range(3):
        assert _subir(client, url, guias, nombre=f"guia_{n}.pdf").status_code == 201
    assert len(client.get(url).json()) == 3


def test_caducidad_segun_el_tipo(client, profe):
    url, _ = profe
    hace_40_dias = (date.today() - timedelta(days=40)).isoformat()
    doc = _subir(client, url, _tipo(client, "garda_vetting"), fecha_emision=hace_40_dias).json()
    assert doc["caducado"] is True  # el Garda Vetting caduca a los 30 días


def test_revisar(client, profe):
    url, _ = profe
    doc = _subir(client, url, _tipo(client, "titulo")).json()
    orientadora = client.get("/equipo").json()[0]
    r = client.patch(
        f"{url}/{doc['id']}",
        json={
            "estado": "rechazado",
            "comentario_revision": "Falta la apostilla",
            "revisado_por": orientadora["id"],
        },
    )
    assert r.status_code == 200
    revisado = r.json()
    assert (revisado["estado"], revisado["revisado_por"]) == ("rechazado", orientadora["nombre"])


def test_borrar_quita_fila_y_fichero(client, profe):
    url, _ = profe
    doc = _subir(client, url, _tipo(client, "titulo")).json()
    assert client.delete(f"{url}/{doc['id']}").status_code == 204
    assert client.get(url).json() == []
    assert client.get(f"{url}/{doc['id']}/fichero").status_code == 404


def test_formatos_y_tamano(client, profe):
    url, _ = profe
    titulo = _tipo(client, "titulo")
    exe_disfrazado = _subir(client, url, titulo, nombre="virus.exe", mime="application/pdf")
    assert exe_disfrazado.status_code == 422
    assert _subir(client, url, titulo, nombre="cv.pdf", mime="text/html").status_code == 422
    assert _subir(client, url, titulo, contenido=b"").status_code == 422
    grande = b"0" * (10 * 1024 * 1024 + 1)
    assert _subir(client, url, titulo, contenido=grande).status_code == 413


def test_paso_de_otro_programa_o_tipo_inexistente(client, profe):
    url, _ = profe
    creche = next(p for p in client.get("/programas").json() if p["codigo"] == "creche")
    otro_paso = creche["pasos"][0]["id"]
    assert _subir(client, url, _tipo(client, "titulo"), paso_id=otro_paso).status_code == 422
    assert _subir(client, url, 9999).status_code == 422


def test_documento_de_otra_profe_da_404(client, profe):
    url, _ = profe
    doc = _subir(client, url, _tipo(client, "titulo")).json()
    otra = client.get("/profes").json()[0]["id"]
    assert client.get(f"/profes/{otra}/documentos/{doc['id']}/fichero").status_code == 404

"""Tests de /mi/documentos: la profe ve, sube y descarga los suyos, y nada más.

Necesitan base de datos y el emulador de Cloud Storage; sin emulador se saltan.
"""

import os

import pytest

pytestmark = pytest.mark.skipif(
    not os.environ.get("STORAGE_EMULATOR_HOST"), reason="sin emulador de Cloud Storage"
)

PDF = b"%PDF-1.4 titulo de prueba"


def _id(cliente, codigo):
    return next(p["id"] for p in cliente.get("/profes").json() if p["codigo"] == codigo)


def _tipo(cliente, codigo="titulo"):
    return next(t["id"] for t in cliente.get("/tipos-documento").json() if t["codigo"] == codigo)


def _subir(cliente, url, tipo, nombre="Mi título.pdf", contenido=PDF, mime="application/pdf"):
    return cliente.post(
        url, files={"fichero": (nombre, contenido, mime)}, data={"tipo_documento_id": tipo}
    )


def test_sube_ve_y_descarga_el_suyo(como):
    tipo = _tipo(como("admin"))
    profe = como("profe")  # P0005
    r = _subir(profe, "/mi/documentos", tipo)
    assert r.status_code == 201
    doc = r.json()
    assert (doc["estado"], doc["subido_por_profe"]) == ("subido", True)
    assert doc["id"] in {d["id"] for d in profe.get("/mi/documentos").json()}
    assert profe.get(f"/mi/documentos/{doc['id']}/fichero").content == PDF

    # El equipo lo ve en su ficha, igual.
    admin = como("admin")
    en_gestion = admin.get(f"/profes/{_id(admin, 'P0005')}/documentos").json()
    assert doc["id"] in {d["id"] for d in en_gestion}


def test_ve_la_revision_del_equipo(como):
    tipo = _tipo(como("admin"))
    doc = _subir(como("profe"), "/mi/documentos", tipo).json()
    admin = como("admin")
    revision = {"estado": "rechazado", "comentario_revision": "Está borroso"}
    admin.patch(f"/profes/{_id(admin, 'P0005')}/documentos/{doc['id']}", json=revision)

    mio = next(d for d in como("profe").get("/mi/documentos").json() if d["id"] == doc["id"])
    assert (mio["estado"], mio["comentario_revision"]) == ("rechazado", "Está borroso")


def test_mismos_limites_que_en_la_gestion(como):
    tipo = _tipo(como("admin"))
    profe = como("profe")
    malo = _subir(profe, "/mi/documentos", tipo, nombre="virus.exe", mime="application/pdf")
    assert malo.status_code == 422
    grande = _subir(profe, "/mi/documentos", tipo, contenido=b"x" * (10 * 1024 * 1024 + 1))
    assert grande.status_code == 413


def test_no_ve_ni_descarga_los_de_otra(como):
    admin = como("admin")
    otra = f"/profes/{_id(admin, 'P0417')}/documentos"
    ajeno = _subir(admin, otra, _tipo(admin)).json()["id"]

    profe = como("profe")
    assert ajeno not in {d["id"] for d in profe.get("/mi/documentos").json()}
    r = profe.get(f"/mi/documentos/{ajeno}/fichero")
    assert r.status_code == 404  # igual que si no existiera


def test_no_puede_borrar_ni_revisar(como):
    tipo = _tipo(como("admin"))
    profe = como("profe")
    doc = _subir(profe, "/mi/documentos", tipo).json()["id"]
    # No existen esas rutas: borrar se lo pide a su orientadora.
    assert profe.delete(f"/mi/documentos/{doc}").status_code == 404
    assert profe.patch(f"/mi/documentos/{doc}", json={"estado": "aprobado"}).status_code == 404
    mio = next(d for d in profe.get("/mi/documentos").json() if d["id"] == doc)
    assert mio["estado"] == "subido"


def test_una_profe_finalizada_ya_no_sube(como):
    admin = como("admin")
    tipo = _tipo(admin)
    admin.patch(f"/profes/{_id(admin, 'P0005')}", json={"estado": "finalizada"})

    profe = como("profe")
    r = _subir(profe, "/mi/documentos", tipo)
    assert r.status_code == 403 and "terminado" in r.json()["detail"]
    assert profe.get("/mi/documentos").status_code == 200  # pero sigue viendo los suyos

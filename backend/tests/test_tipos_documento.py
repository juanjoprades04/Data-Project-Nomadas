"""Tests de tipos de documento: listar, crear, editar y borrar."""


def _tipo(client, codigo):
    return next(t for t in client.get("/tipos-documento").json() if t["codigo"] == codigo)


def test_listar_tipos_del_seed(client):
    garda = _tipo(client, "garda_vetting")
    assert garda["caduca_en_dias"] == 30
    assert _tipo(client, "titulo")["pasos_que_lo_piden"] == 2  # papeles de primaria y secundaria


def test_crear_editar_y_borrar(client):
    r = client.post("/tipos-documento", json={"codigo": "cv", "nombre": "Currículum"})
    assert r.status_code == 201
    cv = r.json()
    assert cv["caduca_en_dias"] is None

    r = client.patch(f"/tipos-documento/{cv['id']}", json={"caduca_en_dias": 365})
    assert r.json()["caduca_en_dias"] == 365
    r = client.patch(f"/tipos-documento/{cv['id']}", json={"caduca_en_dias": None})
    assert r.json()["caduca_en_dias"] is None

    assert client.delete(f"/tipos-documento/{cv['id']}").status_code == 204
    assert all(t["codigo"] != "cv" for t in client.get("/tipos-documento").json())


def test_codigo_repetido_da_409(client):
    r = client.post("/tipos-documento", json={"codigo": "titulo", "nombre": "Otro título"})
    assert r.status_code == 409


def test_caducidad_no_valida_da_422(client):
    r = client.post("/tipos-documento", json={"codigo": "x", "nombre": "X", "caduca_en_dias": 0})
    assert r.status_code == 422


def test_tipo_que_pide_un_paso_no_se_borra(client):
    assert client.delete(f"/tipos-documento/{_tipo(client, 'titulo')['id']}").status_code == 409


def test_inexistente_da_404(client):
    assert client.patch("/tipos-documento/9999", json={"nombre": "X"}).status_code == 404
    assert client.delete("/tipos-documento/9999").status_code == 404

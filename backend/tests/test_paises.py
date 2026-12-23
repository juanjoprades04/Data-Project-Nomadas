"""Tests de países: listar, crear, editar y borrar."""


def test_listar_incluye_irlanda(client):
    paises = client.get("/paises").json()
    irlanda = next(p for p in paises if p["codigo"] == "IE")
    assert irlanda["nombre"] == "Irlanda"
    assert irlanda["programas"] == 3


def test_crear_editar_y_borrar(client):
    r = client.post("/paises", json={"codigo": "fi", "nombre": "Finlandia"})
    assert r.status_code == 201
    assert r.json() == {"codigo": "FI", "nombre": "Finlandia", "activo": True}

    r = client.patch("/paises/FI", json={"activo": False})
    assert r.json()["activo"] is False

    assert client.delete("/paises/fi").status_code == 204
    assert all(p["codigo"] != "FI" for p in client.get("/paises").json())


def test_codigo_repetido_da_409(client):
    r = client.post("/paises", json={"codigo": "IE", "nombre": "Otra Irlanda"})
    assert r.status_code == 409


def test_codigo_no_valido_da_422(client):
    assert client.post("/paises", json={"codigo": "FIN", "nombre": "X"}).status_code == 422


def test_pais_con_programas_no_se_borra(client):
    r = client.delete("/paises/IE")
    assert r.status_code == 409
    assert "en uso" in r.json()["detail"]
    # la conexión sigue viva tras el error: el país sigue ahí
    assert any(p["codigo"] == "IE" for p in client.get("/paises").json())


def test_editar_sin_cambios_o_inexistente(client):
    assert client.patch("/paises/IE", json={}).status_code == 422
    assert client.patch("/paises/ZZ", json={"nombre": "Nada"}).status_code == 404
    assert client.delete("/paises/ZZ").status_code == 404

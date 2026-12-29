"""Tests de los mensajes de error: los de Postgres llegan en castellano al front."""


def test_duplicado_dice_que_campo_y_valor(client):
    r = client.post("/paises", json={"codigo": "IE", "nombre": "Otra Irlanda"})
    assert r.json()["detail"] == "Ya existe uno con el mismo código: IE"


def test_duplicado_de_varias_columnas(client):
    r = client.post("/programas", json={"pais": "IE", "codigo": "creche", "nombre": "Otra"})
    assert r.status_code == 409
    assert r.json()["detail"] == "Ya existe uno con el mismo país y código: IE, creche"


def test_borrar_algo_en_uso_dice_por_que(client):
    r = client.delete("/paises/IE")
    assert r.json()["detail"] == "No se puede borrar: está en uso (tiene programas)"


def test_referencia_a_algo_que_no_existe(client):
    r = client.post("/programas", json={"pais": "ZZ", "codigo": "nuevo", "nombre": "Nuevo"})
    assert r.status_code == 422
    assert r.json()["detail"] == "No existe ese país: ZZ"


def test_ningun_mensaje_lleva_ingles_de_postgres(client):
    respuestas = [
        client.post("/paises", json={"codigo": "IE", "nombre": "X"}),
        client.delete("/paises/IE"),
        client.post("/programas", json={"pais": "ZZ", "codigo": "x", "nombre": "X"}),
    ]
    for r in respuestas:
        assert not any(p in r.json()["detail"] for p in ("Key", "already", "referenced", "table"))

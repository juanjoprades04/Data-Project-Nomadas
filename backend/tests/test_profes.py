"""Tests de profes: listado, alta, ficha, estado y registro de pasos."""


def _programa_id(client, codigo, pais="IE"):
    programas = client.get("/programas", params={"pais": pais}).json()
    return next(p["id"] for p in programas if p["codigo"] == codigo)


def test_listar_profes_y_filtrar(client):
    profes = client.get("/profes").json()
    assert any(p["codigo"] == "P0417" for p in profes)
    creche = _programa_id(client, "creche")
    solo_creche = client.get("/profes", params={"programa_id": creche}).json()
    assert solo_creche and all(p["programa_id"] == creche for p in solo_creche)
    assert len(client.get("/profes", params={"pais": "ie"}).json()) == len(profes)
    assert client.get("/profes", params={"pais": "FI"}).json() == []


def test_alta_con_codigo_automatico(client):
    r = client.post("/profes", json={"programa_id": _programa_id(client, "creche")})
    assert r.status_code == 201
    nueva = r.json()
    assert nueva["codigo"].startswith("P")

    ficha = client.get(f"/profes/{nueva['id']}").json()
    assert ficha["programa"] == "creche"
    assert ficha["estado"] == "activa"
    assert [p["estado"] for p in ficha["pasos"]] == ["pendiente"] * 6


def test_alta_programa_desconocido(client):
    assert client.post("/profes", json={"programa_id": 9999}).status_code == 422


def test_alta_en_programa_desactivado(client):
    creche = _programa_id(client, "creche")
    client.patch(f"/programas/{creche}", json={"activo": False})
    r = client.post("/profes", json={"programa_id": creche})
    assert r.status_code == 422
    assert "desactivado" in r.json()["detail"]


def test_alta_en_otro_pais_con_el_mismo_codigo(client):
    client.post("/paises", json={"codigo": "FI", "nombre": "Finlandia"})
    fi = client.post(
        "/programas", json={"pais": "FI", "codigo": "primaria", "nombre": "Primaria"}
    ).json()
    nueva = client.post("/profes", json={"programa_id": fi["id"]}).json()
    ficha = client.get(f"/profes/{nueva['id']}").json()
    assert (ficha["pais"], ficha["programa"]) == ("FI", "primaria")


def test_alta_codigo_repetido(client):
    primaria = _programa_id(client, "primaria")
    r = client.post("/profes", json={"programa_id": primaria, "codigo": "P0417"})
    assert r.status_code == 409


def test_registrar_paso_y_cambiar_estado(client):
    nueva = client.post("/profes", json={"programa_id": _programa_id(client, "creche")}).json()
    ficha = client.get(f"/profes/{nueva['id']}").json()
    primer_paso = ficha["pasos"][0]

    r = client.post(
        f"/profes/{nueva['id']}/eventos", json={"paso_id": primer_paso["id"], "estado": "hecho"}
    )
    assert r.status_code == 201
    assert r.json()["fecha_real"] is not None

    ficha = client.get(f"/profes/{nueva['id']}").json()
    assert ficha["pasos"][0]["estado"] == "hecho"
    assert len(ficha["eventos"]) == 1

    r = client.patch(f"/profes/{nueva['id']}", json={"estado": "pausada"})
    assert r.json()["estado"] == "pausada"


def test_la_ficha_dice_que_le_falta_a_un_paso_bloqueado(client):
    nueva = client.post("/profes", json={"programa_id": _programa_id(client, "creche")}).json()
    pasos = client.get(f"/profes/{nueva['id']}").json()["pasos"]
    bloqueado = next(p for p in pasos if p["bloqueado"])
    por_nombre = {p["nombre"]: p for p in pasos}
    assert bloqueado["faltan"] and set(bloqueado["faltan"]) <= por_nombre.keys()
    assert all(p["faltan"] == [] for p in pasos if not p["bloqueado"])

    for nombre in bloqueado["faltan"]:
        evento = {"paso_id": por_nombre[nombre]["id"], "estado": "hecho"}
        client.post(f"/profes/{nueva['id']}/eventos", json=evento)
    pasos = client.get(f"/profes/{nueva['id']}").json()["pasos"]
    ahora = next(p for p in pasos if p["id"] == bloqueado["id"])
    assert not ahora["bloqueado"] and ahora["faltan"] == []


def test_paso_de_otro_programa(client):
    nueva = client.post("/profes", json={"programa_id": _programa_id(client, "creche")}).json()
    primaria = next(p for p in client.get("/programas").json() if p["codigo"] == "primaria")
    r = client.post(
        f"/profes/{nueva['id']}/eventos",
        json={"paso_id": primaria["pasos"][0]["id"], "estado": "en_curso"},
    )
    assert r.status_code == 422


def test_profe_inexistente(client):
    r = client.get("/profes/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404

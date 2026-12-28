"""Tests de GET /mi/recorrido: la profe ve su recorrido y solo el suyo."""

HECHO = {"hecho", "no_aplica"}


def _id(cliente, codigo):
    return next(p["id"] for p in cliente.get("/profes").json() if p["codigo"] == codigo)


def test_la_profe_ve_su_recorrido_igual_que_su_ficha(como):
    ficha = como("admin").get(f"/profes/{_id(como('admin'), 'P0005')}").json()

    r = como("profe").get("/mi/recorrido")  # como("profe") es P0005
    assert r.status_code == 200
    mio = r.json()
    assert mio["codigo"] == "P0005" and mio["programa"] == ficha["programa"]
    assert mio["pais_nombre"] and "orientadora" in mio and "ritmo" not in mio
    assert mio["pasos"] == ficha["pasos"]
    assert mio["pasos_total"] == len(mio["pasos"])
    assert mio["pasos_hechos"] == sum(p["estado"] in HECHO for p in mio["pasos"])


def test_ahora_son_los_pasos_que_puede_hacer_ya(como):
    mio = como("profe").get("/mi/recorrido").json()
    por_id = {p["id"]: p for p in mio["pasos"]}
    assert mio["ahora"], "P0005 tiene algo por hacer"
    for paso_id in mio["ahora"]:
        assert por_id[paso_id]["estado"] not in HECHO and not por_id[paso_id]["bloqueado"]

    # Cuando el equipo apunta uno como hecho, deja de estar en "ahora".
    primero = mio["ahora"][0]
    admin = como("admin")
    evento = {"paso_id": primero, "estado": "hecho"}
    admin.post(f"/profes/{_id(admin, 'P0005')}/eventos", json=evento)
    assert primero not in como("profe").get("/mi/recorrido").json()["ahora"]


def test_no_se_puede_pedir_el_de_otra(como):
    otra = _id(como("admin"), "P0417")
    r = como("profe").get("/mi/recorrido", params={"profe_id": otra, "id": otra})
    assert r.json()["codigo"] == "P0005"

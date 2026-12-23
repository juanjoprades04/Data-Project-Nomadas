"""Tests de la analítica: que cada vista responde, filtra y da 404 donde toca."""

NADIE = "00000000-0000-0000-0000-000000000000"


def _profe_id(client, codigo):
    return next(p["id"] for p in client.get("/profes").json() if p["codigo"] == codigo)


def test_resumen(client):
    r = client.get("/analitica/resumen").json()
    assert r["profesores"] == 19 and r["finalizados"] == 3


def test_progreso_filtra_por_pais_y_programa(client):
    todos = client.get("/analitica/progreso").json()
    assert len(todos) == 19
    assert client.get("/analitica/progreso", params={"pais": "fi"}).json() == []
    creche = next(p["id"] for p in client.get("/programas").json() if p["codigo"] == "creche")
    solo = client.get("/analitica/progreso", params={"programa_id": creche}).json()
    assert solo and all(p["programa_id"] == creche for p in solo)


def test_alertas_cuellos_y_referencias_responden(client):
    assert isinstance(client.get("/analitica/alertas").json(), list)
    cuellos = client.get("/analitica/cuellos-botella", params={"pais": "IE"}).json()
    assert {"paso", "retrasados", "expedientes_bloqueados"} <= cuellos[0].keys()
    referencias = client.get("/analitica/referencias").json()
    assert {"p50", "p75", "p90"} <= referencias[0].keys()


def test_pasos_y_acciones_de_una_profe(client):
    p0417 = _profe_id(client, "P0417")
    pasos = client.get(f"/analitica/profes/{p0417}/pasos").json()
    assert [p["orden"] for p in pasos] == [1, 2, 3, 4, 5, 6]
    assert isinstance(client.get(f"/analitica/profes/{p0417}/acciones").json(), list)


def test_profe_inexistente_da_404(client):
    assert client.get(f"/analitica/profes/{NADIE}/pasos").status_code == 404
    assert client.get(f"/analitica/profes/{NADIE}/acciones").status_code == 404


def test_recalcular_ritmos(client):
    r = client.post("/analitica/recalcular-ritmos")
    assert r.status_code == 200 and r.json()["pasos_con_referencia"] > 0

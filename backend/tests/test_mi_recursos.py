"""Tests de GET /mi/recursos: la profe ve sus recursos, con la nota del equipo."""


def _p0005(cliente):
    return next(p["id"] for p in cliente.get("/profes").json() if p["codigo"] == "P0005")


def test_ve_lo_que_le_asigna_el_equipo_con_su_nota(como):
    admin = como("admin")
    profe = _p0005(admin)
    nuevo = {
        "titulo": "Cómo preparar la entrevista",
        "tipo": "video",
        "url": "https://example.com/",
    }
    recurso = admin.post("/recursos", json=nuevo).json()["id"]
    admin.put(f"/profes/{profe}/recursos/{recurso}", json={"nota": "Antes del jueves"})
    en_gestion = admin.get(f"/profes/{profe}/recursos").json()

    r = como("profe").get("/mi/recursos")  # como("profe") es P0005
    assert r.status_code == 200
    mios = r.json()
    assert mios == en_gestion
    asignado = next(x for x in mios if x["id"] == recurso)
    assert (asignado["origen"], asignado["nota"]) == ("asignado", "Antes del jueves")
    assert asignado["asignado_por"] == "Administradora Demo"


def test_no_ve_lo_asignado_a_otra(como):
    admin = como("admin")
    otra = next(p["id"] for p in admin.get("/profes").json() if p["codigo"] == "P0417")
    nuevo = {"titulo": "Solo para P0417", "tipo": "enlace", "url": "https://example.com/"}
    recurso = admin.post("/recursos", json=nuevo).json()["id"]
    admin.put(f"/profes/{otra}/recursos/{recurso}", json={})

    assert recurso not in {x["id"] for x in como("profe").get("/mi/recursos").json()}

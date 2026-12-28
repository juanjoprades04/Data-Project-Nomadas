"""Tests de /mi/datos: la profe ve sus datos y solo corrige su teléfono."""

from app.main import app
from app.sesion import usuario_opcional


def _datos_en_gestion(admin):
    p0005 = next(p["id"] for p in admin.get("/profes").json() if p["codigo"] == "P0005")
    return admin.get(f"/profes/{p0005}/datos-personales").json()


def test_ve_sus_datos(como):
    r = como("profe").get("/mi/datos")  # como("profe") es P0005, Lucía Martín
    assert r.status_code == 200
    assert r.json() == {
        "nombre": "Lucía Martín",
        "email": "lucia.martin@example.com",
        "telefono": None,
    }


def test_corrige_su_telefono_y_el_equipo_lo_ve(como):
    r = como("profe").patch("/mi/datos", json={"telefono": "+353 87 123 4567"})
    assert r.status_code == 200 and r.json()["telefono"] == "+353 87 123 4567"
    assert _datos_en_gestion(como("admin"))["telefono"] == "+353 87 123 4567"

    assert como("profe").patch("/mi/datos", json={"telefono": None}).json()["telefono"] is None


def test_telefono_no_valido(como):
    assert como("profe").patch("/mi/datos", json={"telefono": "llámame"}).status_code == 422


def test_no_cambia_ni_su_nombre_ni_su_email(como):
    profe = como("profe")
    for cambio in ({"nombre": "Otra"}, {"email": "otra@example.com"}):
        assert profe.patch("/mi/datos", json=cambio).status_code == 422
    assert profe.patch("/mi/datos", json={}).status_code == 422  # nada que cambiar
    datos = _datos_en_gestion(como("admin"))
    assert (datos["nombre"], datos["email"]) == ("Lucía Martín", "lucia.martin@example.com")


def test_sin_datos_personales_da_404(como):
    como("profe")
    lucia = app.dependency_overrides[usuario_opcional]  # su sesión, antes de borrar el nombre
    admin = como("admin")
    p0005 = next(p["id"] for p in admin.get("/profes").json() if p["codigo"] == "P0005")
    admin.delete(f"/profes/{p0005}/datos-personales")  # derecho al olvido

    app.dependency_overrides[usuario_opcional] = lucia
    assert admin.get("/mi/datos").status_code == 404

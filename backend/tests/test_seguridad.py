"""Tests del cifrado de contraseñas y de los códigos (no necesitan base de datos)."""

from app.seguridad import cifrar, comprobar, nuevo_codigo, resumen


def test_la_contraseña_no_se_guarda_en_claro():
    h = cifrar("una contraseña larga")
    assert "una contraseña larga" not in h
    assert h.startswith("$argon2id$")


def test_comprobar_acepta_la_buena_y_rechaza_la_mala():
    h = cifrar("una contraseña larga")
    assert comprobar(h, "una contraseña larga")
    assert not comprobar(h, "otra contraseña")


def test_la_misma_contraseña_da_hashes_distintos():
    # Cada hash lleva su propia sal: dos personas con la misma contraseña no se delatan.
    assert cifrar("igual para las dos") != cifrar("igual para las dos")


def test_sin_cuenta_o_con_un_hash_roto_nunca_entra():
    assert not comprobar(None, "ninguna contraseña coincide con esta")
    assert not comprobar("esto no es un hash", "lo que sea")


def test_los_codigos_son_largos_y_distintos():
    a, b = nuevo_codigo(), nuevo_codigo()
    assert a != b and len(a) >= 40


def test_el_resumen_es_estable_y_no_contiene_el_codigo():
    codigo = nuevo_codigo()
    assert resumen(codigo) == resumen(codigo)
    assert codigo not in resumen(codigo) and len(resumen(codigo)) == 64

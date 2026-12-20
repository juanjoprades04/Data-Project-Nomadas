"""Genera el bloque de profes inventadas de db/seed.sql.

Escribe por pantalla el SQL; se pega en seed.sql entre las marcas
"-- >>> profes generadas" y "-- <<< profes generadas".
Uso:  python3 scripts/generar_seed_profes.py
Las fechas van relativas a CURRENT_DATE para que el panel salga igual
el día que se cargue. Datos 100 % inventados.
"""

import random

random.seed(4)

# Duración típica (días) de cada paso, para inventar pasos ya terminados.
DURACION = {
    "creche": [
        ("punto_partida", (5, 20)),
        ("cv_carta", (19, 60)),
        ("busqueda", (7, 25)),
        ("oferta_papeles", (10, 30)),
        ("mudanza", (30, 52)),
        ("llegada", (10, 30)),
    ],
    "tc": [
        ("papeles", (20, 50)),
        ("solicitud_tc", (5, 15)),
        ("espera_numero", (59, 94)),
        ("cv_formulario", (5, 20)),
        ("busqueda", (10, 30)),
        ("mudanza_alta", (30, 52)),
    ],
}

# (código, programa, paso en el que está o 'finalizada', días en ese paso, nombre inventado)
PROFES = [
    ("P0001", "creche", "punto_partida", 5, "Laura Pérez"),
    ("P0002", "creche", "punto_partida", 30, "Ana Ruiz"),  # lenta
    ("P0003", "creche", "cv_carta", 12, "Nuria Ferrer"),
    ("P0004", "creche", "cv_carta", 78, "Irene García"),  # parada
    ("P0005", "creche", "busqueda", 9, "Lucía Martín"),
    ("P0006", "creche", "busqueda", 4, "Carla Sanz"),
    ("P0007", "creche", "oferta_papeles", 40, "Elena Vila"),  # lenta
    ("P0008", "creche", "mudanza", 58, "Sara López"),
    ("P0009", "creche", "llegada", 10, "Marina Torres"),
    ("P0010", "creche", "finalizada", 20, "Rocío Blanco"),
    ("P0011", "creche", "finalizada", 45, "Alba Díaz"),
    ("P0013", "primaria", "espera_numero", 131, "Pablo Moreno"),  # parado
    ("P0014", "primaria", "espera_numero", 40, "Clara Jiménez"),
    ("P0015", "primaria", "papeles", 22, "Andrea Navarro"),
    ("P0016", "primaria", "busqueda", 15, "Teresa Quintana"),
    ("P0017", "primaria", "finalizada", 30, "Mario Esteve"),
    ("P0019", "secundaria", "papeles", 3, "Inés Herrero"),
    ("P0020", "secundaria", "espera_numero", 70, "Jorge Martí"),
]
ASIGNATURAS = {"P0019": ["Inglés"], "P0020": ["Matemáticas", "Física"]}


def q(s):
    return "'" + s.replace("'", "''") + "'"


def main():
    out = []
    w = out.append
    w("-- >>> profes generadas (scripts/generar_seed_profes.py, no editar a mano)")
    perfiles, personales, eventos = [], [], []
    for codigo, programa, actual, dias_actual, nombre in PROFES:
        pasos = DURACION["creche" if programa == "creche" else "tc"]
        codigos = [c for c, _ in pasos]
        n_hechos = len(pasos) if actual == "finalizada" else codigos.index(actual)
        durs = [random.randint(*rango) for _, rango in pasos[:n_hechos]]
        hace = sum(durs) + dias_actual  # días desde el alta
        estado = "finalizada" if actual == "finalizada" else "activa"
        perfiles.append(f"  ({q(codigo)}, {q(programa)}, {hace}, {q(estado)})")
        email = (
            nombre.lower()
            .replace(" ", ".")
            .translate(str.maketrans("áéíóúñ", "aeioun"))
            + "@example.com"
        )
        personales.append(f"  ({q(codigo)}, {q(nombre)}, {q(email)})")
        t = hace
        for (paso, _), d in zip(pasos, durs):
            t -= d
            eventos.append(f"  ({q(codigo)}, {q(paso)}, 'hecho', {t})")
        if actual != "finalizada":
            eventos.append(f"  ({q(codigo)}, {q(actual)}, 'en_curso', {t})")

    w("INSERT INTO profe (codigo, programa_id, fecha_alta, estado, orientadora_id)")
    w("SELECT v.codigo, pg.id, CURRENT_DATE - v.hace, v.estado::estado_profe,")
    w("       (SELECT id FROM miembro_equipo LIMIT 1)")
    w("FROM (VALUES")
    w(",\n".join(perfiles))
    w(") AS v(codigo, programa, hace, estado)")
    w("JOIN programa pg ON pg.codigo = v.programa;")
    w("")
    w("INSERT INTO privado.profe_datos_personales (profe_id, nombre, email)")
    w("SELECT pr.id, v.nombre, v.email")
    w("FROM (VALUES")
    w(",\n".join(personales))
    w(") AS v(codigo, nombre, email)")
    w("JOIN profe pr ON pr.codigo = v.codigo;")
    w("")
    w("INSERT INTO profe_asignatura (profe_id, asignatura)")
    w("SELECT pr.id, v.asignatura FROM (VALUES")
    w(",\n".join(f"  ({q(c)}, {q(a)})" for c, lst in ASIGNATURAS.items() for a in lst))
    w(") AS v(codigo, asignatura)")
    w("JOIN profe pr ON pr.codigo = v.codigo;")
    w("")
    w("-- fecha_registro = un día después de fecha_real (se apunta al día siguiente)")
    w("INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_registro, origen)")
    w("SELECT pr.id, p.id, v.estado::estado_paso, CURRENT_DATE - v.hace,")
    w("       (CURRENT_DATE - v.hace + 1)::timestamptz, 'equipo'")
    w("FROM (VALUES")
    w(",\n".join(eventos))
    w(") AS v(codigo, paso, estado, hace)")
    w("JOIN profe pr ON pr.codigo = v.codigo")
    w("JOIN paso p   ON p.programa_id = pr.programa_id AND p.codigo = v.paso;")
    w("")
    w("-- Ejemplo de corrección (R1): a Lucía (P0005) le marcaron 'busqueda' como hecha")
    w("-- por error. No se edita: se añade un evento nuevo que la devuelve a en_curso.")
    w("INSERT INTO evento_paso (profe_id, paso_id, estado, fecha_real, fecha_registro, origen, nota)")
    w("SELECT pr.id, p.id, v.estado::estado_paso, CURRENT_DATE - 2, now() - v.antes, 'equipo', v.nota")
    w("FROM (VALUES")
    w("  ('hecho',    interval '1 day', 'Apuntado por error'),")
    w("  ('en_curso', interval '0',     'Corrige el error de ayer: aún no tiene oferta')")
    w(") AS v(estado, antes, nota)")
    w("JOIN profe pr ON pr.codigo = 'P0005'")
    w("JOIN paso p   ON p.programa_id = pr.programa_id AND p.codigo = 'busqueda';")
    w("-- <<< profes generadas")
    print("\n".join(out))


if __name__ == "__main__":
    main()

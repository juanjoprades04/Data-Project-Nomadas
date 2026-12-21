#!/usr/bin/env python3
"""Carga el fichero histórico de la empresa en la tabla `historico_raw`.

Uso:
    python scripts/cargar_historico.py data/historico.csv            # solo carga
    python scripts/cargar_historico.py data/historico.csv --limpiar  # carga + limpieza + percentiles

Qué hace:
  1. Comprueba que el fichero está dentro de data/ y que git lo ignora (nunca se sube).
  2. Comprueba que las columnas son las esperadas.
  3. Vacía historico_raw y la rellena con el fichero TAL CUAL (todo texto, sin limpiar),
     en una sola transacción. Con --append no la vacía.
  4. Con --limpiar, ejecuta scripts/limpiar_historico.sql (rellena evento_paso, refresca
     mv_referencia_paso y muestra el resumen de calidad).

Conexión (no hay contraseñas en el código):
  * DATABASE_URL en el entorno o en el .env de la raíz (ver .env.example), o
  * PSQL_CMD para ir por Docker, p. ej.:
        PSQL_CMD="docker compose exec -T db psql -U postgres -d profes"
Solo necesita el cliente `psql` y Python 3.9+. No instala nada.
"""
import argparse
import csv
import io
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DATA_DIR = REPO / "data"
SQL_LIMPIEZA = Path(__file__).resolve().parent / "limpiar_historico.sql"
COLUMNAS = ["profe", "programa", "paso", "fecha", "inicio", "fiabilidad", "tiempo_desde_que_empezo"]
# Mismas columnas, en el mismo orden, con el nombre que tienen en historico_raw.
# (fiabilidad y tiempo_desde_que_empezo las añade db/NNN_historico_raw_fiabilidad.sql)
COLUMNAS_RAW = ["id_profe", "programa", "paso", "fecha", "fecha_inicio", "fiabilidad", "tiempo_desde_que_empezo"]


def fallar(msg: str, codigo: int = 1):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(codigo)


def cargar_env(ruta: Path) -> None:
    """Lee KEY=valor de un .env sencillo sin pisar variables ya definidas."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        os.environ.setdefault(clave.strip(), valor.strip().strip("'\""))


def comprobar_que_no_se_sube(fichero: Path) -> None:
    if not fichero.resolve().is_relative_to(DATA_DIR.resolve()):
        fallar(f"el fichero debe estar dentro de {DATA_DIR}/ (datos reales: nunca en el repositorio).")
    if (REPO / ".git").exists() and shutil.which("git"):
        r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "-q", "--", str(fichero)])
        if r.returncode == 1:
            fallar("git NO ignora este fichero y podría subirse. Añade `data/` (y *.csv, *.xlsx) al .gitignore.")
        if r.returncode not in (0, 1):
            print("AVISO: no he podido comprobar con git si el fichero está ignorado.", file=sys.stderr)
    else:
        print("AVISO: no es un repositorio git (o no hay git); no compruebo .gitignore.", file=sys.stderr)


def leer_csv(fichero: Path, encoding: str) -> str:
    try:
        texto = fichero.read_text(encoding=encoding)
    except UnicodeDecodeError:
        fallar(f"no se puede leer como {encoding}. Guárdalo como CSV UTF-8 o usa --encoding cp1252.")
    texto = texto.lstrip("\ufeff")  # el CSV de la empresa trae BOM
    filas = list(csv.reader(io.StringIO(texto)))
    if not filas:
        fallar("el fichero está vacío.")
    cabecera = [c.strip() for c in filas[0]]
    if cabecera != COLUMNAS:
        fallar(f"columnas inesperadas.\n  esperadas: {COLUMNAS}\n  recibidas: {cabecera}")
    anchos = {len(f) for f in filas[1:] if f}
    if anchos - {len(COLUMNAS)}:
        fallar("hay filas con un número de columnas distinto a la cabecera; revisa comillas y comas.")
    return texto if texto.endswith("\n") else texto + "\n"


def comando_psql() -> list:
    if os.environ.get("PSQL_CMD"):
        base = shlex.split(os.environ["PSQL_CMD"])
    else:
        if not shutil.which("psql"):
            fallar("no encuentro `psql`. Instálalo o usa PSQL_CMD con docker compose (ver cabecera del script).")
        url = os.environ.get("DATABASE_URL")
        base = ["psql"] + ([url] if url else [])  # sin URL, psql usa las variables PG*
    return base + ["-X", "-v", "ON_ERROR_STOP=1", "-f", "-"]


def ejecutar_sql(sql: str) -> str:
    # Siempre UTF-8, también en Windows (donde Python usaría cp1252 y Postgres rechazaría la «è»):
    #  - el texto se envía como bytes UTF-8,
    #  - `\encoding UTF8` fija la codificación del cliente psql (vale también dentro de Docker),
    #  - PGCLIENTENCODING hace lo mismo para el psql local.
    entorno = {**os.environ, "PGCLIENTENCODING": "UTF8"}
    r = subprocess.run(comando_psql(), input=("\\encoding UTF8\n" + sql).encode("utf-8"),
                       capture_output=True, env=entorno)
    stderr = r.stderr.decode("utf-8", errors="replace").strip()
    if stderr:
        print(stderr, file=sys.stderr)
    if r.returncode != 0:
        fallar("psql ha fallado; no se ha cambiado nada (todo va en una transacción).", r.returncode)
    return r.stdout.decode("utf-8", errors="replace")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("fichero", type=Path, help="CSV del histórico, dentro de data/")
    ap.add_argument("--append", action="store_true", help="no vaciar historico_raw antes de cargar")
    ap.add_argument("--limpiar", action="store_true", help="después de cargar, ejecutar la limpieza")
    ap.add_argument("--encoding", default="utf-8", help="codificación del CSV (por defecto utf-8)")
    args = ap.parse_args()
    for flujo in (sys.stdout, sys.stderr):  # que la consola de Windows no falle con tildes
        try:
            flujo.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

    cargar_env(REPO / ".env")
    fichero = args.fichero if args.fichero.is_absolute() else Path.cwd() / args.fichero
    if not fichero.is_file():
        fallar(f"no existe {fichero}")
    comprobar_que_no_se_sube(fichero)

    texto = leer_csv(fichero, args.encoding)
    n_filas = sum(1 for f in csv.reader(io.StringIO(texto))) - 1

    sql = "BEGIN;\n"
    if not args.append:
        sql += "TRUNCATE historico_raw RESTART IDENTITY;\n"
    sql += (f"\\copy historico_raw ({', '.join(COLUMNAS_RAW)}) FROM STDIN WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')\n"
            f"{texto}\\.\nCOMMIT;\n")
    salida = ejecutar_sql(sql)

    cargadas = next((int(l.split()[1]) for l in salida.splitlines() if l.startswith("COPY ")), None)
    if cargadas != n_filas:
        fallar(f"el fichero tiene {n_filas} filas pero psql informa de {cargadas}.")
    print(f"OK: {cargadas} filas cargadas en historico_raw desde {fichero.name}")

    if args.limpiar:
        print(ejecutar_sql(SQL_LIMPIEZA.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()

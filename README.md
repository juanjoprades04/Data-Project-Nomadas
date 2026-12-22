# Profes Nómadas · Data Project 1 · Grupo 4

Seguimiento del proceso de cada profe "como un paquete de DHL": pantalla de la profe, panel del equipo y datos detrás.

## Arranque local
```bash
docker compose up --build
```
- Panel del equipo: http://localhost:3000
- API: http://localhost:8080/docs

Si cambias `db/schema.sql` o `db/seed.sql`, recrea la base de datos: `docker compose down -v && docker compose up --build`.

## Cómo trabajamos
1. Nadie hace push a `main`. Todo va por rama: `feat/…`, `fix/…`, `docs/…`, `infra/…`.
2. PR hacia `main` con la plantilla rellena → la CI debe estar en verde → **1 aprobación de otra persona**.
3. Merge con *squash*; la rama se borra sola.
4. Los datos de la empresa van en `data/` (ignorado por git). Nunca se suben.

GitHub hace cumplir los puntos 1 y 2 con el ruleset `proteger-main`: sin push directo, 1 aprobación posterior
al último commit, conversaciones resueltas y los checks `backend`, `database`, `frontend`, `docker` y `api` en verde.
Lo crea o actualiza un admin del repo con `./scripts/proteger-main.sh` (`--dry-run` para verlo antes).
Si se añade un job nuevo a la CI, hay que añadirlo también al script y volver a ejecutarlo.

## Estructura
```
backend/    API FastAPI (+ Dockerfile)
frontend/   panel del equipo (HTML/JS + nginx)
db/         schema.sql, seed.sql
infra/      Terraform (pendiente)
docs/       modelo de datos, arquitectura, costes
scripts/    utilidades (proteger-main.sh)
```

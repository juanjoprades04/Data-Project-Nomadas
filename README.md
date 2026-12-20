# Profes Nómadas · Data Project 1 · Grupo 4

Seguimiento del proceso de cada profe "como un paquete de DHL": pantalla de la profe, panel del equipo y datos detrás.

## Arranque local
```bash
docker compose up --build
curl localhost:8080/health
```

## Cómo trabajamos
1. Nadie hace push a `main`. Todo va por rama: `feat/…`, `fix/…`, `docs/…`, `infra/…`.
2. PR hacia `main` con la plantilla rellena → la CI debe estar en verde → **1 aprobación de otra persona**.
3. Merge con *squash*; la rama se borra sola.
4. Los datos de la empresa van en `data/` (ignorado por git). Nunca se suben.

## Estructura
```
backend/    API FastAPI (+ Dockerfile)
frontend/   (pendiente)
db/         schema.sql, seed.sql
infra/      Terraform (pendiente)
docs/       modelo de datos, arquitectura, costes
scripts/    utilidades (proteger-main.sh)
```

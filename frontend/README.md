# frontend

Panel del equipo: listado de profes con su paso actual y su ritmo, alta de profes,
cambio de estado y registro de pasos.

HTML, CSS y JavaScript sin dependencias ni build. En Docker lo sirve nginx, que
además redirige `/api/*` al backend (mismo origen, sin CORS).

```bash
docker compose up --build
# abre http://localhost:3000
```

Solo usa el código de la profe (seudónimo): los datos personales no salen en el panel.

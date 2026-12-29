# Guion de la demo — Entrega del 31 de diciembre

**Duración orientativa:** 4–5 minutos.  
**Preparación previa:** `docker compose down -v && docker compose up --build` y abrir `http://localhost:3000` y `http://localhost:8080/docs`.

1. **Introducción (30 s):** explicar las 3 capas (Front sin build → API FastAPI como única puerta → PostgreSQL + emulador de Cloud Storage) y que todo arranca con un solo comando de Docker.
2. **Configuración (1 min):** ir a *Países* / *Configuración*, enseñar los programas oficiales y cómo se añade o reordena un paso sin tocar código.
3. **Profes (1 min):** ir a *Profes*, filtrar por programa/ritmo y abrir la ficha de una profe (p. ej. `P0005`) para mostrar seguimiento, documentos y recursos.
4. **Equipo (45 s):** ir a *Equipo*, crear o editar un miembro y enseñar el botón **Invitar** y la protección para no desactivar a la última administradora.
5. **Analítica (45 s):** ir a *Analítica*, mostrar el resumen, alertas de profes lentas/paradas, cuellos de botella y pulsar **Recalcular ritmos**.
6. **Vista de profesora (45 s):** entrar como una profe para mostrar que solo ve su propio recorrido, recursos, documentos y datos.
7. **Cierre (15 s):** enseñar `/docs` con todos los endpoints documentados.
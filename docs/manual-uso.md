# Manual de uso — Profes Nómadas (Grupo 4)

## 1. Cómo arrancar el proyecto en local
1. Asegúrate de tener **Docker Desktop** abierto.
2. En la terminal, en la raíz del repositorio:
   - Arranque normal: `docker compose up --build`
   - Empezar de cero (si hubo cambios en `db/`): `docker compose down -v && docker compose up --build`
3. Abre en el navegador:
   - **Pantalla de gestión / Vista de profesora:** `http://localhost:3000` *(tras quitar nginx: `http://localhost:8080`)*
   - **Contrato de la API (Swagger):** `http://localhost:8080/docs`

## 2. Usuarios de prueba
- **Administradora:** `admin@example.com` (genera el enlace de invitación para elegir contraseña si el login está activo).
- **Profes de ejemplo:** 19 profes ficticias (`P0001` a `P0020` y `P0417`, por ejemplo `P0005` — Lucía Martín).

## 3. Cómo usar cada sección (Pantalla de gestión)
- **Inicio:** acceso rápido al panel de gestión.
- **Países y Configuración:** crear, editar, desactivar o borrar países, programas, pasos (y su orden/dependencias), tipos de documento y recursos del aula.
- **Profes:** listado con filtros y buscador, alta de nuevas profes y ficha completa (seguimiento de eventos, datos, datos personales, documentos, recursos y asignaturas).
- **Equipo:** lista del equipo, alta (nombre, email y rol), edición, desactivación (no permite desactivar a la última administradora) y botón **Invitar** para generar el enlace de activación.
- **Analítica:** tarjetas de resumen, alertas de profes lentas o paradas, cuellos de botella por paso, duraciones de referencia y botón **Recalcular ritmos**.

## 4. Vista de la profesora
Cada profesora accede solo a sus propios datos con su enlace/contraseña:
- **Mi recorrido:** estado de sus pasos tipo seguimiento de paquete.
- **Mis recursos:** vídeos y enlaces de su paso actual y asignados.
- **Mis documentos:** subida de archivos, estado de revisión y caducidad.
- **Mis datos:** consulta de nombre/email y edición de teléfono.
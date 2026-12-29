-- Se lanza al crear la BD en Docker, después de schema.sql, seed.sql y views/gestion.sql:
-- calcula los percentiles con los datos de ejemplo para que el panel tenga ritmo.
REFRESH MATERIALIZED VIEW mv_referencia_paso;

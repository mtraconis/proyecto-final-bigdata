"""Genera los CSV de la app a partir de la base DuckDB del MCP "Cobertura de servicios Yucatán".

Uso (requiere el paquete duckdb, que NO es parte de la app):
    python extraer_datos.py <ruta a cobertura_yucatan.duckdb> <carpeta de salida>

La base se abre en modo de solo lectura. Fuente: INEGI, Censo 2020 y DENUE (diciembre de 2026).
"""
import sys

import duckdb

BASE, SALIDA = sys.argv[1], sys.argv[2]
con = duckdb.connect(BASE, read_only=True)

# Registros de la tabla universidades (sostenimiento público) que no son campus o que parecen privados.
# Se conservan en el CSV con incluir = false y el motivo, para que la decisión sea visible.
NO_CAMPUS = {
    10597631: "Oficina administrativa",
    8353576: "Oficina administrativa",
    4593362: "Centro de investigación",
    4551827: "Oficina administrativa",
    11095185: "Oficina administrativa",
    4521576: "Estacionamiento",
    8353643: "Estacionamiento",
    4551826: "Instalación en desuso",
    10049187: "Oficina administrativa",
    4538574: "Oficina administrativa",
    4567380: "Centro de investigación",
    11086105: "Por verificar: el nombre sugiere universidad privada",
    10345045: "Centro de investigación",
    4593268: "Oficina administrativa",
    11435894: "Por verificar: el nombre sugiere universidad privada",
}
con.execute("CREATE TEMP TABLE no_campus (id BIGINT, nota VARCHAR)")
con.executemany("INSERT INTO no_campus VALUES (?, ?)", list(NO_CAMPUS.items()))

# 1) Localidades: las 2,434 del Censo 2020, zona metropolitana e interior.
#    Los grupos de edad que INEGI oculta en localidades muy pequeñas se guardan como 0.
#    El nombre de las localidades rurales de menos de 100 habitantes se omite: algunas llevan
#    el nombre de una persona (ranchos) y ninguna puede ser sede candidata.
con.execute(f"""
COPY (
  SELECT l.clave_localidad, l.cve_mun, l.municipio,
         CASE WHEN l.ambito = 'Rural' AND l.poblacion < 100 THEN '' ELSE l.localidad END AS localidad,
         m.zona_metropolitana, l.ambito, l.poblacion,
         coalesce(l.pob_6a11, 0) AS pob_6a11, coalesce(l.pob_12a14, 0) AS pob_12a14,
         coalesce(l.pob_15a17, 0) AS pob_15a17, coalesce(l.pob_18a24, 0) AS pob_18a24,
         coalesce(l.pob_sin_servicios_salud, 0) AS pob_sin_servicios_salud,
         round(l.lat, 5) AS lat, round(l.lon, 5) AS lon,
         c.denue_registra_localidad, coalesce(l.establecimientos_denue, 0) AS establecimientos_denue
  FROM localidades l
  JOIN municipios m USING (cve_mun)
  JOIN localidad_cobertura c USING (clave_localidad)
  ORDER BY l.clave_localidad
) TO '{SALIDA}/localidades.csv' (HEADER)
""")

# 2) Establecimientos públicos de los cinco servicios.
#    Una escuela de "Varios niveles" aparece una vez como preparatoria y otra como secundaria.
con.execute(f"""
COPY (
  WITH e AS (
    SELECT 'Universidad' AS servicio, u.id, u.nombre, u.tipo AS clase, u.cve_mun, u.municipio, u.lat, u.lon
      FROM universidades u WHERE u.sostenimiento = 'Público'
    UNION ALL
    SELECT 'Preparatoria', e.id, e.nombre, e.nivel, e.cve_mun, e.municipio, e.lat, e.lon
      FROM escuelas e WHERE e.sostenimiento = 'Público' AND e.nivel IN ('Media superior', 'Varios niveles')
    UNION ALL
    SELECT 'Secundaria', e.id, e.nombre, e.nivel, e.cve_mun, e.municipio, e.lat, e.lon
      FROM escuelas e WHERE e.sostenimiento = 'Público' AND e.nivel IN ('Secundaria', 'Varios niveles')
    UNION ALL
    SELECT 'Clínica', c.id, c.nombre, c.tipo, c.cve_mun, c.municipio, c.lat, c.lon
      FROM clinicas c WHERE c.sostenimiento = 'Público'
    UNION ALL
    SELECT 'Hospital', h.id, h.nombre, h.tipo, h.cve_mun, h.municipio, h.lat, h.lon
      FROM hospitales h WHERE h.sostenimiento = 'Público'
  )
  SELECT e.servicio, e.id, e.nombre, e.clase, e.cve_mun AS cve_mun, e.municipio AS municipio, m.zona_metropolitana,
         round(e.lat, 5) AS lat, round(e.lon, 5) AS lon,
         (e.servicio <> 'Universidad' OR n.id IS NULL) AS incluir,
         CASE WHEN e.servicio = 'Universidad' THEN coalesce(n.nota, '') ELSE '' END AS nota
  FROM e
  JOIN municipios m USING (cve_mun)
  LEFT JOIN no_campus n ON n.id = e.id
  ORDER BY e.servicio, e.municipio, e.nombre
) TO '{SALIDA}/establecimientos_publicos.csv' (HEADER)
""")

print("Listo:", SALIDA)

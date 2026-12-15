-- Consultas usadas para extraer y verificar los datos del proyecto.
--
-- DATOS DE LA APP: localidades.csv y establecimientos_publicos.csv se generan con
-- extraccion/extraer_datos.py, que abre en modo de solo lectura la misma base DuckDB que usa el MCP del curso.
-- La app calcula todo lo demás (distancias, porcentajes, ranking) en calculos.py.
-- Con demanda "Actual" y distancias Universidad 20, Preparatoria 5, Secundaria 3, Clínica 5 y Hospital 20 km,
-- la app reproduce exactamente resumen_servicios.csv (consulta 1).
--
-- Las consultas 2 y 3 generaron archivos intermedios del análisis exploratorio (no se publican).
--
-- Se ejecutan con la herramienta consultar_sql del MCP "Cobertura de servicios Yucatán" (DuckDB).
-- Fuente: INEGI, Censo de Población y Vivienda 2020 y DENUE (descarga de diciembre de 2026).
-- km(lat1, lon1, lat2, lon2) es una función de la base: distancia en línea recta, en km.
-- Zona metropolitana (ZM) = Conkal, Kanasín, Mérida, Progreso, Ucú y Umán (columna municipios.zona_metropolitana).


-- 1) resumen_servicios.csv  (Parte 1: ¿qué servicio?)
-- Para cada localidad se calcula la distancia al establecimiento PÚBLICO más cercano de cada servicio,
-- y si ese establecimiento está en la ZM. Umbrales de distancia definidos por el equipo.
-- Las universidades públicas usan la lista limpia (sin los 15 registros con incluir=false de la consulta 2).
WITH loc AS (
  SELECT l.clave_localidad, l.lat, l.lon, l.poblacion, coalesce(l.pob_12a14,0) p1214, coalesce(l.pob_15a17,0) p1517, coalesce(l.pob_18a24,0) p1824, coalesce(l.pob_sin_servicios_salud,0) pss,
         m.zona_metropolitana zm, c.denue_registra_localidad d
  FROM localidades l JOIN municipios m USING (cve_mun) JOIN localidad_cobertura c USING (clave_localidad)),
srv AS (
  SELECT 'Universidad pública' servicio, u.lat, u.lon, m.zona_metropolitana zm FROM universidades u JOIN municipios m USING (cve_mun) WHERE u.sostenimiento='Público'
    AND u.id NOT IN (10597631,8353576,4593362,4551827,11095185,4521576,8353643,4551826,10049187,4538574,4567380,11086105,10345045,4593268,11435894)
  UNION ALL SELECT 'Preparatoria pública', e.lat, e.lon, m.zona_metropolitana FROM escuelas e JOIN municipios m USING (cve_mun) WHERE e.sostenimiento='Público' AND e.nivel IN ('Media superior','Varios niveles')
  UNION ALL SELECT 'Secundaria pública', e.lat, e.lon, m.zona_metropolitana FROM escuelas e JOIN municipios m USING (cve_mun) WHERE e.sostenimiento='Público' AND e.nivel IN ('Secundaria','Varios niveles')
  UNION ALL SELECT 'Clínica pública', c.lat, c.lon, m.zona_metropolitana FROM clinicas c JOIN municipios m USING (cve_mun) WHERE c.sostenimiento='Público'
  UNION ALL SELECT 'Hospital público', h.lat, h.lon, m.zona_metropolitana FROM hospitales h JOIN municipios m USING (cve_mun) WHERE h.sostenimiento='Público'),
par AS (SELECT * FROM (VALUES ('Universidad pública',20,'18 a 24 años'),('Preparatoria pública',5,'15 a 17 años'),('Secundaria pública',3,'12 a 14 años'),('Clínica pública',5,'Sin servicios de salud'),('Hospital público',20,'Población total')) t(servicio,umbral_km,poblacion_relevante)),
near AS (
  SELECT loc.*, srv.servicio, min(km(loc.lat,loc.lon,srv.lat,srv.lon)) km_min, arg_min(srv.zm, km(loc.lat,loc.lon,srv.lat,srv.lon)) mas_cercano_en_zm
  FROM loc, srv GROUP BY ALL),
x AS (
  SELECT n.*, p.umbral_km, p.poblacion_relevante,
    CASE n.servicio WHEN 'Universidad pública' THEN p1824 WHEN 'Preparatoria pública' THEN p1517 WHEN 'Secundaria pública' THEN p1214 WHEN 'Clínica pública' THEN pss ELSE poblacion END pr
  FROM near n JOIN par p USING (servicio)),
oferta AS (SELECT servicio, count(*) FILTER (WHERE zm) est_zm, count(*) FILTER (WHERE NOT zm) est_interior FROM srv GROUP BY 1)
SELECT x.servicio, x.poblacion_relevante, x.umbral_km,
  sum(pr) FILTER (WHERE zm) pob_relevante_zm,
  sum(pr) FILTER (WHERE NOT zm) pob_relevante_interior,
  round(100.0*sum(pr) FILTER (WHERE zm AND km_min>umbral_km)/sum(pr) FILTER (WHERE zm),1) pct_lejos_zm,
  round(100.0*sum(pr) FILTER (WHERE NOT zm AND km_min>umbral_km)/sum(pr) FILTER (WHERE NOT zm),1) pct_lejos_interior,
  sum(pr) FILTER (WHERE NOT zm AND km_min>umbral_km) pob_lejos_interior,
  round(100.0*sum(pr) FILTER (WHERE NOT zm AND d AND km_min>umbral_km)/sum(pr) FILTER (WHERE NOT zm AND d),1) pct_lejos_interior_solo_con_denue,
  round(100.0*sum(pr) FILTER (WHERE NOT zm AND mas_cercano_en_zm)/sum(pr) FILTER (WHERE NOT zm),1) pct_interior_mas_cercano_en_zm,
  o.est_zm establecimientos_zm, o.est_interior establecimientos_interior,
  round(10000.0*o.est_zm/sum(pr) FILTER (WHERE zm),2) est_por_10mil_zm,
  round(10000.0*o.est_interior/sum(pr) FILTER (WHERE NOT zm),2) est_por_10mil_interior
FROM x JOIN oferta o USING (servicio)
GROUP BY x.servicio, x.poblacion_relevante, x.umbral_km, o.est_zm, o.est_interior
ORDER BY pct_lejos_interior DESC;
-- (pct_lejos_zm de Hospital público sale NULL porque nadie en la ZM está a más de 20 km; en el CSV se puso 0.)


-- 2) universidades_publicas.csv  (puntos para el mapa y el cálculo de distancias)
-- Las columnas "incluir" y "nota" se agregaron a mano después de revisar los nombres:
-- 15 registros del DENUE no son campus (oficinas, estacionamientos, centros de investigación,
-- una instalación en desuso) o parecen universidades privadas mal clasificadas (marcadas "Por verificar").
-- El equipo decidió excluir los 15 (2026-12-14). Quedan 40 campus: 26 en la ZM y 14 en el interior.
SELECT u.id, u.nombre, u.tipo, u.municipio, m.zona_metropolitana, round(u.lat,5) lat, round(u.lon,5) lon
FROM universidades u JOIN municipios m USING (cve_mun)
WHERE u.sostenimiento='Público'
ORDER BY u.municipio, u.nombre;


-- 3) localidades_interior.csv  (Parte 2: ¿dónde?)
-- Localidades fuera de la ZM con al menos un niño de 6 a 14 o un joven de 18 a 24 años registrado.
-- Dos demandas:
--   * Demanda actual  = pob_18a24 (jóvenes en edad universitaria según el Censo 2020).
--   * Demanda 2031    = pob_6a11 + pob_12a14 (niños de 6 a 14 en 2020, que tendrán 17 a 25 años en 2031).
-- Se excluyen las localidades sin ninguno de esos grupos (INEGI oculta el dato en localidades muy pequeñas).
-- Quedan 696 localidades con los 126,068 jóvenes y los 166,102 niños del interior; se excluyen 4,331
-- habitantes y ninguna localidad urbana. Los valores ocultos por INEGI se guardan como 0.
SELECT l.clave_localidad, l.localidad, l.municipio, l.ambito, l.poblacion,
       coalesce(l.pob_6a11,0) pob_6a11, coalesce(l.pob_12a14,0) pob_12a14, coalesce(l.pob_18a24,0) pob_18a24,
       round(l.lat,5) lat, round(l.lon,5) lon, c.denue_registra_localidad, coalesce(l.establecimientos_denue,0) establecimientos_denue
FROM localidades l JOIN municipios m USING (cve_mun) JOIN localidad_cobertura c USING (clave_localidad)
WHERE NOT m.zona_metropolitana AND coalesce(l.pob_18a24,0)+coalesce(l.pob_6a11,0)+coalesce(l.pob_12a14,0)>0
ORDER BY l.clave_localidad;
-- Verificación (coincide con el CSV): 696 filas, poblacion 1,023,624, pob_6a11 110,364, pob_12a14 55,738,
-- pob_18a24 126,068, establecimientos 75,300, 191 localidades registradas en el DENUE, 97 urbanas.


-- 4) Ranking de sedes candidatas para un campus universitario público (con la lista limpia de universidades)
-- Desatendido = joven de 18 a 24 que vive a más de 20 km de una universidad pública.
-- Para cada localidad urbana del interior se cuentan los jóvenes desatendidos a 20 km o menos.
WITH up AS (SELECT u.lat, u.lon, m.zona_metropolitana zm FROM universidades u JOIN municipios m USING (cve_mun)
            WHERE u.sostenimiento='Público' AND u.id NOT IN (10597631,8353576,4593362,4551827,11095185,4521576,8353643,4551826,10049187,4538574,4567380,11086105,10345045,4593268,11435894)),
loc AS (SELECT l.clave_localidad, l.localidad, l.municipio, l.ambito, l.poblacion, coalesce(l.pob_18a24,0) p, l.lat, l.lon, c.denue_registra_localidad d, l.establecimientos_denue est
        FROM localidades l JOIN municipios m USING (cve_mun) JOIN localidad_cobertura c USING (clave_localidad) WHERE NOT m.zona_metropolitana),
dist AS (SELECT loc.*, min(km(loc.lat,loc.lon,up.lat,up.lon)) km_up FROM loc, up GROUP BY ALL),
desat AS (SELECT * FROM dist WHERE km_up>20),
cand AS (SELECT * FROM dist WHERE ambito='Urbana')
SELECT c.localidad, c.municipio, c.poblacion, c.est, round(c.km_up,1) km_univ_pub_actual,
       sum(d.p) jovenes_desatendidos_a_20km, count(d.clave_localidad) localidades_beneficiadas,
       sum(d.p) FILTER (WHERE d.d) jovenes_en_localidades_con_denue
FROM cand c JOIN desat d ON km(c.lat,c.lon,d.lat,d.lon)<=20
GROUP BY ALL ORDER BY jovenes_desatendidos_a_20km DESC LIMIT 10;
-- Resultado: Cuzamá 8,046; Homún 7,682; Tecoh 6,855; Seyé 6,743; Acanceh 6,436.
-- Con la demanda 2031 (cambiar p por coalesce(l.pob_6a11,0)+coalesce(l.pob_12a14,0)):
-- Cuzamá 9,992; Homún 9,495; Tecoh 8,401; Seyé 8,296; Samahil 8,252; Acanceh 7,863.
-- En el interior hay 166,102 niños de 6 a 14 (2020); 38.0% vive a más de 20 km de una universidad
-- pública y 11.5% tiene la más cercana en la ZM.
-- Con la lista limpia: 37.6% de los jóvenes del interior a más de 20 km (33.2% solo en localidades
-- registradas en el DENUE) y 12.2% con su universidad pública más cercana en la ZM.

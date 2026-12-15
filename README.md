# ¿Qué servicio público debería llevar el Gobierno de Yucatán al interior del estado, y dónde?

Proyecto final de Big Data. Autor: Mauricio Traconis.

App de Streamlit que compara cinco servicios públicos (universidad, preparatoria, secundaria, clínica y hospital) entre la zona metropolitana de Mérida y el interior de Yucatán, y estima dónde un establecimiento nuevo beneficiaría a más personas desatendidas.

## Archivos

- `app.py`: la app. `calculos.py`: distancias (haversine), cobertura por servicio y ranking de sedes.
- `localidades.csv`: 2,434 localidades del Censo 2020 con población por edad, coordenadas y establecimientos en el DENUE.
- `establecimientos_publicos.csv`: universidades, preparatorias, secundarias, clínicas y hospitales públicos del DENUE (diciembre de 2026).
- `resumen_servicios.csv`: resultados calculados con el MCP del curso, para comprobar que la app da los mismos números (con demanda "Actual" y distancias de 20, 5, 3, 5 y 20 km).
- `consultas.sql` y `extraccion/extraer_datos.py`: cómo se obtuvieron los datos.

## Correr en local

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run app.py
```

Fuente: INEGI, Censo de Población y Vivienda 2020 y DENUE, vía la base del curso "Cobertura de servicios Yucatán".

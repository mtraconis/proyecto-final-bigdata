from pathlib import Path

import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from calculos import SERVICIOS, candidatas, cargar_datos, con_sede_nueva, distancias, resumen

# Cambia este texto cuando tengas tu conclusión.
RECOMENDACION = ("Abrir una universidad pública en Seyé: es el servicio con la mayor brecha entre el interior y Mérida, "
                 "y esta sede acerca a 9,271 jóvenes de 26 localidades a menos de 15 km de un campus.")
AUTOR = "Mauricio Traconis"

st.set_page_config(page_title="Servicios públicos al interior de Yucatán", layout="wide")


@st.cache_data
def datos():
    loc, est = cargar_datos()
    return loc, est, distancias(loc, est)


loc, est, dist = datos()

# ---------------- Encabezado ----------------
st.title("¿Qué servicio público debería llevar el Gobierno de Yucatán al interior del estado, y dónde?")
st.markdown(
    "*¿Qué servicio público debería reforzar primero el Gobierno de Yucatán fuera de la zona metropolitana "
    "de Mérida entre 2027 y 2031, y en qué municipio debería ubicarlo para beneficiar al mayor número de "
    "personas desatendidas?*"
)
st.markdown(
    "**Pregunta 1 · ¿Qué servicio?**\n"
    "- **Criterio principal, equidad de acceso:** brecha entre el interior y la zona metropolitana: cuántos puntos "
    "porcentuales más de la población relevante vive lejos del servicio en el interior que en la ZM.\n"
    "- **Criterio secundario, descentralización:** % de la población del interior cuyo establecimiento público más "
    "cercano está en la ZM, y establecimientos por cada 10 mil habitantes en cada zona.\n\n"
    "**Pregunta 2 · ¿Dónde?**\n"
    "- **Criterio principal:** número de personas desatendidas que quedarían dentro del radio de la sede nueva.\n"
    "- **Criterio secundario:** actividad económica registrada en el DENUE dentro del radio de la sede (sin contar la ZM), "
    "como indicio de que el área puede sostener el servicio."
)
st.info(f"**Recomendación:** {RECOMENDACION}")
st.caption(f"Autor: {AUTOR} · Datos: INEGI, Censo 2020 y DENUE (diciembre de 2026). "
           "Zona metropolitana (ZM): Mérida, Kanasín, Umán, Progreso, Conkal y Ucú.")

# ---------------- Demanda (aplica a las dos secciones) ----------------
st.subheader("Demanda")
tipo_txt = st.radio("¿Qué población usar?", ["Actual (Censo 2020)", "Proyectada 2027–2031"], horizontal=True, index=1)
tipo = "actual" if tipo_txt.startswith("Actual") else "proyectada"
st.dataframe(
    pd.DataFrame([
        {"Servicio": s, "Grupo usado": c[f"{tipo}_txt"], "Nota": c["nota"] if tipo == "proyectada" else "Población actual"}
        for s, c in SERVICIOS.items()
    ]),
    hide_index=True, width="stretch",
)
solo_denue = st.checkbox(
    "Contar solo localidades que el DENUE registra",
    help="El DENUE casi no registra localidades rurales: ahí una distancia grande puede ser falta de datos y no falta de servicio.",
)

# ---------------- Sección 1 ----------------
st.header("1 · ¿Qué servicio?")
st.write("Porcentaje de la población relevante que vive más lejos que la distancia máxima, "
         "en la zona metropolitana contra el interior. Ajusta la distancia máxima de cada servicio.")
cols = st.columns(len(SERVICIOS))
umbrales = {
    s: col.slider(f"{s} (km)", 1, 50, c["umbral"], key=f"umbral_{s}")
    for col, (s, c) in zip(cols, SERVICIOS.items())
}
tabla = resumen(loc, dist, est, umbrales, tipo, solo_denue)

mayor = tabla.loc[tabla["Brecha (pp)"].idxmax()]
k1, k2, k3 = st.columns(3)
k1.metric("Servicio con la brecha más grande", mayor["Servicio"])
k2.metric("Brecha interior − ZM", f"{mayor['Brecha (pp)']:.1f} pp")
k3.metric("Personas desatendidas en el interior", f"{mayor['Desatendidos interior']:,}")

st.bar_chart(
    tabla.set_index("Servicio")[["% lejos ZM", "% lejos interior"]],
    stack=False, y_label="% de la población relevante lejos", color=["#9aa5b1", "#d1495b"],
)
st.dataframe(
    tabla, hide_index=True, width="stretch",
    column_config={
        "% lejos ZM": st.column_config.NumberColumn(format="%.1f%%"),
        "% lejos interior": st.column_config.NumberColumn(format="%.1f%%"),
        "% interior con el más cercano en la ZM": st.column_config.NumberColumn(
            "Dependencia de Mérida", format="%.1f%%",
            help="% de la población relevante del interior cuyo establecimiento público más cercano está en la ZM"),
        "Desatendidos interior": st.column_config.NumberColumn(format="localized"),
    },
)
st.caption("Brecha = % lejos en el interior − % lejos en la ZM, en puntos porcentuales. "
           "Por 10 mil = establecimientos públicos por cada 10 mil habitantes de la población relevante.")

# ---------------- Sección 2 ----------------
st.header("2 · ¿Dónde?")
st.write("Para el servicio elegido, ¿en qué localidad urbana del interior un establecimiento nuevo "
         "dejaría dentro de su radio a más personas desatendidas?")
c1, c2 = st.columns(2)
servicio = c1.selectbox("Servicio", list(SERVICIOS), index=0)
radio = c2.slider("Radio de atención del establecimiento nuevo (km)", 1, 50, umbrales[servicio], key=f"radio_{servicio}")
st.caption(f"Desatendido = persona de la población relevante ({SERVICIOS[servicio][f'{tipo}_txt']}) que vive en el "
           f"interior a más de {umbrales[servicio]} km de un(a) {servicio.lower()} pública (distancia de la Sección 1).")

cand, desat = candidatas(loc, dist, servicio, umbrales[servicio], radio, tipo, solo_denue)
top = cand.head(10)

st.subheader("Las 10 mejores sedes candidatas")
st.dataframe(
    top[["localidad", "municipio", "poblacion", "beneficiados", "localidades_beneficiadas",
         "km_actual", "establecimientos_denue", "denue_radio", "est_por_mil_hab"]],
    hide_index=True, width="stretch",
    column_config={
        "localidad": "Sede candidata", "municipio": "Municipio",
        "poblacion": st.column_config.NumberColumn("Población", format="localized"),
        "beneficiados": st.column_config.NumberColumn("Personas beneficiadas", format="localized"),
        "localidades_beneficiadas": "Localidades beneficiadas",
        "km_actual": st.column_config.NumberColumn(f"km a la {servicio.lower()} más cercana hoy", format="%.1f"),
        "establecimientos_denue": st.column_config.NumberColumn("Actividad DENUE en la sede", format="localized"),
        "denue_radio": st.column_config.NumberColumn(
            "Actividad DENUE en el radio", format="localized",
            help="Establecimientos DENUE de todas las localidades del interior dentro del radio. No cuenta la ZM."),
        "est_por_mil_hab": st.column_config.NumberColumn("Establecimientos DENUE por mil hab.", format="%.1f"),
    },
)

st.subheader("Por municipio")
por_mun = (
    desat.groupby("municipio")["demanda"].sum().rename("desatendidos").to_frame()
    .join(cand.groupby("municipio").first()[["localidad", "beneficiados"]], how="left")
    .sort_values("desatendidos", ascending=False).reset_index()
)
st.dataframe(
    por_mun.head(15), hide_index=True, width="stretch",
    column_config={
        "municipio": "Municipio",
        "desatendidos": st.column_config.NumberColumn("Personas desatendidas en el municipio", format="localized"),
        "localidad": "Mejor sede del municipio",
        "beneficiados": st.column_config.NumberColumn("Personas beneficiadas por esa sede", format="localized"),
    },
)
st.caption("Las personas beneficiadas por una sede pueden vivir en municipios vecinos; por eso no se suman entre sedes.")

st.subheader("Sede elegida")
if top.empty or top["beneficiados"].iloc[0] == 0:
    st.warning("Con estos controles no hay personas desatendidas que una sede nueva pueda atender. "
               "Prueba con una distancia máxima menor en la Sección 1 o un radio mayor.")
else:
    opciones = [f"{r.localidad} ({r.municipio})" for r in top.itertuples()]
    eleccion = st.selectbox("Elige una sede del ranking", opciones)
    sede = top.iloc[opciones.index(eleccion)]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Personas beneficiadas", f"{sede['beneficiados']:,}")
    m2.metric("Localidades beneficiadas", f"{sede['localidades_beneficiadas']:,}")
    m3.metric("Actividad DENUE en la sede", f"{sede['establecimientos_denue']:,}")
    m4.metric("Actividad DENUE en el radio (sin ZM)", f"{sede['denue_radio']:,}")

    # Antes y después: la Sección 1 recalculada como si la sede ya existiera.
    dist2, est2 = con_sede_nueva(loc, dist, est, servicio, float(sede["lat"]), float(sede["lon"]))
    antes = tabla.set_index("Servicio").loc[servicio]
    despues = resumen(loc, dist2, est2, umbrales, tipo, solo_denue).set_index("Servicio").loc[servicio]
    st.markdown(f"**Efecto en la Sección 1 si se abre una {servicio.lower()} pública en {sede['localidad']}**")
    a1, a2, a3 = st.columns(3)
    a1.metric("Brecha interior − ZM", f"{despues['Brecha (pp)']:.1f} pp",
              delta=f"{despues['Brecha (pp)'] - antes['Brecha (pp)']:.1f} pp (antes {antes['Brecha (pp)']:.1f})",
              delta_color="inverse")
    a2.metric("Desatendidos en el interior", f"{despues['Desatendidos interior']:,}",
              delta=f"{despues['Desatendidos interior'] - antes['Desatendidos interior']:,} (antes {antes['Desatendidos interior']:,})",
              delta_color="inverse")
    dep = "% interior con el más cercano en la ZM"
    a3.metric("Dependencia de Mérida", f"{despues[dep]:.1f}%",
              delta=f"{despues[dep] - antes[dep]:.1f} pp (antes {antes[dep]:.1f}%)", delta_color="inverse")
    st.caption(f"Se recalcula con la distancia máxima de la Sección 1 ({umbrales[servicio]} km), no con el radio. "
               "Si el radio es mayor que esa distancia, parte de las personas beneficiadas sigue contando como desatendida.")

    existentes = est[est["servicio"] == servicio]
    desat_map = desat.assign(radio_m=np.sqrt(desat["demanda"]) * 60,
                             nombre=desat["localidad"].fillna("").replace("", "Localidad rural pequeña"))
    capas = [
        pdk.Layer("ScatterplotLayer", data=pd.DataFrame([sede]), get_position="[lon, lat]", get_radius=radio * 1000,
                  get_fill_color=[46, 139, 87, 40], get_line_color=[46, 139, 87, 200], stroked=True, line_width_min_pixels=2),
        pdk.Layer("ScatterplotLayer", data=desat_map, get_position="[lon, lat]", get_radius="radio_m",
                  get_fill_color=[209, 73, 91, 170], pickable=True),
        pdk.Layer("ScatterplotLayer", data=existentes, get_position="[lon, lat]", get_radius=1200,
                  radius_min_pixels=4, get_fill_color=[80, 140, 255, 240], pickable=True),
        pdk.Layer("ScatterplotLayer", data=pd.DataFrame([sede]), get_position="[lon, lat]", get_radius=1500,
                  get_fill_color=[46, 139, 87, 255]),
    ]
    st.pydeck_chart(pdk.Deck(
        layers=capas,
        initial_view_state=pdk.ViewState(latitude=float(sede["lat"]), longitude=float(sede["lon"]), zoom=8),
        tooltip={"text": "{nombre} ({municipio})"},
    ))
    st.caption(f"🔵 {servicio} pública existente · 🔴 localidad desatendida (tamaño según personas) · "
               f"🟢 sede elegida y su radio de {radio} km.")

# ---------------- Sección 3 ----------------
st.header("3 · Datos y limitaciones")
st.markdown(
    "**Fuentes:** INEGI, Censo de Población y Vivienda 2020 (población por localidad) y DENUE, descarga de "
    "diciembre de 2026 (establecimientos públicos), obtenidos de la base del curso (MCP \"Cobertura de servicios Yucatán\").\n\n"
    "**Limitaciones:**\n"
    "- Las distancias son en línea recta, no por carretera ni en transporte.\n"
    "- El DENUE casi no registra localidades rurales: una distancia grande puede ser falta de datos.\n"
    "- El DENUE cuenta establecimientos, no capacidad: un hospital de 10 camas cuenta igual que uno de 500.\n"
    "- Se excluyeron 15 registros de \"universidades públicas\" que no son campus (oficinas, estacionamientos, "
    "centros de investigación) o que parecen privados.\n"
    "- La demanda proyectada 2027–2031 es una aproximación por edad del Censo 2020, sin migración ni mortalidad. "
    "Para preparatoria el grupo de edad es aproximado y para secundaria, clínica y hospital no hay proyección.\n"
    "- Los umbrales de distancia y el radio son supuestos del autor.\n\n"
    "**Qué dato pediríamos para decidir mejor:** proyecciones de población de CONAPO por localidad y edad, "
    "tiempos de traslado reales y matrícula por municipio de origen."
)
with st.expander("Consultas y extracción de los datos"):
    st.code((Path(__file__).parent / "consultas.sql").read_text(encoding="utf-8"), language="sql")

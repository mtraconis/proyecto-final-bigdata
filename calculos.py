"""Cálculos de la app: distancias, cobertura por servicio y ranking de sedes candidatas.

Todo se calcula a partir de localidades.csv y establecimientos_publicos.csv.
Las distancias son en línea recta (haversine, radio terrestre de 6,371 km), igual que la función km() de la base del curso.
"""
from pathlib import Path

import numpy as np
import pandas as pd

CARPETA = Path(__file__).parent
RADIO_TIERRA_KM = 6371

# Población relevante de cada servicio: actual (Censo 2020) y proyectada al horizonte 2027–2031.
SERVICIOS = {
    "Universidad": {
        "umbral": 15,
        "actual": ["pob_18a24"], "actual_txt": "18–24 años",
        "proyectada": ["pob_6a11", "pob_12a14"], "proyectada_txt": "6–14 años en 2020 (13–25 en 2027–2031)",
        "nota": "Aproximación buena",
    },
    "Preparatoria": {
        "umbral": 5,
        "actual": ["pob_15a17"], "actual_txt": "15–17 años",
        "proyectada": ["pob_6a11"], "proyectada_txt": "6–11 años en 2020 (13–22 en 2027–2031)",
        "nota": "Aproximación: el grupo exacto (4–10 años) no existe en la base",
    },
    "Secundaria": {
        "umbral": 3,
        "actual": ["pob_12a14"], "actual_txt": "12–14 años",
        "proyectada": ["pob_12a14"], "proyectada_txt": "12–14 años (sin proyección)",
        "nota": "Sin proyección: no hay dato por localidad de los niños de 1–7 años en 2020",
    },
    "Clínica": {
        "umbral": 7,
        "actual": ["pob_sin_servicios_salud"], "actual_txt": "Sin servicios de salud",
        "proyectada": ["pob_sin_servicios_salud"], "proyectada_txt": "Sin servicios de salud (sin proyección)",
        "nota": "Sin proyección: población actual",
    },
    "Hospital": {
        "umbral": 15,
        "actual": ["poblacion"], "actual_txt": "Población total",
        "proyectada": ["poblacion"], "proyectada_txt": "Población total (sin proyección)",
        "nota": "Sin proyección: población actual",
    },
}


def cargar_datos():
    loc = pd.read_csv(CARPETA / "localidades.csv", dtype={"clave_localidad": str, "cve_mun": str})
    est = pd.read_csv(CARPETA / "establecimientos_publicos.csv", dtype={"cve_mun": str})
    est = est[est["incluir"]].reset_index(drop=True)
    return loc, est


def km(lat1, lon1, lat2, lon2):
    """Distancia haversine en km. Acepta arreglos (se usa con broadcasting)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 2 * RADIO_TIERRA_KM * np.arcsin(np.sqrt(a))


def distancias(loc, est):
    """Para cada localidad y servicio: km al establecimiento público más cercano y si ese está en la ZM."""
    out = pd.DataFrame(index=loc.index)
    for servicio in SERVICIOS:
        e = est[est["servicio"] == servicio]
        d = km(loc["lat"].to_numpy()[:, None], loc["lon"].to_numpy()[:, None],
               e["lat"].to_numpy()[None, :], e["lon"].to_numpy()[None, :])
        cercano = d.argmin(axis=1)
        out[f"km_{servicio}"] = d.min(axis=1)
        out[f"zm_{servicio}"] = e["zona_metropolitana"].to_numpy()[cercano]
    return out


def demanda(loc, servicio, tipo):
    """Población relevante de cada localidad. tipo = 'actual' o 'proyectada'."""
    return loc[SERVICIOS[servicio][tipo]].sum(axis=1)


def _pct(parte, total):
    return round(100 * parte / total, 1) if total else 0.0


def resumen(loc, dist, est, umbrales, tipo, solo_denue):
    """Tabla de la Sección 1: un renglón por servicio, zona metropolitana contra interior."""
    filtro = loc["denue_registra_localidad"] if solo_denue else pd.Series(True, index=loc.index)
    zm = loc["zona_metropolitana"]
    filas = []
    for servicio, cfg in SERVICIOS.items():
        pr = demanda(loc, servicio, tipo).where(filtro, 0)
        lejos = dist[f"km_{servicio}"] > umbrales[servicio]
        pob_zm, pob_int = pr[zm].sum(), pr[~zm].sum()
        lejos_zm, lejos_int = pr[zm & lejos].sum(), pr[~zm & lejos].sum()
        dep = pr[~zm & dist[f"zm_{servicio}"]].sum()
        e = est[est["servicio"] == servicio]
        n_zm, n_int = int(e["zona_metropolitana"].sum()), int((~e["zona_metropolitana"]).sum())
        filas.append({
            "Servicio": servicio,
            "Población relevante": cfg[f"{tipo}_txt"],
            "Umbral (km)": umbrales[servicio],
            "% lejos ZM": _pct(lejos_zm, pob_zm),
            "% lejos interior": _pct(lejos_int, pob_int),
            "Brecha (pp)": round(_pct(lejos_int, pob_int) - _pct(lejos_zm, pob_zm), 1),
            "Desatendidos interior": int(lejos_int),
            "% interior con el más cercano en la ZM": _pct(dep, pob_int),
            "Establecimientos ZM": n_zm,
            "Establecimientos interior": n_int,
            "Por 10 mil ZM": round(10000 * n_zm / pob_zm, 2) if pob_zm else 0.0,
            "Por 10 mil interior": round(10000 * n_int / pob_int, 2) if pob_int else 0.0,
        })
    return pd.DataFrame(filas)


def candidatas(loc, dist, servicio, umbral, radio, tipo, solo_denue):
    """Sección 2: para cada localidad urbana del interior, cuántas personas desatendidas quedan dentro del radio."""
    zm = loc["zona_metropolitana"]
    pr = demanda(loc, servicio, tipo)
    desat_mask = ~zm & (dist[f"km_{servicio}"] > umbral) & (pr > 0)
    if solo_denue:
        desat_mask &= loc["denue_registra_localidad"]
    desat = loc[desat_mask].assign(demanda=pr[desat_mask], km_actual=dist.loc[desat_mask, f"km_{servicio}"])
    cand = loc[~zm & (loc["ambito"] == "Urbana")].copy()
    cand["km_actual"] = dist.loc[cand.index, f"km_{servicio}"]
    d = km(cand["lat"].to_numpy()[:, None], cand["lon"].to_numpy()[:, None],
           desat["lat"].to_numpy()[None, :], desat["lon"].to_numpy()[None, :])
    dentro = d <= radio
    cand["beneficiados"] = (dentro * desat["demanda"].to_numpy()[None, :]).sum(axis=1).astype(int)
    cand["localidades_beneficiadas"] = dentro.sum(axis=1)
    cand["est_por_mil_hab"] = (1000 * cand["establecimientos_denue"] / cand["poblacion"]).round(1)
    # Actividad económica del área que atendería la sede: establecimientos DENUE de todas las localidades
    # del interior dentro del radio (no solo las desatendidas). La ZM se excluye para no contar la economía de Mérida.
    interior = loc[~zm]
    d_int = km(cand["lat"].to_numpy()[:, None], cand["lon"].to_numpy()[:, None],
               interior["lat"].to_numpy()[None, :], interior["lon"].to_numpy()[None, :])
    cand["denue_radio"] = ((d_int <= radio) * interior["establecimientos_denue"].to_numpy()[None, :]).sum(axis=1).astype(int)
    cand = cand.sort_values(["beneficiados", "denue_radio"], ascending=False)
    return cand, desat


def con_sede_nueva(loc, dist, est, servicio, lat, lon):
    """Distancias y establecimientos como si ya existiera una sede pública nueva del servicio en (lat, lon), en el interior."""
    d_nueva = km(loc["lat"].to_numpy(), loc["lon"].to_numpy(), lat, lon)
    dist2 = dist.copy()
    mas_cerca = d_nueva < dist2[f"km_{servicio}"].to_numpy()
    dist2.loc[mas_cerca, f"km_{servicio}"] = d_nueva[mas_cerca]
    dist2.loc[mas_cerca, f"zm_{servicio}"] = False
    nueva = pd.DataFrame([{"servicio": servicio, "lat": lat, "lon": lon, "zona_metropolitana": False, "incluir": True}])
    return dist2, pd.concat([est, nueva], ignore_index=True)

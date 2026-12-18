"""
procesamiento.py
================
Limpieza y análisis del Registro de Museos de Chile con pandas.

Problemas de los datos crudos que se resuelven aquí:

1. Las respuestas Sí/No llegan como texto, junto con "Sin datos". Se pasan a
   booleanos y "Sin datos" queda como valor faltante (no como "No").
2. Las coordenadas llegan como texto ("-32.83"). Se pasan a número y se
   descartan las que caen fuera de Chile.
3. Los nombres de región son largos ("Libertador General Bernardo
   O'Higgins"). Se acortan y se ordenan de norte a sur.
4. La columna "no_serv_acce" está en negativo ("no tiene servicios de
   accesibilidad"). Se invierte a "tiene_accesibilidad", que se lee mejor.
"""

from __future__ import annotations

import pandas as pd

# Nombre largo (como viene en la API) -> nombre corto, de norte a sur
REGIONES = {
    "Arica y Parinacota": "Arica y Parinacota",
    "Tarapacá": "Tarapacá",
    "Antofagasta": "Antofagasta",
    "Atacama": "Atacama",
    "Coquimbo": "Coquimbo",
    "Valparaíso": "Valparaíso",
    "Metropolitana de Santiago": "Metropolitana",
    "Libertador General Bernardo O'Higgins": "O'Higgins",
    "Maule": "Maule",
    "Ñuble": "Ñuble",
    "Biobío": "Biobío",
    "La Araucanía": "La Araucanía",
    "Los Ríos": "Los Ríos",
    "Los Lagos": "Los Lagos",
    "Aysén del General Carlos Ibáñez del Campo": "Aysén",
    "Magallanes y la Antártica Chilena": "Magallanes",
}
ORDEN_NORTE_SUR = list(REGIONES.values())

# Columnas Sí/No de colecciones (código -> etiqueta)
COLECCIONES = {
    "col_hist": "Historia", "col_art": "Arte", "col_arq": "Arqueología",
    "col_hnat": "Historia natural", "col_etno": "Etnografía",
    "col_ciencia": "Ciencia", "col_paleo": "Paleontología", "col_otra": "Otra",
}

# Servicios de accesibilidad (código -> etiqueta). Las etiquetas interpretan
# los códigos del RMC según la descripción del conjunto en datos.gob.cl.
ACCESIBILIDAD = {
    "serv_acce_banos": "Baños adaptados",
    "serv_acce_rutas": "Rutas accesibles",
    "serv_acce_est": "Estacionamiento accesible",
    "serv_acce_podo": "Guía podotáctil",
    "serv_acce_planos": "Planos accesibles",
    "ser_acce_tactil": "Material táctil",
    "serv_acce_braille": "Braille",
    "ser_acce_lectura": "Lectura fácil",
    "serv_acce_visual": "Apoyo visual",
    "serv_acce_audio": "Audiodescripción",
    "serv_acce_videos": "Videos accesibles",
    "serv_acce_bucle": "Bucle magnético",
}

# Límites aproximados de Chile continental e insular
LAT_MIN, LAT_MAX = -56.0, -17.0
LON_MIN, LON_MAX = -110.0, -66.0


def si_no(valor) -> bool | None:
    """'Sí' -> True, 'No' -> False, 'Sin datos'/None -> None."""
    if valor is None:
        return None
    texto = str(valor).strip().lower()
    if texto in {"sí", "si"}:
        return True
    if texto == "no":
        return False
    return None


def a_coordenada(valor) -> float | None:
    """'-32.83' -> -32.83 ; texto inválido -> None."""
    try:
        return float(str(valor).replace(",", "."))
    except (TypeError, ValueError):
        return None


def limpiar(registros: list[dict]) -> pd.DataFrame:
    """Convierte los registros JSON de la API en un DataFrame limpio.

    Funciona tanto con la respuesta completa de la API (82 columnas) como con
    el respaldo parcial (7 columnas): las columnas ausentes no se crean.
    """
    df = pd.DataFrame(registros).copy()

    df["region"] = df["region"].map(REGIONES).fillna(df["region"])
    df["region"] = pd.Categorical(df["region"], categories=ORDEN_NORTE_SUR, ordered=True)
    df["comuna"] = df["comuna"].astype(str).str.strip()
    df["publico"] = df["dep_adm"].eq("Pública")
    df["gratuito"] = df["tipo_entrada"].eq("Ingreso gratuito")
    df["col_principal"] = df["col_principal"].replace("Sin datos", "Sin información")

    # 4) invertir la columna negativa; "Sin datos" queda como faltante
    sin_servicios = df["no_serv_acce"].map(si_no)
    df["tiene_accesibilidad"] = sin_servicios.map(
        lambda v: None if v is None else not v).astype("boolean")

    # 1) columnas Sí/No opcionales
    for columna in list(COLECCIONES) + list(ACCESIBILIDAD):
        if columna in df:
            df[columna] = df[columna].map(si_no).astype("boolean")

    # 2) coordenadas
    if {"lat", "long"} <= set(df.columns):
        df["lat"] = df["lat"].map(a_coordenada)
        df["lon"] = df["long"].map(a_coordenada)
        fuera = ~df["lat"].between(LAT_MIN, LAT_MAX) | ~df["lon"].between(LON_MIN, LON_MAX)
        df.loc[fuera, ["lat", "lon"]] = None

    return df.reset_index(drop=True)


def tiene_detalle(df: pd.DataFrame) -> bool:
    """True si los datos traen nombres, coordenadas y servicios (API completa)."""
    return {"nom_museo", "lat", "serv_acce_banos"} <= set(df.columns)


# --------------------------------------------------------------------------
# Análisis
# --------------------------------------------------------------------------
def indicadores(df: pd.DataFrame) -> dict:
    """Indicadores principales de un subconjunto de museos."""
    informan = df["tiene_accesibilidad"].notna().sum()
    return {
        "museos": int(len(df)),
        "comunas": int(df["comuna"].nunique()),
        "pct_gratuitos": 100 * df["gratuito"].mean() if len(df) else 0.0,
        "pct_publicos": 100 * df["publico"].mean() if len(df) else 0.0,
        "pct_accesibles": (100 * df["tiene_accesibilidad"].sum() / informan) if informan else 0.0,
        "sin_info_accesibilidad": int(len(df) - informan),
    }


def resumen_por_region(df: pd.DataFrame) -> pd.DataFrame:
    """Museos por región (norte a sur): total, públicos, privados, % gratuitos."""
    tabla = (df.groupby("region", observed=True)
               .agg(museos=("comuna", "size"),
                    publicos=("publico", "sum"),
                    gratuitos=("gratuito", "sum"),
                    comunas=("comuna", "nunique"))
               .reset_index())
    tabla["privados"] = tabla["museos"] - tabla["publicos"]
    tabla["pct_gratuitos"] = 100 * tabla["gratuitos"] / tabla["museos"]
    tabla["pct_del_total"] = 100 * tabla["museos"] / tabla["museos"].sum()
    tabla["region"] = tabla["region"].astype(str)
    return tabla


def gratuidad_por_dependencia(df: pd.DataFrame) -> pd.DataFrame:
    """% de museos gratuitos según si son públicos o privados."""
    tabla = (df.groupby("dep_adm")
               .agg(museos=("gratuito", "size"), gratuitos=("gratuito", "sum"))
               .reset_index())
    tabla["pct_gratuitos"] = 100 * tabla["gratuitos"] / tabla["museos"]
    return tabla


def colecciones_principales(df: pd.DataFrame) -> pd.Series:
    """Cuántos museos tienen cada colección como principal (mayor a menor)."""
    return df["col_principal"].value_counts()


def colecciones_presentes(df: pd.DataFrame) -> pd.Series:
    """Cuántos museos tienen cada tipo de colección (un museo puede tener varias)."""
    columnas = [c for c in COLECCIONES if c in df]
    return (df[columnas].sum().rename(index=COLECCIONES)
              .astype(int).sort_values(ascending=False))


def servicios_accesibilidad(df: pd.DataFrame) -> pd.Series:
    """Cuántos museos ofrecen cada servicio de accesibilidad."""
    columnas = [c for c in ACCESIBILIDAD if c in df]
    return (df[columnas].sum().rename(index=ACCESIBILIDAD)
              .astype(int).sort_values(ascending=False))


def ranking_comunas(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Comunas con más museos."""
    return (df.groupby(["comuna", "region"], observed=True).size()
              .rename("museos").reset_index()
              .sort_values(["museos", "comuna"], ascending=[False, True])
              .head(n).reset_index(drop=True)
              .assign(region=lambda t: t["region"].astype(str)))


def concentracion(df: pd.DataFrame, regiones: list[str]) -> float:
    """% de museos que está en las regiones indicadas."""
    return 100 * df["region"].isin(regiones).mean() if len(df) else 0.0

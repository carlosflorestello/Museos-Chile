"""
graficos.py
===========
Gráficos con matplotlib. Cada función recibe datos ya procesados y devuelve
una figura que Streamlit muestra con ``st.pyplot``.
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import pandas as pd

# Paleta del proyecto (la misma del póster)
VERDE = "#2F6B5A"       # públicos / acento principal
ARENA = "#D9A441"       # privados
GRIS = "#A7ADB5"
FONDO = "#FFFFFF"
TEXTO = "#1E2430"

plt.rcParams.update({
    "figure.facecolor": FONDO, "axes.facecolor": FONDO,
    "axes.edgecolor": "#D0D4DA", "axes.labelcolor": TEXTO,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": TEXTO, "ytick.color": TEXTO,
    "font.size": 10, "axes.titleweight": "bold", "axes.titlesize": 12,
})


def _pct(valor: float) -> str:
    return f"{valor:.0f}%"


def barras_region_dependencia(tabla: pd.DataFrame) -> plt.Figure:
    """Barras horizontales apiladas: museos públicos y privados por región."""
    tabla = tabla.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(tabla) + 1.2))
    ax.barh(tabla["region"], tabla["publicos"], color=VERDE, label="Públicos")
    ax.barh(tabla["region"], tabla["privados"], left=tabla["publicos"],
            color=ARENA, label="Privados")
    for y, total in enumerate(tabla["museos"]):
        ax.text(total, y, f"  {total}", va="center", fontsize=8, color=TEXTO)
    ax.set_xlabel("Museos registrados")
    ax.set_title("Museos por región (norte a sur)")
    ax.legend(frameon=False, loc="lower right")
    ax.margins(x=0.1)
    fig.tight_layout()
    return fig


def barras_gratuidad_region(tabla: pd.DataFrame, promedio: float) -> plt.Figure:
    """% de museos gratuitos por región, con el promedio nacional marcado."""
    tabla = tabla.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.38 * len(tabla) + 1.2))
    colores = [VERDE if v >= promedio else GRIS for v in tabla["pct_gratuitos"]]
    ax.barh(tabla["region"], tabla["pct_gratuitos"], color=colores, zorder=2)
    for y, (valor, n) in enumerate(zip(tabla["pct_gratuitos"], tabla["museos"])):
        ax.text(valor - 1, y, f"{_pct(valor)} de {n}", va="center", ha="right",
                fontsize=8, color="white", fontweight="bold")
    ax.axvline(promedio, color=TEXTO, linestyle="--", linewidth=1, zorder=1)
    ax.text(promedio, len(tabla) - 0.4, f" promedio {_pct(promedio)}", fontsize=8)
    ax.set_xlim(0, 112)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter())
    ax.set_xlabel("Museos con ingreso gratuito")
    ax.set_title("¿Qué tan gratuitos son los museos de cada región?")
    fig.tight_layout()
    return fig


def barras_simples(serie: pd.Series, titulo: str, eje: str, total: int | None = None,
                   color: str = VERDE) -> plt.Figure:
    """Barras horizontales para un conteo (colecciones, servicios...)."""
    serie = serie.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 0.36 * len(serie) + 1.2))
    ax.barh(serie.index, serie.values, color=color)
    for y, valor in enumerate(serie.values):
        etiqueta = f"  {valor}" + (f" ({100 * valor / total:.0f}%)" if total else "")
        ax.text(valor, y, etiqueta, va="center", fontsize=8)
    ax.set_xlabel(eje)
    ax.set_title(titulo)
    ax.margins(x=0.18)
    fig.tight_layout()
    return fig


def mapa_puntos(df: pd.DataFrame) -> plt.Figure:
    """Mapa simple (sin fondo) de los museos con coordenadas, por dependencia."""
    datos = df.dropna(subset=["lat", "lon"])
    datos = datos[datos["lon"] > -80]          # sin Isla de Pascua, para no achicar Chile
    fig, ax = plt.subplots(figsize=(3.2, 8))
    for publico, color, etiqueta in [(True, VERDE, "Públicos"), (False, ARENA, "Privados")]:
        parte = datos[datos["publico"] == publico]
        ax.scatter(parte["lon"], parte["lat"], s=10, color=color, alpha=0.75, label=etiqueta)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    for borde in ax.spines.values():
        borde.set_visible(False)
    ax.legend(frameon=False, loc="lower left", fontsize=8)
    ax.set_title("Ubicación de los museos")
    fig.tight_layout()
    return fig

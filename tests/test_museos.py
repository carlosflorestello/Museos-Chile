"""Pruebas automáticas (ejecutar con: python -m pytest)."""
import json
from pathlib import Path

import pytest

from src import api_datos as api
from src import procesamiento as pr

RESPALDO = Path(__file__).resolve().parent.parent / "data" / "respaldo"


@pytest.fixture
def registros():
    ruta = RESPALDO / f"{api.ID_RECURSO}.json"
    return json.loads(ruta.read_text(encoding="utf-8"))["records"]


def test_si_no():
    assert pr.si_no("Sí") is True
    assert pr.si_no("No") is False
    assert pr.si_no("Sin datos") is None


def test_totales_coinciden_con_la_api(registros):
    # Conteos verificados con datastore_search + filters el 17-12-2026
    df = pr.limpiar(registros)
    assert len(df) == 485
    assert int(df["publico"].sum()) == 183
    assert int(df["gratuito"].sum()) == 378
    assert int((df["tiene_accesibilidad"] == False).sum()) == 120  # noqa: E712
    assert int((df["region"] == "Metropolitana").sum()) == 116


def test_regiones_cortas_y_ordenadas(registros):
    tabla = pr.resumen_por_region(pr.limpiar(registros))
    assert list(tabla["region"]) == pr.ORDEN_NORTE_SUR
    assert tabla["pct_del_total"].sum() == pytest.approx(100)


def test_accesibilidad_ignora_sin_datos(registros):
    ind = pr.indicadores(pr.limpiar(registros))
    assert ind["sin_info_accesibilidad"] == 51
    assert ind["pct_accesibles"] == pytest.approx(100 * 314 / 434)


def test_coordenadas_fuera_de_chile():
    crudo = [{"region": "Maule", "comuna": "Talca", "dep_adm": "Pública",
              "tipo_entrada": "Ingreso gratuito", "col_principal": "Arte",
              "no_serv_acce": "No", "lat": "35.4", "long": "-71.6"},
             {"region": "Maule", "comuna": "Talca", "dep_adm": "Pública",
              "tipo_entrada": "Ingreso gratuito", "col_principal": "Arte",
              "no_serv_acce": "No", "lat": "-35,4", "long": "-71.6"}]
    df = pr.limpiar(crudo)
    assert df.loc[0, "lat"] is None or df["lat"].isna().iloc[0]   # signo invertido
    assert df.loc[1, "lat"] == pytest.approx(-35.4)               # coma decimal


def test_respaldo_si_api_falla(monkeypatch):
    def falla(*_a, **_k):
        raise api.ErrorAPI("sin red")
    monkeypatch.setattr(api, "consultar_api", falla)
    assert api.buscar_recurso()[0] == api.ID_RECURSO
    registros, origen = api.descargar(api.ID_RECURSO)
    assert origen == "respaldo" and len(registros) == 485


def test_paginacion(monkeypatch):
    filas = [{"_id": i} for i in range(1200)]

    def falsa(accion, parametros):
        inicio = parametros["offset"]
        return {"total": len(filas), "records": filas[inicio:inicio + parametros["limit"]]}
    monkeypatch.setattr(api, "consultar_api", falsa)
    monkeypatch.setattr(api, "_guardar", lambda *a: None)
    registros, origen = api.descargar("x")
    assert len(registros) == 1200 and origen == "api"

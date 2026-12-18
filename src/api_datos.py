"""
api_datos.py
============
Acceso a la API REST pública de datos.gob.cl (plataforma CKAN).

Todos los datos se obtienen con consultas HTTP GET a dos acciones:

* ``package_show``     -> metadatos del conjunto "Directorio Registro de Museos
                          de Chile (RMC)" y su lista de recursos.
* ``datastore_search`` -> filas del recurso (un museo por fila), en JSON.

Si la API no responde, se usa la copia guardada en ``data/respaldo/``. La
interfaz siempre indica de dónde vienen los datos.
"""

from __future__ import annotations

import json
from pathlib import Path

import requests

URL_BASE = "https://datos.gob.cl/api/3/action"
ID_CONJUNTO = "dataset-rmc-2026"
URL_CONJUNTO = f"https://datos.gob.cl/dataset/{ID_CONJUNTO}"
# Recurso conocido (se usa si el catálogo no responde)
ID_RECURSO = "fb7ddc06-5b27-4332-b686-edf01b65d785"

CARPETA_RESPALDO = Path(__file__).resolve().parent.parent / "data" / "respaldo"
TIEMPO_ESPERA = 20
TAMANO_PAGINA = 500


class ErrorAPI(Exception):
    """La API respondió con error o no se pudo contactar."""


def consultar_api(accion: str, parametros: dict) -> dict:
    """GET a ``{URL_BASE}/{accion}``; devuelve el campo ``result``."""
    url = f"{URL_BASE}/{accion}"
    try:
        respuesta = requests.get(url, params=parametros, timeout=TIEMPO_ESPERA)
        respuesta.raise_for_status()
        contenido = respuesta.json()
    except (requests.RequestException, json.JSONDecodeError) as error:
        raise ErrorAPI(f"No se pudo consultar {accion}: {error}") from error
    if not contenido.get("success"):
        raise ErrorAPI(f"La API devolvió un error en {accion}: "
                       f"{contenido.get('error', 'sin detalle')}")
    return contenido["result"]


def _guardar(nombre: str, datos: dict) -> None:
    try:
        CARPETA_RESPALDO.mkdir(parents=True, exist_ok=True)
        (CARPETA_RESPALDO / nombre).write_text(
            json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass  # sistema de archivos de solo lectura (p. ej. en la nube)


def _leer(nombre: str) -> dict | None:
    ruta = CARPETA_RESPALDO / nombre
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else None


def buscar_recurso() -> tuple[str, str]:
    """Devuelve ``(resource_id, fecha)`` del recurso consultable más reciente.

    Si el catálogo no responde, devuelve el recurso conocido.
    """
    try:
        conjunto = consultar_api("package_show", {"id": ID_CONJUNTO})
        activos = [r for r in conjunto.get("resources", []) if r.get("datastore_active")]
        if activos:
            activos.sort(key=lambda r: r.get("last_modified") or "", reverse=True)
            return activos[0]["id"], (activos[0].get("last_modified") or "")[:10]
    except ErrorAPI:
        pass
    return ID_RECURSO, ""


def descargar(resource_id: str) -> tuple[list[dict], str]:
    """Descarga todas las filas con ``datastore_search`` (paginando).

    Devuelve ``(registros, origen)`` con origen ``"api"`` o ``"respaldo"``.
    """
    try:
        registros: list[dict] = []
        total = None
        while total is None or len(registros) < total:
            resultado = consultar_api("datastore_search", {
                "resource_id": resource_id,
                "limit": TAMANO_PAGINA,
                "offset": len(registros),
            })
            total = resultado.get("total", 0)
            lote = resultado.get("records", [])
            if not lote:
                break
            registros.extend(lote)
        _guardar(f"{resource_id}.json",
                 {"resource_id": resource_id, "total": total, "records": registros})
        return registros, "api"
    except ErrorAPI:
        respaldo = _leer(f"{resource_id}.json") or _leer(f"{ID_RECURSO}.json")
        if respaldo:
            return respaldo["records"], "respaldo"
        raise


def url_ejemplo(resource_id: str, limite: int = 5) -> str:
    return f"{URL_BASE}/datastore_search?resource_id={resource_id}&limit={limite}"

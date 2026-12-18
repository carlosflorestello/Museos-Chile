# Museos de Chile: explorador del Registro de Museos

Proyecto final (Solemne II), FITO9017 Programación 2.
Aplicación web en **Streamlit** que consulta la **API REST de datos.gob.cl**, procesa los datos con **pandas** y los grafica con **matplotlib**.

**Integrante:** Carlos Flores Tello

---

## 1. Datos

| | |
|---|---|
| Conjunto | *Directorio Registro de Museos de Chile (RMC)*, Servicio Nacional del Patrimonio Cultural |
| Portal | https://datos.gob.cl/dataset/dataset-rmc-2026 |
| Recurso | `fb7ddc06-5b27-4332-b686-edf01b65d785` (485 museos, 82 columnas) |
| Variables | ubicación (región, comuna, coordenadas), dependencia, tipo de entrada, colecciones, servicios de atención, educación y accesibilidad, redes sociales |

**Consultas a la API (GET):**

```
https://datos.gob.cl/api/3/action/package_show?id=dataset-rmc-2026
https://datos.gob.cl/api/3/action/datastore_search?resource_id=fb7ddc06-5b27-4332-b686-edf01b65d785&limit=500&offset=0
```

## 2. Estructura

```
museos/
├── app.py                  # interfaz Streamlit (filtros, 7 pestañas, mapa)
├── src/
│   ├── api_datos.py        # requests + json: consultas GET, paginación y respaldo
│   ├── procesamiento.py    # pandas: limpieza y análisis
│   └── graficos.py         # matplotlib: una función por gráfico
├── data/respaldo/          # copia parcial (7 columnas) para usar sin conexión
├── tests/                  # pruebas automáticas (pytest)
├── docs/img/               # gráficos exportados para el informe y el póster
├── .streamlit/config.toml  # tema visual
└── requirements.txt
```

## 3. Ejecutar localmente

Necesitas Python 3.10 o superior.

```bash
python -m venv .venv          # opcional
# Windows: .venv\Scripts\activate    ·    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

La app se abre en `http://localhost:8501`. Con conexión, la barra lateral muestra un aviso verde y están disponibles todas las funciones. Sin conexión, usa el respaldo parcial: indicadores, regiones y colecciones principales funcionan, pero no hay mapa, buscador por nombre ni detalle de servicios.

Pruebas: `pip install pytest` y luego `python -m pytest`.

## 4. Publicar en Streamlit Community Cloud (gratis)

1. Sube esta carpeta a un repositorio público de GitHub.
2. Entra a https://share.streamlit.io con tu cuenta de GitHub.
3. Haz clic en **Create app**, elige el repositorio y la rama, y escribe `app.py` como *Main file path*.
4. Haz clic en **Deploy** y pega el enlace (`https://<nombre>.streamlit.app`) en el informe.

## 5. Funcionalidades

- **Filtros**: regiones, dependencia (pública/privada), tipo de entrada, colección principal y "solo con servicios de accesibilidad".
- **Resumen**: 4 indicadores, museos por región y dependencia, hallazgos que se recalculan y comunas con más museos.
- **Mapa**: cada museo como un punto, coloreado por dependencia.
- **Regiones**: porcentaje de museos gratuitos por región comparado con el promedio, y tabla.
- **Colecciones**: colección principal y todas las colecciones que tiene cada museo.
- **Accesibilidad**: comparación entre públicos y privados, y servicios ofrecidos.
- **Directorio**: buscador por nombre, enlaces a sitios web y descarga en CSV.

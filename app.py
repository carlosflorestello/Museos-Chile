"""
app.py — Aplicación Streamlit del proyecto
==========================================
"Museos de Chile: dónde están, cuánto cuestan y qué tan accesibles son"

Ejecutar localmente:
    pip install -r requirements.txt
    streamlit run app.py

Flujo: API datos.gob.cl (requests/json) -> limpieza y análisis (pandas)
       -> gráficos (matplotlib) -> interfaz interactiva (streamlit).
"""

import streamlit as st

from src import api_datos as api
from src import graficos as gr
from src import procesamiento as pr

st.set_page_config(page_title="Museos de Chile · Explorador",
                   page_icon="🏛️", layout="wide")

COLOR_PUBLICO = "#2F6B5A"
COLOR_PRIVADO = "#D9A441"


def dec(valor: float, decimales: int = 1) -> str:
    """66.48 -> '66,5' (coma decimal)."""
    return f"{valor:,.{decimales}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# --------------------------------------------------------------------------
# Carga de datos (con caché: la API se consulta una vez por hora)
# --------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner="Consultando datos.gob.cl…")
def cargar():
    resource_id, fecha = api.buscar_recurso()
    registros, origen = api.descargar(resource_id)
    return pr.limpiar(registros), origen, resource_id, fecha


try:
    museos, origen, resource_id, fecha = cargar()
except api.ErrorAPI as error:
    st.error("No fue posible conectarse a datos.gob.cl y no hay datos de respaldo.\n\n"
             f"Detalle: {error}")
    st.stop()

detalle = pr.tiene_detalle(museos)


# --------------------------------------------------------------------------
# Barra lateral: filtros
# --------------------------------------------------------------------------
with st.sidebar:
    st.header("🔎 Filtros")
    regiones_sel = st.multiselect("Regiones", pr.ORDEN_NORTE_SUR,
                                  placeholder="Todas las regiones")
    dependencia_sel = st.segmented_control(
        "Dependencia", ["Pública", "Privada"], selection_mode="multi",
        default=["Pública", "Privada"])
    entrada_sel = st.segmented_control(
        "Entrada", ["Ingreso gratuito", "Cobro de entrada"], selection_mode="multi",
        default=["Ingreso gratuito", "Cobro de entrada"])
    colecciones_sel = st.multiselect(
        "Colección principal", sorted(museos["col_principal"].unique()),
        placeholder="Todas las colecciones")
    solo_accesibles = st.toggle("Solo con servicios de accesibilidad")

    st.divider()
    if origen == "api":
        st.success("Datos en vivo desde la API de datos.gob.cl", icon="🟢")
    else:
        st.warning("Sin conexión a la API: se muestran datos guardados (sin mapa, "
                   "nombres ni detalle de servicios).", icon="🟠")
    st.caption(f"Fuente: [Registro de Museos de Chile (RMC)]({api.URL_CONJUNTO}), "
               "Servicio Nacional del Patrimonio Cultural")

# Aplicar filtros
df = museos
if regiones_sel:
    df = df[df["region"].isin(regiones_sel)]
df = df[df["dep_adm"].isin(dependencia_sel or [])]
df = df[df["tipo_entrada"].isin(entrada_sel or [])]
if colecciones_sel:
    df = df[df["col_principal"].isin(colecciones_sel)]
if solo_accesibles:
    df = df[df["tiene_accesibilidad"].fillna(False)]
ambito = ", ".join(regiones_sel) if regiones_sel else "Todo Chile"


# --------------------------------------------------------------------------
# Encabezado e indicadores
# --------------------------------------------------------------------------
st.title("🏛️ Museos de Chile")
st.markdown("Explorador del **Registro de Museos de Chile**: dónde están los museos, "
            f"quién los administra, cuánto cuesta entrar y qué tan accesibles son. **{ambito}**")

if df.empty:
    st.info("Ningún museo cumple todos los filtros elegidos. Prueba quitando alguno.")
    st.stop()

ind = pr.indicadores(df)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Museos", ind["museos"], help=f"en {ind['comunas']} comunas")
c2.metric("Con ingreso gratuito", f"{dec(ind['pct_gratuitos'])}%")
c3.metric("Públicos", f"{dec(ind['pct_publicos'])}%")
c4.metric("Con algún servicio de accesibilidad", f"{dec(ind['pct_accesibles'])}%",
          help=f"Sobre los museos que informan. {ind['sin_info_accesibilidad']} no informan.")

pestanas = st.tabs(["Resumen", "Mapa", "Regiones", "Colecciones",
                    "Accesibilidad", "Directorio", "Acerca de"])


# --------------------------------------------------------------------------
# Resumen
# --------------------------------------------------------------------------
with pestanas[0]:
    tabla_reg = pr.resumen_por_region(df)
    izq, der = st.columns([3, 2])
    with izq:
        st.pyplot(gr.barras_region_dependencia(tabla_reg))
    with der:
        st.subheader("Hallazgos automáticos")
        dep = pr.gratuidad_por_dependencia(df).set_index("dep_adm")["pct_gratuitos"]
        top = pr.ranking_comunas(df, 1).iloc[0]
        lineas = [
            f"- **{dec(pr.concentracion(df, ['Metropolitana', 'Valparaíso']))}%** de los museos "
            "mostrados está en las regiones Metropolitana y de Valparaíso.",
            f"- La comuna con más museos es **{top['comuna']}** ({top['museos']}).",
        ]
        if {"Pública", "Privada"} <= set(dep.index):
            lineas.append(f"- Son gratuitos el **{dec(dep['Pública'], 0)}%** de los públicos "
                          f"y el **{dec(dep['Privada'], 0)}%** de los privados.")
        principal = pr.colecciones_principales(df)
        lineas.append(f"- La colección principal más común es **{principal.index[0]}** "
                      f"({dec(100 * principal.iloc[0] / len(df), 0)}% de los museos).")
        lineas.append(f"- **{ind['sin_info_accesibilidad']}** museos no informan si tienen "
                      "servicios de accesibilidad.")
        st.markdown("\n".join(lineas))
        st.subheader("Comunas con más museos")
        st.dataframe(pr.ranking_comunas(df, 8).rename(columns={
            "comuna": "Comuna", "region": "Región", "museos": "Museos"}),
            hide_index=True, width="stretch")


# --------------------------------------------------------------------------
# Mapa
# --------------------------------------------------------------------------
with pestanas[1]:
    if not detalle:
        st.info("El mapa necesita las coordenadas, que llegan solo con conexión a la API.")
    else:
        puntos = df.dropna(subset=["lat", "lon"]).copy()
        puntos["color"] = puntos["publico"].map({True: COLOR_PUBLICO, False: COLOR_PRIVADO})
        st.markdown(f"{len(puntos)} museos con coordenadas · "
                    f"<span style='color:{COLOR_PUBLICO}'>●</span> públicos  "
                    f"<span style='color:{COLOR_PRIVADO}'>●</span> privados",
                    unsafe_allow_html=True)
        st.map(puntos, latitude="lat", longitude="lon", color="color", size=900)


# --------------------------------------------------------------------------
# Regiones
# --------------------------------------------------------------------------
with pestanas[2]:
    st.pyplot(gr.barras_gratuidad_region(tabla_reg, ind["pct_gratuitos"]))
    st.dataframe(
        tabla_reg[["region", "museos", "publicos", "privados", "gratuitos",
                   "pct_gratuitos", "comunas", "pct_del_total"]].rename(columns={
            "region": "Región", "museos": "Museos", "publicos": "Públicos",
            "privados": "Privados", "gratuitos": "Gratuitos",
            "pct_gratuitos": "% gratuitos", "comunas": "Comunas con museo",
            "pct_del_total": "% del total"}),
        hide_index=True, width="stretch",
        column_config={
            "% gratuitos": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100),
            "% del total": st.column_config.NumberColumn(format="%.1f%%")})


# --------------------------------------------------------------------------
# Colecciones
# --------------------------------------------------------------------------
with pestanas[3]:
    izq, der = st.columns(2)
    with izq:
        st.pyplot(gr.barras_simples(pr.colecciones_principales(df),
                                    "Colección principal", "Museos", total=len(df)))
    with der:
        if detalle:
            st.pyplot(gr.barras_simples(pr.colecciones_presentes(df),
                                        "Colecciones que tiene cada museo (puede tener varias)",
                                        "Museos", total=len(df), color=gr.ARENA))
        else:
            st.info("El detalle de todas las colecciones llega solo con conexión a la API.")


# --------------------------------------------------------------------------
# Accesibilidad
# --------------------------------------------------------------------------
with pestanas[4]:
    acc = df.groupby("dep_adm")["tiene_accesibilidad"].agg(["sum", "count"])
    for dependencia, fila in acc.iterrows():
        if fila["count"]:
            st.markdown(f"- **{dependencia}s:** {dec(100 * fila['sum'] / fila['count'], 0)}% "
                        f"tiene al menos un servicio ({int(fila['sum'])} de {int(fila['count'])} "
                        "que informan).")
    if detalle:
        st.pyplot(gr.barras_simples(pr.servicios_accesibilidad(df),
                                    "Servicios de accesibilidad ofrecidos", "Museos",
                                    total=len(df)))
    else:
        st.info("El detalle por servicio llega solo con conexión a la API.")


# --------------------------------------------------------------------------
# Directorio
# --------------------------------------------------------------------------
with pestanas[5]:
    columnas = {"nom_museo": "Museo", "region": "Región", "comuna": "Comuna",
                "dep_adm": "Dependencia", "tipo_entrada": "Entrada",
                "col_principal": "Colección principal", "web": "Sitio web"}
    vista = df[[c for c in columnas if c in df]].rename(columns=columnas)
    if detalle:
        texto = st.text_input("Buscar museo por nombre", placeholder="Ej.: Arqueológico")
        if texto:
            vista = vista[vista["Museo"].str.contains(texto, case=False, na=False)]
    st.caption(f"{len(vista)} museos")
    st.dataframe(vista, hide_index=True, width="stretch",
                 column_config={"Sitio web": st.column_config.LinkColumn()})
    st.download_button("⬇️ Descargar CSV", vista.to_csv(index=False).encode("utf-8-sig"),
                       file_name="museos_chile_filtrados.csv", mime="text/csv")


# --------------------------------------------------------------------------
# Acerca de
# --------------------------------------------------------------------------
with pestanas[6]:
    st.markdown(f"""
**Fuente:** *Directorio Registro de Museos de Chile (RMC)*, Servicio Nacional del
Patrimonio Cultural, publicado en [datos.gob.cl]({api.URL_CONJUNTO}){f' (recurso del {fecha})' if fecha else ''}.

**Cómo se obtienen los datos (API REST, método GET):**
1. `package_show` encuentra el recurso más reciente con *datastore* activo.
2. `datastore_search` descarga sus filas en páginas de {api.TAMANO_PAGINA}.

Prueba la consulta en tu navegador:
""")
    st.code(api.url_ejemplo(resource_id), language="text")
    st.markdown("""
**Limpieza aplicada:** respuestas Sí/No a booleanos ("Sin datos" queda como faltante),
coordenadas a número y descarte de las que caen fuera de Chile, nombres de región
acortados y ordenados de norte a sur, y la columna negativa `no_serv_acce` invertida.

**Limitaciones:** el registro es voluntario, así que pueden existir museos que no
aparecen. No incluye visitantes ni población, por lo que no se calculan tasas por
habitante. Los nombres de los servicios de accesibilidad interpretan los códigos
del RMC.
""")

import logging

import config  # Debe ir primero: prepara los certificados antes de conectar con Google.
import streamlit as st
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from cadenas import generar_prd, responder_conversacion
from exportadores import prd_a_markdown

NOMBRES_FASE = {"producto": "Definición del producto", "tecnica": "Decisiones técnicas"}


def iniciar_estado() -> None:
    """Inicializa la información que vive solo durante esta sesión de Streamlit."""
    valores = {
        "mensajes": [{
            "rol": "assistant",
            "contenido": "Soy SpecLab, tu asistente para definir productos de software. Cuéntame qué aplicación quieres crear.",
            "fase": "producto"}],
        "fase": "producto",
        "preferencias_tecnicas": [],
        "prd": None,
        "prd_markdown": None,
        "documento_tecnico": None,
        "documento_tecnico_markdown": None,
        "historias_csv": None,
        "fuentes_recuperadas": [],
        "documento_tecnico_pendiente": False,
        "prd_pendiente": False,
        "version_prd": 0,
        "mensaje_fallido": None,
        "error": None,
        "mensaje_exito": None}
    for clave, valor in valores.items():
        st.session_state.setdefault(clave, valor)


def vaciar_sesion() -> None:
    """Borra la conversación y los documentos, pero conserva la configuración lateral."""
    for clave in list(st.session_state):
        if not str(clave).startswith("cfg_"):
            del st.session_state[clave]
    iniciar_estado()


def construir_historial() -> list[BaseMessage]:
    """Convierte los mensajes guardados al formato de LangChain, sin el saludo inicial."""
    return [HumanMessage(m["contenido"]) if m["rol"] == "user" else AIMessage(m["contenido"])
            for m in st.session_state.mensajes[1:]]


def explicar_error(error: Exception) -> str:
    """Traduce los fallos habituales del proveedor a un mensaje comprensible."""
    detalle = f"{type(error).__name__}: {error}"
    logging.warning("Fallo al consultar Gemini: %s", detalle)
    if "OutputParserException" in detalle or "ValidationError" in detalle:
        return ("La respuesta del modelo no cumple la estructura del documento. "
                "Se conserva la última versión válida; vuelve a intentarlo.")
    if "API key not valid" in detalle or "API_KEY_INVALID" in detalle:
        return "La API key de Google no es válida. Revísala en la barra lateral."
    if "RESOURCE_EXHAUSTED" in detalle or "429" in detalle:
        return "Se ha agotado la cuota de Gemini. Espera un poco o cambia de modelo."
    if "UNAVAILABLE" in detalle or "503" in detalle:
        return "Gemini está saturado en este momento. Inténtalo de nuevo en unos segundos."
    if "Timeout" in detalle or "timed out" in detalle or "DEADLINE_EXCEEDED" in detalle:
        return "Gemini ha tardado demasiado en responder. Pulsa «Reintentar»."
    return f"No se ha podido obtener respuesta del modelo ({type(error).__name__})."


def enviar_mensaje(mensaje: str, llm: ChatGoogleGenerativeAI) -> None:
    """Responde al usuario y guarda el turno completo solo si el modelo ha contestado."""
    estado = st.session_state
    estado.error = None
    estado.mensaje_fallido = None
    try:
        respuesta = responder_conversacion(mensaje, construir_historial(), estado.fase, llm)
        if not respuesta.strip():
            raise ValueError("Respuesta vacía")
    except Exception as error:
        estado.error = explicar_error(error)
        estado.mensaje_fallido = mensaje
        return
    estado.mensajes += [
        {"rol": "user", "contenido": mensaje, "fase": estado.fase},
        {"rol": "assistant", "contenido": respuesta, "fase": estado.fase}]
    if estado.fase == "tecnica":
        estado.preferencias_tecnicas.append(mensaje)


def generar_prd_accion(llm: ChatGoogleGenerativeAI) -> None:
    """Genera el PRD y lo guarda solo si es válido; si falla, conserva la versión anterior."""
    estado = st.session_state
    estado.error = None
    estado.mensaje_fallido = None
    try:
        prd = generar_prd(construir_historial(), llm)
        prd_markdown = prd_a_markdown(prd)
    except Exception as error:
        estado.error = explicar_error(error)
        return
    estado.prd = prd
    estado.prd_markdown = prd_markdown
    estado.prd_pendiente = False
    estado.version_prd += 1
    if estado.documento_tecnico is not None:
        estado.documento_tecnico_pendiente = True
    estado.fase = "tecnica"
    estado.mensajes.append({
        "rol": "assistant",
        "contenido": (f"He generado `PRD.md` (versión {estado.version_prd}). Puedes revisarlo en "
                      "«Documentos» y descargarlo. Si quieres corregir algo, dímelo y vuelve a "
                      "pulsar «Generar PRD». Pasamos a las decisiones técnicas: ¿tienes "
                      "preferencias o restricciones sobre lenguajes, frameworks, base de datos "
                      "o despliegue?"),
        "fase": "tecnica"})
    estado.mensaje_exito = f"PRD generado (versión {estado.version_prd})."


st.set_page_config(page_title="101_SpecLab", page_icon="🧭", layout="wide")
iniciar_estado()

with st.sidebar:
    st.header("Configuración")
    api_key = st.text_input("API key de Google", type="password", key="cfg_api_key",
                            help="Solo se usa durante esta sesión; la aplicación no la guarda.")
    modelo = st.selectbox("Modelo", config.MODELOS, key="cfg_modelo")
    k = st.number_input("Documentos técnicos recuperados (K)", min_value=1, max_value=15,
                        value=config.SEARCH_K, key="cfg_k")
    temperatura = st.number_input("Temperatura del modelo", min_value=0.0, max_value=2.0,
                                  value=config.TEMPERATURE, step=0.1, key="cfg_temperatura")
    st.divider()
    hay_conversacion = len(st.session_state.mensajes) > 1
    pulsar_prd = st.button("Generar PRD", width="stretch", disabled=not (api_key.strip() and hay_conversacion),
                           help="Usa toda la conversación. Vuelve a pulsarlo para incorporar correcciones.")
    # TODO: activar cada botón cuando esté implementada su generación.
    st.button("Generar documento técnico", width="stretch", disabled=True)
    st.button("Generar CSV de historias", width="stretch", disabled=True)
    st.button("Vaciar sesión", width="stretch", on_click=vaciar_sesion)

# Modelo creado una vez leída la configuración.
llm = None
if api_key.strip():
    llm = ChatGoogleGenerativeAI(
        model=modelo,
        google_api_key=api_key.strip(),
        temperature=float(temperatura),
        timeout=config.MODEL_TIMEOUT,
        max_retries=config.MAX_INTENTOS)

if pulsar_prd and llm is not None:
    with st.spinner("Generando el PRD..."):
        generar_prd_accion(llm)
    st.rerun()

if st.session_state.mensaje_exito:
    st.toast(st.session_state.mensaje_exito, icon="✅")
    st.session_state.mensaje_exito = None

st.title("101_SpecLab")
st.caption("Asistente para definir productos de software")

columna_chat, columna_archivos = st.columns([2, 1], gap="large")

with columna_chat:
    st.subheader("Conversación")
    st.caption(f"Fase actual: {NOMBRES_FASE[st.session_state.fase]}")
    ventana = st.container(height=520)
    for m in st.session_state.mensajes:
        ventana.chat_message(m["rol"]).markdown(m["contenido"])

    entrada = st.chat_input("Escribe tu mensaje", disabled=llm is None)
    if llm is None:
        st.info("Introduce tu API key de Google en la barra lateral para empezar.")

    if st.session_state.error:
        st.error(st.session_state.error)
    if st.session_state.mensaje_fallido:
        st.caption(f"Mensaje sin enviar: {st.session_state.mensaje_fallido}")
        if st.button("Reintentar", disabled=llm is None):
            entrada = st.session_state.mensaje_fallido

    if entrada and llm is not None:
        ventana.chat_message("user").markdown(entrada)
        with ventana.chat_message("assistant"), st.spinner("Pensando..."):
            enviar_mensaje(entrada, llm)
        st.rerun()

    st.subheader("Documentos")
    pestana_prd, pestana_tecnico = st.tabs(["PRD", "Documento técnico"])
    with pestana_prd:
        if st.session_state.prd_markdown:
            st.caption(f"Versión {st.session_state.version_prd}")
            st.markdown(st.session_state.prd_markdown)
        else:
            st.caption("Cuando la idea esté clara, pulsa «Generar PRD» en la barra lateral.")
    with pestana_tecnico:
        st.caption("Pendiente de implementar.")

with columna_archivos:
    st.subheader("Archivos generados")
    if st.session_state.prd_markdown:
        st.download_button("PRD.md", data=st.session_state.prd_markdown, file_name="PRD.md",
                           mime="text/markdown", icon=":material/download:", width="stretch")
    else:
        st.caption("Todavía no hay documentos.")
    st.divider()
    st.subheader("Fuentes recuperadas")
    st.caption("Aparecerán al generar el documento técnico.")

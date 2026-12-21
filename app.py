import logging

import config  # Debe ir primero: prepara los certificados antes de conectar con Google.
import streamlit as st
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from cadenas import (FuenteNoRecuperada, generar_documento_tecnico, generar_prd, planificar_consultas,
                     responder_conversacion)
from exportadores import documento_tecnico_a_markdown, historias_a_csv, prd_a_markdown
from rag import BaseDocumentalNoDisponible, formatear_contexto, recuperar_contexto

ESTILO_PASOS = """
<style>
.pasos {display: flex; gap: .5rem; margin: .25rem 0 1.25rem; flex-wrap: wrap;}
.paso {flex: 1; min-width: 150px; padding: .55rem .8rem; border-radius: .75rem;
       border: 1px solid #DCDDF3; background: #FFFFFF; color: #6B6F94; font-size: .9rem;}
.paso b {display: block; font-size: .75rem; letter-spacing: .04em; text-transform: uppercase;}
.paso.hecho {background: #EEF0FF; color: #1E1B4B;}
.paso.actual {background: #4F46E5; border-color: #4F46E5; color: #FFFFFF;}
</style>
"""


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
        "version_documento_tecnico": 0,
        "consultas_rag": [],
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
    if isinstance(error, BaseDocumentalNoDisponible):
        return str(error)
    if isinstance(error, FuenteNoRecuperada):
        return (f"El documento técnico no se ha guardado: {error}. "
                "Se conserva la última versión válida; vuelve a intentarlo.")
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
        if estado.documento_tecnico is not None:
            estado.documento_tecnico_pendiente = True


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
    if estado.historias_csv is not None:
        # El CSV sale del PRD: si ya se había exportado, se rehace para no descargar uno antiguo.
        estado.historias_csv = historias_a_csv(prd)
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


def generar_csv_accion() -> None:
    """Exporta las historias del PRD actual a CSV; no llama al modelo."""
    estado = st.session_state
    estado.error = None
    try:
        estado.historias_csv = historias_a_csv(estado.prd)
    except Exception as error:
        estado.error = f"No se ha podido generar el CSV ({type(error).__name__})."
        return
    estado.mensaje_exito = f"CSV generado con {len(estado.prd.historias_usuario)} historias de usuario."


def resumir_fase_tecnica() -> str:
    """Conversación de la fase técnica: las respuestas solo se entienden con su pregunta."""
    return "\n".join(f"{'Usuario' if m['rol'] == 'user' else 'Asistente'}: {m['contenido']}"
                     for m in st.session_state.mensajes if m["fase"] == "tecnica")


def dibujar_pasos() -> None:
    """Muestra en qué punto del proceso está la sesión: pasos hechos, paso actual y pendientes."""
    estado = st.session_state
    pasos = [
        ("1 · Idea", "Describe el producto", len(estado.mensajes) > 1),
        ("2 · PRD", "Genera y corrige el PRD", estado.prd is not None),
        ("3 · Decisiones técnicas", "Indica tecnologías y restricciones",
         bool(estado.preferencias_tecnicas) or estado.documento_tecnico is not None),
        ("4 · Documento técnico", "Consulta el corpus y descarga",
         estado.documento_tecnico is not None and not estado.documento_tecnico_pendiente)]
    # El paso actual es el primero sin completar; si están todos, no se resalta ninguno.
    actual = next((i for i, (_, _, hecho) in enumerate(pasos) if not hecho), None)
    bloques = []
    for i, (titulo, detalle, hecho) in enumerate(pasos):
        clase = "actual" if i == actual else "hecho" if hecho else ""
        marca = "✓ " if hecho else ""
        bloques.append(f'<div class="paso {clase}"><b>{marca}{titulo}</b>{detalle}</div>')
    st.markdown(ESTILO_PASOS + f'<div class="pasos">{"".join(bloques)}</div>', unsafe_allow_html=True)


def generar_documento_tecnico_accion(llm: ChatGoogleGenerativeAI, api_key: str, k: int,
                                     avisar=lambda texto: None) -> None:
    """Consulta el RAG y genera el documento técnico; si algo falla, conserva la versión anterior.

    `avisar` recibe un texto por cada paso terminado, para enseñar el progreso en pantalla.
    """
    estado = st.session_state
    estado.error = None
    estado.mensaje_fallido = None
    preferencias = resumir_fase_tecnica()
    try:
        avisar("Planificando las búsquedas a partir del PRD y de tus decisiones…")
        consultas = planificar_consultas(estado.prd_markdown, preferencias, llm)
        avisar(f"**{len(consultas)} búsquedas planificadas:** " + ", ".join(f"«{c}»" for c in consultas))
        documentos = recuperar_contexto(consultas, api_key, k, config.MAX_DOCUMENTOS_CONTEXTO)
        avisar(f"**{len(documentos)} fichas recuperadas** del corpus (K = {k} por búsqueda, sin repetir)")
        avisar("Redactando el documento técnico con esas fichas…")
        recuperadas = {documento.metadata["fuente"] for documento in documentos}
        documento_tecnico = generar_documento_tecnico(
            estado.prd_markdown, preferencias, formatear_contexto(documentos), llm, recuperadas)
        markdown = documento_tecnico_a_markdown(documento_tecnico)
        avisar(f"**Documento redactado** con {len(documento_tecnico.fuentes)} fuentes citadas")
    except Exception as error:
        estado.error = explicar_error(error)
        return
    citadas = {fuente.fuente for fuente in documento_tecnico.fuentes}
    estado.documento_tecnico = documento_tecnico
    estado.documento_tecnico_markdown = markdown
    estado.documento_tecnico_pendiente = False
    estado.version_documento_tecnico += 1
    estado.consultas_rag = consultas
    estado.fuentes_recuperadas = [{
        "fuente": documento.metadata["fuente"],
        "distancia": documento.metadata["distancia"],
        "consulta": documento.metadata["consulta"],
        "citada": documento.metadata["fuente"] in citadas,
        "extracto": documento.page_content[:600]} for documento in documentos]
    estado.mensajes.append({
        "rol": "assistant",
        "contenido": (f"He generado `docu_tech.md` (versión {estado.version_documento_tecnico}) con "
                      f"{len(documentos)} fichas del corpus, recuperadas mediante {len(consultas)} "
                      "búsquedas. Las tienes en «Fuentes recuperadas». Si cambias alguna decisión, "
                      "dímelo y vuelve a pulsar «Generar documento técnico»."),
        "fase": "tecnica"})
    estado.mensaje_exito = f"Documento técnico generado (versión {estado.version_documento_tecnico})."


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
    pulsar_tecnico = st.button("Generar documento técnico", width="stretch",
                               disabled=not (api_key.strip() and st.session_state.prd_markdown),
                               help="Necesita el PRD. Consulta el corpus según tus preferencias técnicas.")
    st.button("Generar CSV de historias", width="stretch", on_click=generar_csv_accion,
              disabled=st.session_state.prd is None,
              help="Exporta las historias del PRD actual para importarlas en Jira. No usa el modelo.")
    st.button("Vaciar sesión", width="stretch", on_click=vaciar_sesion)
    # Hueco junto a los botones para el progreso de la generación: se ve aunque la página esté desplazada.
    zona_progreso = st.container()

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
    with zona_progreso, st.spinner("Generando el PRD..."):
        generar_prd_accion(llm)
    st.rerun()

if pulsar_tecnico and llm is not None:
    # Panel con los pasos del RAG: se ve cuándo se planifica, se consulta el corpus y se redacta.
    with zona_progreso, st.status("Generando el documento técnico…", expanded=True) as panel:
        generar_documento_tecnico_accion(llm, api_key.strip(), int(k), avisar=st.write)
        if st.session_state.error:
            panel.update(label="No se ha podido generar el documento técnico", state="error")
        else:
            panel.update(label="Documento técnico generado", state="complete")
    st.rerun()

if st.session_state.mensaje_exito:
    st.toast(st.session_state.mensaje_exito, icon="✅")
    st.session_state.mensaje_exito = None

st.title("101_SpecLab")
st.caption("Asistente para definir productos de software")
dibujar_pasos()

columna_chat, columna_archivos = st.columns([2, 1], gap="large")

with columna_chat:
    st.subheader("Conversación")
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
        if st.session_state.documento_tecnico_markdown:
            st.caption(f"Versión {st.session_state.version_documento_tecnico}")
            if st.session_state.documento_tecnico_pendiente:
                st.warning("Ha habido cambios después de generarlo (nuevo PRD o nuevas decisiones). "
                           "Pulsa «Generar documento técnico» para actualizarlo.")
            st.markdown(st.session_state.documento_tecnico_markdown)
        else:
            st.caption("Tras el PRD, comenta tus preferencias técnicas y pulsa «Generar documento técnico».")

with columna_archivos:
    st.subheader("Archivos generados")
    if st.session_state.prd_markdown:
        st.download_button("PRD.md", data=st.session_state.prd_markdown, file_name="PRD.md",
                           mime="text/markdown", icon=":material/download:", width="stretch")
    if st.session_state.documento_tecnico_markdown:
        st.download_button("docu_tech.md", data=st.session_state.documento_tecnico_markdown,
                           file_name="docu_tech.md", mime="text/markdown",
                           icon=":material/download:", width="stretch")
    if st.session_state.historias_csv:
        st.download_button("historias_usuario.csv", data=st.session_state.historias_csv,
                           file_name="historias_usuario.csv", mime="text/csv",
                           icon=":material/download:", width="stretch")
    if not (st.session_state.prd_markdown or st.session_state.documento_tecnico_markdown):
        st.caption("Todavía no hay documentos.")
    st.divider()
    st.subheader("Fuentes recuperadas")
    if st.session_state.fuentes_recuperadas:
        fuentes = st.session_state.fuentes_recuperadas
        citadas = sum(fuente["citada"] for fuente in fuentes)
        st.caption(f"{len(fuentes)} fichas recuperadas, {citadas} citadas en el documento. "
                   "Búsquedas: " + "; ".join(f"«{c}»" for c in st.session_state.consultas_rag))
        for numero, fuente in enumerate(fuentes, 1):
            icono = ":material/check_circle:" if fuente["citada"] else ":material/radio_button_unchecked:"
            with st.expander(f"Documento {numero} · {fuente['fuente']}", icon=icono):
                if fuente["citada"]:
                    st.badge("Citada", icon=":material/check:", color="green")
                else:
                    st.badge("No citada", color="gray")
                # La distancia coseno va de 0 (idéntico) a 2; para leerla, se muestra 1 - distancia.
                similitud = min(max(1 - float(fuente["distancia"]), 0.0), 1.0)
                st.progress(similitud, text=f"Similitud con la búsqueda: {similitud:.0%}")
                st.caption(f"Encontrada con la búsqueda «{fuente['consulta']}»")
                st.text(fuente["extracto"] + "…")
    else:
        st.caption("Aparecerán al generar el documento técnico.")

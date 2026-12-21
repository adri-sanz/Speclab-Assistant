import re
from time import perf_counter

from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from config import CORPUS_PATH, RAZONAMIENTO_CHAT
from esquemas import PRD, ConsultasRAG, DocumentoTecnico
from prompts import (CONSULTAS_RAG_PROMPT, CONVERSACION_PRODUCTO_PROMPT, CONVERSACION_TECNICA_PROMPT,
                     DOCUMENTO_TECNICO_PROMPT, PRD_PROMPT)


class FuenteNoRecuperada(ValueError):
    """El documento técnico cita una fuente que no estaba en el contexto recuperado."""


def normalizar_fuente(texto: str) -> str:
    """Deja solo la ruta de la ficha aunque el modelo copie la etiqueta entera.

    Por ejemplo, «[Fuente: corpus/03_frontend/react.md]» o «`03_frontend/react.md`»
    quedan como «03_frontend/react.md».
    """
    ruta = texto.strip().strip("`'\"«»").strip()
    ruta = re.sub(r"^\[?\s*fuente\s*:\s*", "", ruta, flags=re.IGNORECASE)
    ruta = ruta.rstrip("]").strip().strip("`'\"«»").strip()
    return ruta.removeprefix("corpus/")


def responder_conversacion(mensaje: str, historial: list[BaseMessage], fase: str,
                            llm: ChatGoogleGenerativeAI) -> str:
    """Ejecuta la cadena de conversación adecuada para la fase controlada por Python."""
    prompt = CONVERSACION_PRODUCTO_PROMPT if fase == "producto" else CONVERSACION_TECNICA_PROMPT
    cadena = prompt | llm.bind(thinking_level=RAZONAMIENTO_CHAT)
    inicio = perf_counter()
    respuesta = cadena.invoke({"historial": historial, "mensaje": mensaje})
    uso = respuesta.usage_metadata or {}
    print(f"[chat] {perf_counter() - inicio:.1f} s | entrada: {uso.get('input_tokens')} tokens | "
          f"salida: {uso.get('output_tokens')} | razonamiento: "
          f"{uso.get('output_token_details', {}).get('reasoning')}", flush=True)
    return respuesta.text


def generar_prd(historial: list[BaseMessage], llm: ChatGoogleGenerativeAI) -> PRD:
    """Genera el PRD a partir de la conversación y lo devuelve validado por Pydantic.

    Si el modelo devuelve datos que no cumplen el esquema, se lanza una excepción y quien
    llama decide qué hacer: aquí no se guarda nada.
    """
    cadena = PRD_PROMPT | llm.with_structured_output(PRD)
    inicio = perf_counter()
    prd = cadena.invoke({"historial": historial})
    print(f"[prd] {perf_counter() - inicio:.1f} s | {len(prd.casos_uso)} casos de uso | "
          f"{len(prd.historias_usuario)} historias", flush=True)
    return prd


def temas_del_corpus() -> str:
    """Lista legible de las fichas del corpus, sacada de sus nombres de archivo."""
    return "\n".join(f"- {archivo.parent.name[3:].replace('_', ' ')}: {archivo.stem.replace('_', ' ')}"
                     for archivo in sorted(CORPUS_PATH.rglob("*.md")))


def planificar_consultas(prd_markdown: str, preferencias: str, llm: ChatGoogleGenerativeAI) -> list[str]:
    """Decide qué buscar en el corpus: una consulta por tecnología o tema relevante."""
    # Copia del modelo con poco razonamiento: with_structured_output descarta lo añadido con bind.
    llm_rapido = llm.model_copy(update={"reasoning_effort": RAZONAMIENTO_CHAT})
    cadena = CONSULTAS_RAG_PROMPT | llm_rapido.with_structured_output(ConsultasRAG)
    resultado = cadena.invoke({"prd": prd_markdown, "preferencias": preferencias,
                               "temas": temas_del_corpus()})
    consultas = list(dict.fromkeys(c.strip() for c in resultado.consultas if c.strip()))
    if not consultas:
        raise ValueError("No se han obtenido consultas para el corpus.")
    print(f"[rag] consultas: {consultas}", flush=True)
    return consultas


def generar_documento_tecnico(prd_markdown: str, preferencias: str, contexto: str,
                              llm: ChatGoogleGenerativeAI,
                              fuentes_permitidas: set[str] | None = None) -> DocumentoTecnico:
    """Genera el documento técnico validado y comprueba que solo cita fuentes recuperadas."""
    cadena = DOCUMENTO_TECNICO_PROMPT | llm.with_structured_output(DocumentoTecnico)
    inicio = perf_counter()
    documento = cadena.invoke({
        "prd": prd_markdown,
        "preferencias": preferencias or "No se han expresado preferencias técnicas.",
        "contexto": contexto or "No se ha recuperado contexto del corpus."})
    for fuente in documento.fuentes:
        fuente.fuente = normalizar_fuente(fuente.fuente)
    if fuentes_permitidas is not None:
        ajenas = [f.fuente for f in documento.fuentes if f.fuente not in fuentes_permitidas]
        if ajenas:
            raise FuenteNoRecuperada(f"Cita fuentes que no se han recuperado: {', '.join(ajenas)}")
    print(f"[tecnico] {perf_counter() - inicio:.1f} s | {len(documento.tecnologias)} tecnologías | "
          f"{len(documento.fuentes)} fuentes citadas", flush=True)
    return documento

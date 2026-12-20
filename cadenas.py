from time import perf_counter

from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from config import RAZONAMIENTO_CHAT
from esquemas import PRD
from prompts import CONVERSACION_PRODUCTO_PROMPT, CONVERSACION_TECNICA_PROMPT, PRD_PROMPT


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


def generar_documento_tecnico(prd_markdown: str, preferencias: str, contexto: str, llm):
    pass

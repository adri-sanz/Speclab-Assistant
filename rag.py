"""Recuperación de documentación técnica desde ChromaDB."""
import chromadb
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_google_genai import GoogleGenerativeAIEmbeddings

from config import CHROMA_DB_PATH, COLLECTION_NAME, EMBEDDING_MODEL


class BaseDocumentalNoDisponible(Exception):
    """La colección de ChromaDB no existe o está vacía."""


def crear_embeddings(api_key: str) -> GoogleGenerativeAIEmbeddings:
    """Modelo de embeddings común al indexador y a la recuperación."""
    return GoogleGenerativeAIEmbeddings(model=EMBEDDING_MODEL, google_api_key=api_key)


def abrir_cliente() -> chromadb.ClientAPI:
    """Comprueba que la colección indexada existe y devuelve el cliente de ChromaDB."""
    aviso = "No hay base documental. Ejecuta antes «python indexador.py»."
    if not CHROMA_DB_PATH.exists():
        raise BaseDocumentalNoDisponible(aviso)
    cliente = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
    try:
        coleccion = cliente.get_collection(COLLECTION_NAME)
    except Exception as error:
        raise BaseDocumentalNoDisponible(aviso) from error
    if coleccion.count() == 0:
        raise BaseDocumentalNoDisponible("La base documental está vacía. Vuelve a ejecutar el indexador.")
    return cliente


def abrir_base(api_key: str) -> Chroma:
    """Colección de LangChain lista para buscar con el mismo modelo de embeddings."""
    return Chroma(client=abrir_cliente(), collection_name=COLLECTION_NAME,
                  embedding_function=crear_embeddings(api_key))


def buscar(base: Chroma, consulta: str, k: int) -> list[Document]:
    """Devuelve los k documentos más cercanos, anotando la distancia y la consulta."""
    documentos = []
    for documento, distancia in base.similarity_search_with_score(consulta, k=k):
        # Distancia coseno: 0 es idéntico; cuanto menor, más parecido.
        documento.metadata["distancia"] = round(float(distancia), 4)
        documento.metadata["consulta"] = consulta
        documentos.append(documento)
    return documentos


def recuperar_documentos(consulta: str, api_key: str, k: int) -> list[Document]:
    """Devuelve los k documentos más cercanos a la consulta, con su fuente y su distancia."""
    return buscar(abrir_base(api_key), consulta, k)


def recuperar_contexto(consultas: list[str], api_key: str, k: int, maximo: int) -> list[Document]:
    """Lanza una búsqueda por consulta y reúne los documentos sin repetir fuentes.

    Si una ficha aparece en varias búsquedas, se conserva la de menor distancia. El
    resultado se ordena de más a menos parecido y se limita a `maximo` documentos.
    """
    base = abrir_base(api_key)
    mejores: dict[str, Document] = {}
    for consulta in consultas:
        for documento in buscar(base, consulta, k):
            fuente = documento.metadata["fuente"]
            if fuente not in mejores or documento.metadata["distancia"] < mejores[fuente].metadata["distancia"]:
                mejores[fuente] = documento
    return sorted(mejores.values(), key=lambda documento: documento.metadata["distancia"])[:maximo]


def formatear_contexto(documentos: list[Document]) -> str:
    """Texto que recibe el modelo: cada ficha precedida de su fuente para poder citarla."""
    return "\n\n".join(f"[Fuente: {documento.metadata['fuente']}]\n{documento.page_content}"
                        for documento in documentos)

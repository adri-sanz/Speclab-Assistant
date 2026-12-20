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


def recuperar_documentos(consulta: str, api_key: str, k: int) -> list[Document]:
    """Devuelve los k documentos más cercanos a la consulta, con su fuente y su distancia."""
    base = Chroma(client=abrir_cliente(), collection_name=COLLECTION_NAME,
                  embedding_function=crear_embeddings(api_key))
    documentos = []
    for documento, distancia in base.similarity_search_with_score(consulta, k=k):
        # Distancia coseno: 0 es idéntico; cuanto menor, más parecido.
        documento.metadata["distancia"] = round(float(distancia), 4)
        documentos.append(documento)
    return documentos

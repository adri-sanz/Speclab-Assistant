"""Carga cada Markdown con Unstructured y lo indexa como un documento en ChromaDB."""
import os
import time
import warnings
from getpass import getpass

os.environ.setdefault("UNSTRUCTURED_DISABLE_NOTICE", "1")
# Aviso de que langchain-community dejará de mantenerse: la plantilla lo usa y funciona.
warnings.filterwarnings("ignore", category=DeprecationWarning, module="langchain_community")
warnings.filterwarnings("ignore", message=".*langchain-community.*")

import chromadb
from langchain_community.document_loaders import UnstructuredMarkdownLoader

from config import BATCH_SIZE, CHROMA_DB_PATH, COLLECTION_NAME, CORPUS_PATH
from rag import crear_embeddings

ESPERA_CUOTA = 60  # Segundos de pausa si se agota la cuota por minuto.
INTENTOS_LOTE = 3


def calcular_embeddings(embeddings, textos: list[str]) -> list[list[float]]:
    """Calcula los vectores por lotes y espera si el proveedor limita la cuota."""
    vectores = []
    for inicio in range(0, len(textos), BATCH_SIZE):
        lote = textos[inicio:inicio + BATCH_SIZE]
        for intento in range(1, INTENTOS_LOTE + 1):
            try:
                vectores += embeddings.embed_documents(lote, batch_size=BATCH_SIZE)
                break
            except Exception as error:
                es_cuota = "RESOURCE_EXHAUSTED" in str(error) or "429" in str(error)
                if not es_cuota or intento == INTENTOS_LOTE:
                    raise
                print(f"   Cuota agotada; espero {ESPERA_CUOTA} s (intento {intento}/{INTENTOS_LOTE}).")
                time.sleep(ESPERA_CUOTA)
        print(f"   {len(vectores)}/{len(textos)} documentos con embedding")
    return vectores


def indexar() -> None:
    """Carga los Markdown, los indexa y muestra los registros almacenados."""
    # 1. Obtenemos la clave del proveedor.
    api_key = os.environ.get("GOOGLE_API_KEY", "").strip()
    if not api_key:
        api_key = getpass("Introduce tu API key de Google (entrada oculta): ").strip()
    if not api_key:
        raise ValueError("La API key no puede estar vacía. No se ha modificado la base.")

    # 2. Cargamos un documento por Markdown, sin fragmentación.
    archivos = sorted(archivo for archivo in CORPUS_PATH.rglob("*")
                      if archivo.is_file() and archivo.suffix.lower() == ".md")
    if not archivos:
        raise ValueError(f"No hay documentos Markdown en {CORPUS_PATH}")

    print(f"1/4 Cargando {len(archivos)} documentos...")
    documentos = []
    for archivo in archivos:
        documento = UnstructuredMarkdownLoader(str(archivo), mode="single").load()[0]
        fuente = archivo.relative_to(CORPUS_PATH).as_posix()  # p. ej. 02_backend/flask.md
        documento.metadata = {"fuente": fuente,
                              "area": archivo.parent.name,
                              "titulo": documento.page_content.split("\n", 1)[0].strip()}
        documentos.append(documento)

    # 3. Configuramos embeddings e indexamos en lotes.
    # Se calculan todos antes de tocar la base: si falla la API, el índice anterior sigue intacto.
    print(f"2/4 Calculando embeddings en lotes de {BATCH_SIZE}...")
    textos = [documento.page_content for documento in documentos]
    vectores = calcular_embeddings(crear_embeddings(api_key), textos)

    # Indexamos. Previamente borramos la colección en caso de que exista
    print("3/4 Guardando en ChromaDB...")
    cliente = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
    if COLLECTION_NAME in [coleccion.name for coleccion in cliente.list_collections()]:
        cliente.delete_collection(COLLECTION_NAME)
    coleccion = cliente.create_collection(COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    coleccion.add(ids=[documento.metadata["fuente"] for documento in documentos],
                  embeddings=vectores,
                  documents=textos,
                  metadatas=[documento.metadata for documento in documentos])

    # 4. Comprobamos y mostramos lo guardado en ChromaDB.
    guardado = coleccion.get(include=["metadatas", "documents"])
    print(f"4/4 Colección «{COLLECTION_NAME}» en {CHROMA_DB_PATH}: {coleccion.count()} documentos")
    for metadatos, texto in sorted(zip(guardado["metadatas"], guardado["documents"]),
                                   key=lambda par: par[0]["fuente"]):
        print(f"   {metadatos['fuente']:<85} {len(texto):>5} caracteres")
    if coleccion.count() != len(archivos):
        raise RuntimeError("El número de documentos guardados no coincide con los archivos.")


if __name__ == "__main__":
    try:
        indexar()
    except Exception as error:
        print(f"\nNo se ha completado la indexación: {type(error).__name__}: {error}")
        raise SystemExit(1)

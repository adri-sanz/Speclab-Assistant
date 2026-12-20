import sys
from pathlib import Path

if sys.platform == "win32":
    # Usa los certificados de Windows: algunos antivirus interceptan las conexiones HTTPS.
    import truststore
    truststore.inject_into_ssl()

DIRECTORIO = Path(__file__).resolve().parent
CORPUS_PATH = DIRECTORIO / "corpus"
CHROMA_DB_PATH = DIRECTORIO / "chroma_db"
COLLECTION_NAME = "speclab"
EMBEDDING_MODEL = "gemini-embedding-001"
MODELOS = ["gemini-flash-latest", "gemini-3.1-flash-lite", "gemini-pro-latest"]
TEMPERATURE = 0.2
RAZONAMIENTO_CHAT = "low"  # Las preguntas del chat no necesitan un razonamiento largo.
MODEL_TIMEOUT = None  # Segundos por intento; None espera sin límite.
MAX_INTENTOS = 2  # Incluye la primera llamada.
SEARCH_K = 3  # Documentos recuperados por cada búsqueda.
MAX_CONSULTAS_RAG = 6  # Búsquedas como máximo para el documento técnico.
MAX_DOCUMENTOS_CONTEXTO = 12  # Fichas distintas que se pasan al modelo como máximo.
BATCH_SIZE = 16

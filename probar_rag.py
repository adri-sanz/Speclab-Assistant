"""Comprueba la recuperación: muestra qué documentos devuelve ChromaDB para varias consultas.

Uso: python probar_rag.py ["consulta propia"]
"""
import os
import sys
from getpass import getpass

import config  # Prepara los certificados antes de conectar con Google.
from rag import BaseDocumentalNoDisponible, recuperar_documentos

CONSULTAS = [
    "Flask y PostgreSQL",
    "React, Node.js y PostgreSQL",
    "autenticación con JWT y cookies seguras",
    "despliegue con Docker",
    "chat en tiempo real con WebSockets",
]

api_key = os.environ.get("GOOGLE_API_KEY", "").strip() or getpass("API key de Google (oculta): ").strip()
consultas = sys.argv[1:] or CONSULTAS
try:
    for consulta in consultas:
        print(f"\n«{consulta}»")
        for posicion, documento in enumerate(recuperar_documentos(consulta, api_key, config.SEARCH_K), 1):
            print(f"  {posicion}. {documento.metadata['fuente']:<80} distancia {documento.metadata['distancia']}")
except BaseDocumentalNoDisponible as error:
    sys.exit(str(error))

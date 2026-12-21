# SpecLab — Asistente para definir productos de software

SpecLab es un asistente conversacional que transforma una idea inicial, posiblemente vaga, en dos documentos:

- **PRD** (documento de requisitos del producto): introducción, objetivos, casos de uso e historias de usuario con criterios de aceptación.
- **Documento técnico**: tecnologías propuestas, su función y justificación, organización de componentes, reglas de desarrollo, fuentes consultadas y decisiones pendientes.

Ambos documentos se muestran en la aplicación y se descargan en Markdown. Como ampliación, las historias de usuario se exportan a un CSV preparado para importarlo en Jira.

**Aplicación desplegada:** (https://speclab-assistant-plna.streamlit.app/)

Tecnologías: Python, Streamlit, LangChain, Pydantic, ChromaDB y Google Gemini. No se usan agentes ni LangGraph: el código de Python decide en cada momento qué cadena se ejecuta.

---

## Índice

1. [Funcionamiento](#funcionamiento)
2. [Instalación y ejecución local](#instalación-y-ejecución-local)
3. [Despliegue en Streamlit Community Cloud](#despliegue-en-streamlit-community-cloud)
4. [Exportación a Jira](#exportación-a-jira)
5. [Estructura del repositorio](#estructura-del-repositorio)
6. [Configuración](#configuración)
7. [Errores contemplados](#errores-contemplados)
8. [Ejemplo de resultados](#ejemplo-de-resultados)

---

## Funcionamiento

### Flujo

```mermaid
flowchart TD
    A[Usuario describe su idea] --> B[Chat · fase de producto<br/>una pregunta cada vez]
    B -->|botón Generar PRD| C[Cadena PRD<br/>salida estructurada + Pydantic]
    C --> D[PRD.md]
    C --> E[Chat · fase técnica<br/>preferencias y restricciones]
    E -->|botón Generar documento técnico| F[Cadena de consultas<br/>decide qué buscar]
    F --> G[(ChromaDB<br/>46 fichas del corpus)]
    G -->|fichas con su fuente| H[Cadena documento técnico<br/>salida estructurada + Pydantic]
    H --> I[docu_tech.md + fuentes recuperadas]
    D -->|botón Generar CSV| J[historias_usuario.csv]
```

1. **Definición del producto.** La persona usuaria describe la aplicación que quiere crear. El asistente formula una sola pregunta cada vez para aclarar usuarios, objetivos, funcionalidades y restricciones, sin repetir lo ya respondido.
2. **PRD.** Al pulsar «Generar PRD», toda la conversación se envía a una cadena que devuelve un objeto `PRD` validado. Se convierte a Markdown sin volver a llamar al modelo.
3. **Decisiones técnicas.** Tras el PRD, el chat pasa a la fase técnica y recoge preferencias y restricciones: lenguajes, frameworks, base de datos, despliegue, etc.
4. **Documento técnico.** Al pulsar «Generar documento técnico»:
   1. una cadena propone de 1 a 6 búsquedas cortas, una por tecnología o tema, a partir del PRD, de la conversación técnica y de la lista de fichas del corpus;
   2. cada búsqueda recupera K fichas de ChromaDB; se eliminan las repetidas y se pasan al modelo como máximo 12, cada una etiquetada con su fuente;
   3. la cadena del documento técnico genera un objeto `DocumentoTecnico` validado. Si cita una fuente que no se ha recuperado, el resultado se rechaza.
5. **Exportación.** Los documentos se descargan en Markdown y las historias, en CSV para Jira.

### Cadenas de LangChain (`cadenas.py`)

| Cadena | Prompt | Salida | ¿Consulta el RAG? |
|---|---|---|---|
| `responder_conversacion` | `CONVERSACION_PRODUCTO_PROMPT` o `CONVERSACION_TECNICA_PROMPT`, según la fase | Texto | No |
| `generar_prd` | `PRD_PROMPT` | `PRD` (Pydantic) | No |
| `planificar_consultas` | `CONSULTAS_RAG_PROMPT` | `ConsultasRAG` (Pydantic) | Prepara las búsquedas |
| `generar_documento_tecnico` | `DOCUMENTO_TECNICO_PROMPT` | `DocumentoTecnico` (Pydantic) | Recibe el contexto recuperado |

El chat y la cadena de consultas usan un nivel de razonamiento bajo de Gemini para responder antes; las cadenas de los documentos usan el nivel por defecto.

### Historial y estado

- La conversación se guarda en `st.session_state` como una lista de mensajes con rol, contenido y fase. En cada llamada se convierte en mensajes de LangChain (`HumanMessage` y `AIMessage`) y se pasa al prompt mediante `MessagesPlaceholder`. Hay un único hilo por sesión.
- Un turno solo se guarda si el modelo responde. Si falla, el mensaje queda pendiente con un botón «Reintentar».
- El estado también conserva la fase, los documentos (objeto validado y Markdown), su número de versión, las fuentes recuperadas y las marcas de documento pendiente.

### Cuándo se consulta el RAG

**Solo al generar o regenerar el documento técnico.** La conversación, el PRD y el CSV no consultan el corpus. Las búsquedas y las fichas recuperadas se muestran en el panel «Fuentes recuperadas», con la distancia de cada ficha, la búsqueda que la encontró y si el documento la cita.

### Correcciones y versiones

- Para corregir el PRD, basta con indicarlo en el chat y volver a pulsar «Generar PRD». La versión aumenta y prevalece la última indicación.
- Si el PRD cambia o se añade una decisión técnica después de generar el documento técnico, este se marca como **pendiente de actualizar** y se muestra un aviso.
- Si se regenera el PRD, el CSV se rehace automáticamente.
- Las descargas usan siempre la última versión válida guardada, sin volver a generarla.

### Validación

- Las cadenas de documentos usan la salida estructurada de LangChain: Gemini recibe el esquema JSON del modelo Pydantic y la respuesta se valida al leerla.
- Además de los tipos, se comprueba que:
  - cada historia apunta a un caso de uso existente;
  - no hay identificadores repetidos y cada historia tiene criterios de aceptación;
  - cada tecnología tiene un estado `confirmada`, `propuesta` o `pendiente`, y no hay tecnologías repetidas;
  - el documento técnico solo cita fuentes recuperadas.
- Si una salida no es válida, se informa del problema y **se conserva la última versión válida**.

### Corpus e indexación

- `corpus/` contiene 46 fichas Markdown en diez áreas temáticas.
- `indexador.py` carga cada ficha con Unstructured **como un documento completo, sin fragmentarla**, tal como indica la plantilla de la práctica. Ninguna supera el límite de tokens del modelo de embeddings.
- Calcula los embeddings con `gemini-embedding-001` y los guarda en ChromaDB (`chroma_db/`, colección `speclab`, distancia coseno).
- Cada registro conserva su procedencia en los metadatos: `fuente` (por ejemplo, `02_backend/flask.md`), `area` y `titulo`.
- Los embeddings se calculan antes de borrar la colección anterior: si la API falla, el índice existente no se modifica.

---

## Instalación y ejecución local

### Requisitos

- Python 3.12 (probado con 3.12.4).
- Una API key de Google Gemini, que se obtiene gratis en [Google AI Studio](https://aistudio.google.com/apikey).

### Instalación

```powershell
git clone <url-del-repositorio>
cd Speclab-Assistant
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

### Indexación del corpus

El repositorio ya incluye el índice en `chroma_db/`, así que este paso solo es necesario si cambia el corpus:

```powershell
python indexador.py
```

El indexador usa la variable de entorno `GOOGLE_API_KEY` o, si no existe, pide la clave sin mostrarla. Al terminar, lista los 46 documentos guardados. En el nivel gratuito de Gemini puede pausar un minuto si se alcanza el límite por minuto.

Para comprobar la recuperación sin abrir la aplicación:

```powershell
python probar_rag.py
python probar_rag.py "Vue con FastAPI y MongoDB"
```

### Ejecución

```powershell
streamlit run app.py
```

La aplicación se abre en `http://localhost:8501`. La API key se introduce en la barra lateral: solo se usa durante la sesión y no se guarda.

### Uso

1. Introduce la API key en la barra lateral.
2. Describe la aplicación que quieres crear y responde a las preguntas.
3. Pulsa **Generar PRD**. Revísalo en «Documentos» y, si quieres corregir algo, dilo en el chat y regenéralo.
4. Responde a las preguntas técnicas o indica tus preferencias.
5. Pulsa **Generar documento técnico** y revisa las fuentes en el panel derecho.
6. Pulsa **Generar CSV de historias** si quieres exportarlas a Jira.
7. Descarga los archivos desde «Archivos generados».

> En Windows, si un antivirus inspecciona las conexiones HTTPS y aparece `CERTIFICATE_VERIFY_FAILED`, la aplicación ya usa los certificados del sistema mediante `truststore`. Para `git` y `pip` puede ser necesario configurarlos de la misma forma, por ejemplo con `git config http.sslBackend schannel`.

---

## Despliegue en Streamlit Community Cloud

1. Sube el repositorio a GitHub, incluida la carpeta `chroma_db/`. Ocupa unos 2,4 MB y evita indexar el corpus en el servidor.
2. Entra en [share.streamlit.io](https://share.streamlit.io) con la cuenta de GitHub y pulsa **Create app**.
3. Elige el repositorio, la rama `main` y el archivo principal `app.py`.
4. En **Advanced settings**, selecciona Python 3.12.
5. Pulsa **Deploy**.

No hay que configurar secretos: cada persona introduce su propia API key en la barra lateral, de modo que ninguna credencial se guarda en el repositorio ni en el servidor.

---

## Exportación a Jira

El botón «Generar CSV de historias» crea `historias_usuario.csv` a partir del PRD validado, sin llamar al modelo. Hay una fila por historia de usuario.

| Columna del CSV | Campo de Jira | Contenido |
|---|---|---|
| `Summary` | Resumen (*Summary*) | Identificador y título: `HU-01. Registro e inicio de sesión` |
| `Issue Type` | Tipo de incidencia (*Issue Type*) | `Story` |
| `Description` | Descripción (*Description*) | Enunciado «Como…, quiero…, para…», caso de uso asociado (`Caso de uso: CU-01`) y criterios de aceptación |
| `Labels` | Etiquetas (*Labels*) | `speclab` |

- Las cabeceras coinciden con los nombres de los campos de Jira, así que el importador de CSV las asocia directamente.
- Jira asigna a cada incidencia su propia clave (`PROY-1`, `PROY-2`…). Por eso el identificador `HU-xx` se mantiene en el resumen y el caso de uso en la descripción: así se conserva la relación entre historias y casos de uso.
- El formato coincide con `Ejemplo_conversacion/historias_usuario.csv`: separador coma, campos de varias líneas entre comillas y codificación UTF-8.

**Importación:** en un proyecto de software de Jira Cloud, desde la lista de incidencias, se abre el menú «…» → **Importar incidencias desde CSV**, se sube el archivo y se confirma el mapeo de la tabla anterior.

---

## Estructura del repositorio

| Archivo o carpeta | Responsabilidad |
|---|---|
| `app.py` | Interfaz Streamlit, estado de la sesión y coordinación de las acciones. |
| `config.py` | Rutas, modelos y parámetros compartidos. |
| `esquemas.py` | Modelos Pydantic: `PRD`, `DocumentoTecnico` y `ConsultasRAG`, con sus validaciones. |
| `prompts.py` | Plantillas de las cadenas. |
| `cadenas.py` | Conversación y generación estructurada de documentos y búsquedas. |
| `rag.py` | Apertura de ChromaDB, búsqueda y formato del contexto recuperado. |
| `indexador.py` | Carga, embeddings e indexación del corpus, separados de la interfaz. |
| `probar_rag.py` | Comprobación de la recuperación desde la terminal. |
| `exportadores.py` | Conversión a Markdown y a CSV sin llamar al modelo. |
| `.streamlit/config.toml` | Tema visual de la interfaz (colores, bordes y barra lateral). |
| `corpus/` | 46 fichas técnicas de referencia. |
| `chroma_db/` | Índice vectorial generado por `indexador.py`. |
| `plantillas/` | Plantillas de especificación, plan y tareas, incluidas en la plantilla de la práctica. |
| `Ejemplo_conversacion/` | Conversación y documentos de ejemplo incluidos en la plantilla. |
| `ejemplos/` | Documentos generados con esta aplicación. |

---

## Configuración

Parámetros de `config.py`:

| Parámetro | Valor | Uso |
|---|---|---|
| `MODELOS` | `gemini-flash-latest`, `gemini-3.1-flash-lite`, `gemini-pro-latest` | Modelos seleccionables en la barra lateral. |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | Modelo de embeddings para indexar y buscar. |
| `TEMPERATURE` | `0.2` | Temperatura inicial, modificable en la barra lateral. |
| `SEARCH_K` | `3` | Fichas recuperadas por cada búsqueda, modificable en la barra lateral. |
| `MAX_CONSULTAS_RAG` | `6` | Búsquedas máximas por documento técnico. |
| `MAX_DOCUMENTOS_CONTEXTO` | `12` | Fichas distintas máximas que recibe el modelo. |
| `RAZONAMIENTO_CHAT` | `low` | Nivel de razonamiento del chat y del planificador de búsquedas. |
| `MODEL_TIMEOUT` / `MAX_INTENTOS` | `None` / `2` | Espera máxima por intento y número de intentos. |
| `BATCH_SIZE` | `16` | Documentos por lote al calcular embeddings. |

---

## Errores contemplados

| Situación | Comportamiento |
|---|---|
| Sin API key | El chat y los botones que usan el modelo quedan desactivados, con un aviso. |
| API key no válida | Mensaje específico; no se pierde nada. |
| Cuota agotada, servicio saturado o tiempo de espera | Mensaje específico; el mensaje del chat se puede reintentar. |
| Salida que no cumple el esquema | Aviso y se conserva la última versión válida del documento. |
| Fuente citada que no se ha recuperado | Se rechaza el documento técnico y se conserva la versión anterior. |
| No existe la base documental | Indica que hay que ejecutar `python indexador.py`. |
| Fallo durante la indexación | El índice anterior queda intacto. |

El detalle técnico de cada error se registra en la terminal, junto con la duración y el uso de tokens de cada llamada.

---

## Ejemplo de resultados

La carpeta `ejemplos/compartiendoapuntes/` contiene los documentos generados con la aplicación para una plataforma de apuntes compartidos:

- `PRD.md`
- `docu_tech.md`
- `historias_usuario.csv`

En ese ejemplo, el documento técnico distingue lo confirmado de lo propuesto y lo pendiente, y señala que el corpus no tiene fichas de SQL Server, Stripe ni PayPal en lugar de atribuirle esa información.

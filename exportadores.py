"""Exportaciones deterministas desde datos validados: no requieren un LLM."""
import csv
import io

from esquemas import PRD, DocumentoTecnico


def _celda(texto: str) -> str:
    """Prepara un texto para una celda de tabla Markdown."""
    return " ".join(texto.split()).replace("|", "\\|")


def prd_a_markdown(prd: PRD) -> str:
    """Convierte un PRD validado en el Markdown que se muestra y se descarga."""
    lineas = ["# PRD", "", "## 1. Introducción", "", prd.introduccion.strip(), "",
              "## 2. Objetivos de la aplicación", ""]
    lineas += [f"- {objetivo.strip()}" for objetivo in prd.objetivos]
    lineas += ["", "## 3. Casos de uso", "",
               "| Identificador | Nombre | Actor | Descripción |", "|---|---|---|---|"]
    lineas += [f"| {_celda(c.identificador)} | {_celda(c.nombre)} | {_celda(c.actor)} | "
               f"{_celda(c.descripcion)} |" for c in prd.casos_uso]
    lineas += ["", "## 4. Historias de usuario"]
    for historia in prd.historias_usuario:
        lineas += ["", f"### {historia.identificador}. {historia.titulo.strip()}", "",
                   f"**Caso de uso asociado:** {historia.caso_uso_asociado}.", "",
                   historia.enunciado.strip(), "", "**Criterios de aceptación**", ""]
        lineas += [f"- {criterio.strip()}" for criterio in historia.criterios_aceptacion]
    return "\n".join(lineas) + "\n"


def documento_tecnico_a_markdown(documento: DocumentoTecnico) -> str:
    """Convierte un documento técnico validado en Markdown, con el formato del ejemplo."""
    lineas = ["# Documento técnico", "", "## 1. Contexto y restricciones", "",
              documento.contexto_restricciones.strip(), "", "## 2. Tecnologías seleccionadas"]
    for tecnologia in documento.tecnologias:
        lineas += ["", f"### {tecnologia.nombre.strip()}", "",
                   f"**Estado:** {tecnologia.estado}.", "",
                   f"**Función:** {tecnologia.funcion.strip()}", "",
                   f"**Justificación:** {tecnologia.justificacion.strip()}"]
    lineas += ["", "## 3. Organización e integración de componentes", "",
               documento.organizacion_integracion.strip(), "", "## 4. Reglas de desarrollo", ""]
    lineas += [f"- {regla.strip()}" for regla in documento.reglas_desarrollo]
    lineas += ["", "## 5. Fuentes y decisiones pendientes", ""]
    if documento.fuentes:
        lineas += [f"- **{fuente.fuente}:** {fuente.uso.strip()}" for fuente in documento.fuentes]
    else:
        lineas.append("- No se ha utilizado información del corpus.")
    lineas += ["", "**Decisiones pendientes**", ""]
    lineas += [f"- {decision.strip()}" for decision in documento.decisiones_pendientes] or ["- Ninguna."]
    return "\n".join(lineas) + "\n"


def historias_a_csv(prd: PRD) -> str:
    """Historias de usuario del PRD en CSV para el importador de Jira: una fila por historia.

    Columnas: Summary (identificador y título), Issue Type (Story), Description (enunciado,
    caso de uso asociado y criterios de aceptación) y Labels (speclab).
    """
    salida = io.StringIO()
    # Separador «,» y comillas solo si hacen falta. Filas con \n, como el ejemplo de la plantilla.
    escritor = csv.writer(salida, lineterminator="\n")
    escritor.writerow(["Summary", "Issue Type", "Description", "Labels"])
    for historia in prd.historias_usuario:
        descripcion = "\n".join([
            historia.enunciado.strip(), "",
            f"Caso de uso: {historia.caso_uso_asociado}", "",
            "Criterios de aceptación:",
            *[f"- {criterio.strip()}" for criterio in historia.criterios_aceptacion]])
        escritor.writerow([f"{historia.identificador}. {historia.titulo.strip()}", "Story",
                           descripcion, "speclab"])
    return salida.getvalue()

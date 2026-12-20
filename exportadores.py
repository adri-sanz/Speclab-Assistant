"""Exportaciones deterministas desde datos validados: no requieren un LLM."""
from esquemas import PRD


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


def documento_tecnico_a_markdown(documento) -> str:
    pass


def historias_a_csv(prd) -> str:
    pass

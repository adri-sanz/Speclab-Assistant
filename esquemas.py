"""Estructuras de los dos documentos que genera SpecLab.

Las clases internas describen sus elementos. Los campos son obligatorios;
Pydantic comprueba los tipos, pero no la corrección del contenido generado.
"""
from pydantic import BaseModel, model_validator


class PRD(BaseModel):
    """Documento de requisitos del producto."""

    class CasoUso(BaseModel):
        identificador: str
        nombre: str
        actor: str
        descripcion: str

    class HistoriaUsuario(BaseModel):
        identificador: str
        titulo: str
        caso_uso_asociado: str
        enunciado: str
        criterios_aceptacion: list[str]

    introduccion: str
    objetivos: list[str]
    casos_uso: list[CasoUso]
    historias_usuario: list[HistoriaUsuario]

    @model_validator(mode="after")
    def comprobar_relaciones(self) -> "PRD":
        """Rechaza un PRD vacío, con identificadores repetidos o con historias huérfanas."""
        if not self.objetivos or not self.casos_uso or not self.historias_usuario:
            raise ValueError("El PRD necesita objetivos, casos de uso e historias de usuario.")
        ids_casos = [caso.identificador for caso in self.casos_uso]
        ids_historias = [historia.identificador for historia in self.historias_usuario]
        if len(set(ids_casos)) != len(ids_casos) or len(set(ids_historias)) != len(ids_historias):
            raise ValueError("Hay identificadores repetidos en casos de uso o historias.")
        for historia in self.historias_usuario:
            if historia.caso_uso_asociado not in ids_casos:
                raise ValueError(f"{historia.identificador} apunta a un caso de uso inexistente: "
                                 f"{historia.caso_uso_asociado}.")
            if not historia.criterios_aceptacion:
                raise ValueError(f"{historia.identificador} no tiene criterios de aceptación.")
        return self


class DocumentoTecnico(BaseModel):
    """Tecnologías y criterios de desarrollo propuestos para el producto."""

    class TecnologiaSeleccionada(BaseModel):
        nombre: str
        funcion: str
        justificacion: str
        estado: str

    class FuenteTecnica(BaseModel):
        fuente: str
        uso: str

    contexto_restricciones: str
    tecnologias: list[TecnologiaSeleccionada]
    organizacion_integracion: str
    reglas_desarrollo: list[str]
    fuentes: list[FuenteTecnica]
    decisiones_pendientes: list[str]

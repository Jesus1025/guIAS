"""Contrato de contenido entre el LLM (DeepSeek) y el renderizador.

Principio del proyecto: el LLM produce SOLO contenido pedagógico estructurado
(estos modelos), nunca HTML. Las plantillas Jinja2 convierten estos modelos en
el HTML gamma exacto. Validar aquí (Pydantic) garantiza que el render nunca reciba
basura: si el JSON del LLM no calza, se reintenta antes de tocar el HTML.

Todo el texto visible va idealmente en MAYÚSCULAS (estándar NEEP de la plantilla).
Cada palabra "clave" puede llevar un pictograma: se indica con su `arasaac`
(palabra de búsqueda en español); si es None, la palabra va sin pictograma.
"""
from __future__ import annotations

import math
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

# Tipos de actividad soportados (orden pedagógico del estándar "Sistemas Resumen").
TIPOS_ACTIVIDAD = (
    "idea_principal",     # LEER / OBSERVAR  — tarjetas con imagen + texto con pictogramas
    "palabras_clave",     # REPASAR          — conceptos en cajas de trazado
    "seleccion_multiple", # ENCERRAR         — preguntas con opciones a, b, c
    "verdadero_falso",    # ENCERRAR V o F   — afirmaciones con pictograma
    "unir",               # UNIR con línea   — dos columnas
    "completar",          # ESCRIBIR         — oraciones con espacios + banco de palabras
    "copiar",             # COPIAR           — oraciones en cajas de trazado
    "ticket_salida",      # opcional al final
)

VERBOS = ("LEER", "OBSERVAR", "ENCERRAR", "UNIR", "ESCRIBIR", "COPIAR", "REPASAR")


# ---------------------------------------------------------------------------
# Bloques básicos
# ---------------------------------------------------------------------------
class Token(BaseModel):
    """Una palabra (o grupo corto) de una frase, opcionalmente con pictograma."""
    text: str = Field(..., description="La palabra tal cual se muestra (en MAYÚSCULAS).")
    arasaac: Optional[str] = Field(
        None, description="Palabra clave en español para el pictograma ARASAAC de esta "
                          "palabra; null si la palabra NO lleva pictograma.")


class PalabraClave(BaseModel):
    palabra: str = Field(..., description="Concepto central, en MAYÚSCULAS.")
    arasaac: Optional[str] = Field(None, description="Palabra clave del pictograma.")


class BloqueIdea(BaseModel):
    """Tarjeta de contenido nuevo: imagen + una frase corta con pictogramas."""
    titulo: Optional[str] = None
    imagen_arasaac: Optional[str] = Field(
        None, description="Palabra clave del pictograma principal de la tarjeta.")
    frase: List[Token] = Field(default_factory=list)


class OpcionSeleccion(BaseModel):
    letra: str = Field(..., description="'a', 'b' o 'c'.")
    texto: str
    correcta: bool = Field(False, description="Solo para la pauta; NUNCA se marca en la hoja del alumno.")


class PreguntaSeleccion(BaseModel):
    enunciado: List[Token] = Field(..., description="La pregunta como lista de tokens (con o sin pictograma).")
    opciones: List[OpcionSeleccion]


class AfirmacionVF(BaseModel):
    texto: str = Field(..., description="Afirmación en MAYÚSCULAS.")
    arasaac: Optional[str] = Field(None, description="Pictograma representativo de la afirmación.")
    respuesta: bool = Field(..., description="True=verdadero, False=falso. Solo para la pauta.")


class ParUnir(BaseModel):
    """Par correcto. El render baraja la columna derecha; aquí van emparejados."""
    izquierda: str
    izquierda_arasaac: Optional[str] = None
    derecha: str


class OracionCompletar(BaseModel):
    antes: str = Field("", description="Texto antes del espacio en blanco.")
    respuesta: str = Field(..., description="Palabra que va en el espacio (va al banco y a la pauta).")
    despues: str = Field("", description="Texto después del espacio en blanco.")


# ---------------------------------------------------------------------------
# Actividad (modelo "ancho": cada tipo usa solo los campos que le tocan)
# ---------------------------------------------------------------------------
class Actividad(BaseModel):
    tipo: Literal[
        "idea_principal", "palabras_clave", "seleccion_multiple", "verdadero_falso",
        "unir", "completar", "copiar", "ticket_salida",
    ]
    titulo: str = Field(..., description="Título corto de la actividad (sin el número).")
    instruccion: str = Field(..., description="Instrucción para la estudiante, en MAYÚSCULAS.")
    verbo: str = Field(..., description="Verbo de acción: LEER, OBSERVAR, ENCERRAR, UNIR, ESCRIBIR, COPIAR o REPASAR.")
    puntaje: Optional[int] = Field(None, description="Puntaje de la actividad (solo en evaluaciones).")

    # Contenido según el tipo (todos opcionales):
    bloques: List[BloqueIdea] = Field(default_factory=list)         # idea_principal
    palabras: List[PalabraClave] = Field(default_factory=list)      # palabras_clave
    preguntas: List[PreguntaSeleccion] = Field(default_factory=list)  # seleccion_multiple
    afirmaciones: List[AfirmacionVF] = Field(default_factory=list)  # verdadero_falso
    pares: List[ParUnir] = Field(default_factory=list)              # unir
    oraciones: List[OracionCompletar] = Field(default_factory=list) # completar
    banco_palabras: List[PalabraClave] = Field(default_factory=list)  # completar (banco visible)
    texto_copiar: Optional[str] = None                              # copiar
    pregunta_ticket: List[Token] = Field(default_factory=list)      # ticket_salida


# ---------------------------------------------------------------------------
# Encabezado y documento (guía / evaluación)
# ---------------------------------------------------------------------------
class Encabezado(BaseModel):
    titulo: str = Field(..., description="Título del documento (ej: 'LA FOTOSÍNTESIS').")
    asignatura: str
    nivel: str = Field(..., description="Curso, ej: 'Sexto Básico'.")
    oa: Optional[str] = Field(None, description="Objetivo de Aprendizaje (texto). Opcional.")
    objetivo_clase: str = Field(
        ..., description="Frase corta dirigida a la estudiante (empieza en infinitivo), "
                         "en MAYÚSCULAS, para el recuadro de objetivo con cajas de trazado.")


class Documento(BaseModel):
    """Una guía o evaluación NEEP completa."""
    doc_type: Literal["guia", "evaluacion"]
    encabezado: Encabezado
    actividades: List[Actividad]
    puntaje_total: Optional[int] = None
    puntaje_aprobacion: Optional[int] = None

    @model_validator(mode="after")
    def _calcular_puntajes(self) -> "Documento":
        """En evaluaciones, recalcula el total como la suma real de las actividades
        y fija la aprobación al 60% (redondeado hacia arriba). Así el documento
        SIEMPRE suma bien aunque el LLM se equivoque en el total."""
        if self.doc_type == "evaluacion":
            suma = sum(a.puntaje or 0 for a in self.actividades if a.puntaje)
            if suma > 0:
                self.puntaje_total = suma
                self.puntaje_aprobacion = math.ceil(suma * 0.6)
        return self


# ---------------------------------------------------------------------------
# Planificación de clases (otro formato; HTML más sobrio)
# ---------------------------------------------------------------------------
class ClasePlan(BaseModel):
    numero: int
    titulo: Optional[str] = None
    duracion_min: Optional[int] = None
    objetivos: List[str] = Field(default_factory=list)
    inicio: str
    desarrollo: str
    cierre: str
    recursos: List[str] = Field(default_factory=list)
    evaluacion: Optional[str] = None


class Planificacion(BaseModel):
    doc_type: Literal["planificacion"] = "planificacion"
    titulo: str
    asignatura: str
    nivel: str
    docente: Optional[str] = None
    fecha: Optional[str] = None
    unidad: Optional[str] = None
    clases: List[ClasePlan]

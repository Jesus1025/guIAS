"""Marco curricular chileno (MINEDUC) para contextualizar al agente.

NO pretende ser la base completa de Objetivos de Aprendizaje (OA): eso requiere
los documentos oficiales por asignatura/nivel. Aquí entregamos las asignaturas y
niveles del sistema escolar chileno y una guía de comportamiento para el LLM, de
modo que alinee el contenido con la estructura curricular y NO invente códigos OA
falsos. La regla de oro: si no está seguro de un código OA exacto, describe el
objetivo en palabras y deja que el profesor lo confirme.
"""
from __future__ import annotations

# Niveles del sistema escolar chileno.
NIVELES = [
    "1° Básico", "2° Básico", "3° Básico", "4° Básico",
    "5° Básico", "6° Básico", "7° Básico", "8° Básico",
    "1° Medio", "2° Medio", "3° Medio", "4° Medio",
]

# Asignaturas más comunes del currículum nacional.
ASIGNATURAS = [
    "Lenguaje y Comunicación",
    "Matemática",
    "Ciencias Naturales",
    "Historia, Geografía y Ciencias Sociales",
    "Inglés",
    "Educación Física y Salud",
    "Artes Visuales",
    "Música",
    "Tecnología",
    "Orientación",
    "Religión",
]

# Texto que se inyecta en el system prompt del agente.
MARCO_PROMPT = """MARCO CURRICULAR (Chile, MINEDUC):
- El sistema escolar chileno va de 1° Básico a 4° Medio.
- Las planificaciones y guías se ordenan por Objetivos de Aprendizaje (OA),
  Habilidades y, según la asignatura, Ejes temáticos.
- Una clase típica se estructura en INICIO (motivación / activación de
  conocimientos previos), DESARROLLO (actividades centrales) y CIERRE
  (síntesis / metacognición / ticket de salida).
- La evaluación puede ser DIAGNÓSTICA, FORMATIVA o SUMATIVA.

REGLA SOBRE LOS OA: si no estás 100% seguro del código exacto de un OA
(ej. "OA 4"), describe el objetivo con tus palabras y NO inventes el código.
Es preferible un objetivo bien redactado sin código que un código equivocado.
El profesor revisará y ajustará los códigos."""

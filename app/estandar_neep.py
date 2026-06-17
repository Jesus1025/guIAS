"""El estándar NEEP convertido en instrucciones para DeepSeek.

Esto es la "inteligencia pedagógica" del sistema: encapsula el CLAUDE.md de
kit_neep como prompt para que el LLM genere el CONTENIDO (JSON de `esquemas.py`),
no el HTML. El formato lo pone después el renderizador Jinja2.

Las reglas vienen del estándar real de kit_neep (Colegio María Teresa Cancino):
guías y evaluaciones para estudiantes con necesidades educativas especiales,
pensadas para IMPRIMIR y resolver a mano.
"""
from __future__ import annotations

import json

from . import curriculo
from .models import Sample, School

# ---------------------------------------------------------------------------
# Principios NEEP (del CLAUDE.md de kit_neep)
# ---------------------------------------------------------------------------
PRINCIPIOS = """Eres un especialista en educación diferencial que crea material para
estudiantes con NECESIDADES EDUCATIVAS ESPECIALES (NEEP), incluido síndrome de Down.
El material se IMPRIME en papel y se resuelve A MANO en clase.

PRINCIPIOS IRRENUNCIABLES:
1. Lenguaje MUY simple, frases cortas y concretas. Una idea por frase.
2. TODO el texto visible va en MAYÚSCULAS.
3. Apoyo visual constante: las palabras CLAVE llevan un pictograma (campo "arasaac"
   con la palabra de búsqueda en español, simple y concreta: "corazón", "agua",
   "sol", "bacteria"). Las palabras de relleno (artículos, conexiones) van con
   "arasaac": null.
4. SOLO actividades que se resuelven con lápiz sobre papel: leer, observar, encerrar,
   unir con línea a mano, completar, escribir, copiar, trazar. PROHIBIDO cualquier
   cosa interactiva (arrastrar, clickear, contar tocando).
5. Contenido correcto y apropiado al nivel/curso indicado.
6. El objetivo de la clase va dirigido a la estudiante y empieza con un verbo en
   infinitivo (ej: "CONOCER LAS PARTES DE LA PLANTA")."""

# Secuencia estándar de actividades (de "Sistemas Resumen").
SECUENCIA = """SECUENCIA DE ACTIVIDADES (usa las que correspondan al tema, en este orden):
- idea_principal  (verbo LEER u OBSERVAR): 2-4 tarjetas, cada una con un pictograma
  (imagen_arasaac) y una frase corta en tokens explicando el contenido nuevo.
- palabras_clave  (verbo REPASAR): 3-6 conceptos centrales, cada uno con su pictograma.
- seleccion_multiple (verbo ENCERRAR): preguntas con 3 opciones (a, b, c). Marca la
  correcta con "correcta": true SOLO en el JSON (no se mostrará a la alumna).
- verdadero_falso (verbo ENCERRAR): afirmaciones con pictograma; incluye al menos una
  "trampa" pedagógica suave. Indica "respuesta": true/false.
- unir (verbo UNIR): pares concepto↔definición/ejemplo, emparejados correctamente
  (el sistema baraja la columna derecha para la alumna).
- completar (verbo ESCRIBIR): oraciones con un espacio (antes/respuesta/despues) y un
  banco_palabras con las respuestas (cada una con pictograma).
- copiar (verbo COPIAR): una oración clave corta para trazar (texto_copiar), sin tildes
  raras, en MAYÚSCULAS.
- ticket_salida (opcional): una pregunta breve final (pregunta_ticket en tokens)."""

REGLAS_EVALUACION = """REGLAS PARA EVALUACIONES (doc_type = "evaluacion"):
- Cada actividad lleva su "puntaje". NUNCA marques visualmente la correcta (el campo
  "correcta"/"respuesta" es solo pauta interna).
- Distribución típica para 30 pts: V/F 8 · Selección 6 · Unir 8 · Completar 6 · Copiar 2.
- Ajusta la cantidad de ítems para que los puntajes sumen el total pedido. El sistema
  recalcula el total y fija la aprobación al 60%."""


def _ejemplo_json() -> str:
    """Un ejemplo compacto y válido, como few-shot del formato JSON esperado."""
    ejemplo = {
        "doc_type": "evaluacion",
        "encabezado": {
            "titulo": "LOS MICROORGANISMOS",
            "asignatura": "Ciencias Naturales",
            "nivel": "Quinto Básico",
            "oa": "OA: Reconocer los microorganismos y cómo protegernos de ellos.",
            "objetivo_clase": "CONOCER LOS MICROORGANISMOS Y CÓMO CUIDARNOS",
        },
        "actividades": [
            {
                "tipo": "verdadero_falso",
                "titulo": "VERDADERO O FALSO",
                "instruccion": "ENCERRAR V SI ES VERDADERO O F SI ES FALSO.",
                "verbo": "ENCERRAR",
                "puntaje": 4,
                "afirmaciones": [
                    {"texto": "LOS MICROORGANISMOS SON MUY PEQUEÑOS.", "arasaac": "microbio", "respuesta": True},
                    {"texto": "TODOS LOS MICROORGANISMOS SON MALOS.", "arasaac": "bacteria", "respuesta": False},
                ],
            },
            {
                "tipo": "completar",
                "titulo": "COMPLETAR LA ORACIÓN",
                "instruccion": "ESCRIBIR LA PALABRA QUE FALTA.",
                "verbo": "ESCRIBIR",
                "puntaje": 2,
                "banco_palabras": [{"palabra": "MANOS", "arasaac": "manos"}],
                "oraciones": [
                    {"antes": "DEBO LAVAR MIS", "respuesta": "MANOS", "despues": "CON JABÓN."},
                ],
            },
        ],
    }
    return json.dumps(ejemplo, ensure_ascii=False, indent=2)


def _contexto_colegio(school: School) -> str:
    genero = (school.student_gender or "mixto").lower()
    if genero == "femenino":
        gram = ('IMPORTANTE: TODAS las estudiantes son NIÑAS. Usa SIEMPRE formas '
                'gramaticales femeninas ("la estudiante", "atenta", "preparada").')
    elif genero == "masculino":
        gram = "Todos los estudiantes son varones: usa formas masculinas."
    else:
        gram = "Curso mixto: usa lenguaje inclusivo neutro cuando sea posible."
    extra = f"\nEstándar propio del colegio:\n{school.style_notes.strip()}" if school.style_notes else ""
    depto = f" Departamento: {school.department}." if school.department else ""
    return f"Colegio: {school.name}.{depto}\n{gram}{extra}"


def _referencias_samples(samples: list[Sample] | None) -> str:
    """Bloque few-shot opcional: las notas de formato extraídas de los ejemplos que
    el colegio subió, para que la generación imite su tono y estructura. Vacío si no
    hay ejemplos con notas (no estorba el prompt)."""
    if not samples:
        return ""
    refs = []
    for s in samples:
        notas = (s.extracted_notes or "").strip()
        if notas:
            refs.append(f"— Ejemplo «{s.name}»:\n{notas[:1500]}")
    if not refs:
        return ""
    cuerpo = "\n\n".join(refs[:3])
    return ("\n\nREFERENCIAS DE FORMATO DEL COLEGIO (imita su tono y estructura, NO copies "
            f"su contenido literal):\n{cuerpo}")


def system_prompt_documento(school: School, doc_type: str,
                            samples: list[Sample] | None = None) -> str:
    """Prompt para generar una guía o evaluación (modelo Documento)."""
    tipo_txt = "EVALUACIÓN" if doc_type == "evaluacion" else "GUÍA"
    bloque_eval = ("\n\n" + REGLAS_EVALUACION) if doc_type == "evaluacion" else (
        '\n\nEs una GUÍA de aprendizaje (no evaluación): NO pongas "puntaje" en las '
        "actividades.")
    return f"""{PRINCIPIOS}

{_contexto_colegio(school)}

{curriculo.MARCO_PROMPT}

{SECUENCIA}{bloque_eval}{_referencias_samples(samples)}

TAREA: vas a generar una {tipo_txt} NEEP en formato JSON.
Responde ÚNICAMENTE con un objeto JSON válido (sin texto antes ni después, sin
```), que cumpla exactamente esta forma. Ejemplo de la forma esperada:

{_ejemplo_json()}

Reglas del JSON:
- "doc_type" debe ser "{doc_type}".
- Usa entre 4 y 7 actividades variadas de la secuencia.
- En los textos con pictogramas, divide la frase en "tokens": cada token es una
  palabra con su "arasaac" (o null). No pongas frases largas en un solo token.
- Pictogramas solo en palabras concretas y representables. Palabras abstractas o de
  relleno: "arasaac": null."""


def system_prompt_planificacion(school: School,
                                samples: list[Sample] | None = None) -> str:
    """Prompt para generar una planificación de clases (modelo Planificacion)."""
    return f"""Eres un asesor pedagógico chileno. Creas planificaciones de clases claras
y alineadas al currículum nacional (MINEDUC).

{_contexto_colegio(school)}

{curriculo.MARCO_PROMPT}

Cada clase se estructura en INICIO (motivación / activación), DESARROLLO (actividades
centrales) y CIERRE (síntesis / metacognición). Incluye objetivos, recursos y una
evaluación formativa breve.{_referencias_samples(samples)}

TAREA: genera una planificación en JSON. Responde SOLO con un objeto JSON válido
(sin texto adicional ni ```), con esta forma:
{{
  "doc_type": "planificacion",
  "titulo": "...", "asignatura": "...", "nivel": "...",
  "docente": "...", "fecha": "YYYY-MM-DD", "unidad": "...",
  "clases": [
    {{"numero": 1, "titulo": "...", "duracion_min": 90,
      "objetivos": ["..."], "inicio": "...", "desarrollo": "...",
      "cierre": "...", "recursos": ["..."], "evaluacion": "..."}}
  ]
}}
Si no estás seguro de un código OA exacto, descríbelo en palabras y NO inventes el código."""

"""Smoke test sin red ni DeepSeek: imports, prompts y render end-to-end.

Verifica que el cableado nuevo (currículo, samples few-shot, contexto del profe)
y el render Jinja2 funcionan. Construye los modelos a mano (no llama al LLM).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from types import SimpleNamespace

import app.main  # noqa: F401  (debe importar sin errores)
from app import estandar_neep, render
from app.esquemas import (Actividad, AfirmacionVF, BloqueIdea, Documento, Encabezado,
                          OracionCompletar, PalabraClave, Planificacion, ClasePlan,
                          OpcionSeleccion, ParUnir, PreguntaSeleccion, Token)
from app.services import validador
from app.services.colegios import extraer_notas_muestra
from app.templating import doc_type_label

fallos = []


def chk(cond: bool, msg: str) -> None:
    print(("  OK  " if cond else " FAIL ") + msg)
    if not cond:
        fallos.append(msg)


# --- Colegio y muestra de prueba (objetos ligeros, sin BD) ---
school = SimpleNamespace(id=1, name="Colegio Demo", assistant_name="Profe IA",
                         student_gender="femenino", department="Ciencias",
                         style_notes="Frases muy cortas.", logo_path=None)
muestra = SimpleNamespace(name="Guía modelo", extracted_notes="TÍTULO. ACTIVIDAD 1: LEER. PALABRAS CLAVE.")

print("\n[1] Prompts")
p_doc = estandar_neep.system_prompt_documento(school, "guia", [muestra])
chk("MARCO CURRICULAR" in p_doc, "el prompt de guía inyecta el currículo")
chk("REFERENCIAS DE FORMATO" in p_doc, "el prompt de guía inyecta las referencias del sample")
chk("femenin" in p_doc.lower(), "el prompt respeta el género del alumnado")
p_eval = estandar_neep.system_prompt_documento(school, "evaluacion")
chk("MARCO CURRICULAR" in p_eval and "json" in p_eval.lower(), "prompt de evaluación OK (currículo + json)")
p_plan = estandar_neep.system_prompt_planificacion(school, [muestra])
chk("MARCO CURRICULAR" in p_plan, "el prompt de planificación inyecta el currículo")

print("\n[2] Filtro doctype")
chk(doc_type_label("evaluacion") == "Evaluación", "doctype('evaluacion') -> 'Evaluación'")
chk(doc_type_label("guia") == "Guía", "doctype('guia') -> 'Guía'")

print("\n[3] Render de documento (evaluación)")
doc = Documento(
    doc_type="evaluacion",
    encabezado=Encabezado(titulo="LOS MICROORGANISMOS", asignatura="Ciencias",
                          nivel="Quinto Básico", oa=None,
                          objetivo_clase="CONOCER LOS MICROORGANISMOS"),
    actividades=[
        Actividad(tipo="idea_principal", titulo="LEER", instruccion="LEER CON ATENCIÓN.",
                  verbo="LEER", puntaje=2,
                  bloques=[BloqueIdea(titulo="MICROBIOS", imagen_arasaac="bacteria",
                                      frase=[Token(text="SON", arasaac=None),
                                             Token(text="PEQUEÑOS", arasaac="pequeño")])]),
        Actividad(tipo="verdadero_falso", titulo="V O F", instruccion="ENCERRAR V O F.",
                  verbo="ENCERRAR", puntaje=4,
                  afirmaciones=[AfirmacionVF(texto="SON PEQUEÑOS.", arasaac="microbio", respuesta=True),
                                AfirmacionVF(texto="TODOS SON MALOS.", arasaac="bacteria", respuesta=False)]),
        Actividad(tipo="seleccion_multiple", titulo="ELIGE", instruccion="ENCERRAR LA CORRECTA.",
                  verbo="ENCERRAR", puntaje=4,
                  preguntas=[PreguntaSeleccion(
                      enunciado=[Token(text="¿QUÉ", arasaac=None), Token(text="SON?", arasaac=None)],
                      opciones=[OpcionSeleccion(letra="a", texto="MICROBIOS", correcta=True),
                                OpcionSeleccion(letra="b", texto="ROCAS", correcta=False)])]),
        Actividad(tipo="unir", titulo="UNIR", instruccion="UNIR CON UNA LÍNEA.", verbo="UNIR", puntaje=4,
                  pares=[ParUnir(izquierda="VIRUS", izquierda_arasaac="virus", derecha="ENFERMA"),
                         ParUnir(izquierda="JABÓN", izquierda_arasaac="jabon", derecha="LIMPIA")]),
        Actividad(tipo="completar", titulo="COMPLETAR", instruccion="ESCRIBIR LA PALABRA.",
                  verbo="ESCRIBIR", puntaje=2,
                  banco_palabras=[PalabraClave(palabra="MANOS", arasaac="manos")],
                  oraciones=[OracionCompletar(antes="LAVO MIS", respuesta="MANOS", despues=".")]),
        Actividad(tipo="copiar", titulo="COPIAR", instruccion="COPIAR LA FRASE.", verbo="COPIAR",
                  puntaje=2, texto_copiar="ME LAVO LAS MANOS"),
    ],
)
html = render.render_documento(doc, logo_data_uri=None)
chk(len(html) > 2000, "el HTML de la evaluación se renderiza")
chk('data-arasaac="bacteria"' in html, "deja slots ARASAAC con placeholder")
chk("PUNTAJE" in html and "/ 18 PTS" in html, "puntaje total recalculado (2+4+4+4+2+2=18)")
chk(doc.puntaje_aprobacion == 11, "aprobación al 60% (ceil(18*0.6)=11)")

print("\n[4] Validador pedagógico")
avisos = validador.validar_documento(doc)
chk(avisos == [], "evaluación coherente: sin avisos (%r)" % avisos)

print("\n[5] Render de planificación")
plan = Planificacion(titulo="UNIDAD AGUA", asignatura="Ciencias", nivel="Sexto",
                     clases=[ClasePlan(numero=1, titulo="EL CICLO", duracion_min=90,
                                       objetivos=["RECONOCER EL CICLO DEL AGUA"],
                                       inicio="Lluvia de ideas.", desarrollo="Experimento.",
                                       cierre="Síntesis.", recursos=["Agua", "Vaso"],
                                       evaluacion="Ticket de salida.")])
html_p = render.render_planificacion(plan)
chk("UNIDAD AGUA" in html_p and "Clase 1" in html_p, "la planificación se renderiza")

print("\n[6] Extracción de notas de un ejemplo HTML")
import tempfile, os
tmp = os.path.join(tempfile.gettempdir(), "_muestra_smoke.html")
with open(tmp, "w", encoding="utf-8") as f:
    f.write("<html><head><style>p{color:red}</style></head><body><h1>GUÍA</h1>"
            "<p>ACTIVIDAD 1: LEER</p></body></html>")
notas = extraer_notas_muestra(tmp, "guia")
chk(notas is not None and "GUÍA" in notas and "color:red" not in notas,
    "extrae el texto visible y descarta <style> (%r)" % (notas,))
os.remove(tmp)

print("\n=== %s ===" % ("TODO OK" if not fallos else f"{len(fallos)} FALLOS: {fallos}"))
sys.exit(1 if fallos else 0)

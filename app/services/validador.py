"""Validaciones pedagógicas sobre el contenido (no sobre el HTML).

Pydantic ya garantiza la ESTRUCTURA; aquí van chequeos de SENTIDO, inspirados en
`kit_neep/validar_guia.py`: que las evaluaciones tengan puntajes y sumen, que haya
apoyo visual (pictogramas) y una cantidad razonable de actividades. Devuelve una
lista de avisos legibles (vacía = todo bien)."""
from __future__ import annotations

from ..esquemas import Documento


def validar_documento(doc: Documento) -> list[str]:
    avisos: list[str] = []

    if not doc.actividades:
        avisos.append("El documento no tiene actividades.")
        return avisos
    if len(doc.actividades) < 3:
        avisos.append("Tiene muy pocas actividades (menos de 3).")

    # Apoyo visual: debe haber pictogramas en alguna parte.
    def _tiene_picto(a) -> bool:
        return bool(
            any(t.arasaac for b in a.bloques for t in b.frase)
            or any(p.arasaac for p in a.palabras)
            or any(t.arasaac for q in a.preguntas for t in q.enunciado)
            or any(af.arasaac for af in a.afirmaciones)
            or any(par.izquierda_arasaac for par in a.pares)
            or any(p.arasaac for p in a.banco_palabras)
            or any(t.arasaac for t in a.pregunta_ticket)
        )

    if not any(_tiene_picto(a) for a in doc.actividades):
        avisos.append("No hay pictogramas en ninguna actividad (clave para NEEP).")

    if doc.doc_type == "evaluacion":
        if not doc.puntaje_total:
            avisos.append("La evaluación no tiene puntaje total.")
        sin_pts = [a.titulo for a in doc.actividades if not a.puntaje]
        if sin_pts:
            avisos.append("Actividades sin puntaje: " + ", ".join(sin_pts))
        suma = sum(a.puntaje or 0 for a in doc.actividades)
        if doc.puntaje_total and suma != doc.puntaje_total:
            avisos.append(f"Los puntajes suman {suma}, no {doc.puntaje_total}.")

    return avisos

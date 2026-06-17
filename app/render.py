"""Renderizado de los modelos de contenido a HTML gamma (Jinja2).

Entorno Jinja2 propio (separado de las páginas web) que carga las plantillas de
`templates/gamma/`. El LLM nunca escribe HTML: produce el contenido (esquemas.py)
y aquí se convierte en el HTML imprimible idéntico al estándar de kit_neep.
"""
from __future__ import annotations

import os
import re

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .esquemas import Documento, Planificacion

_BASE = os.path.dirname(os.path.dirname(__file__))
_env = Environment(
    loader=FileSystemLoader(os.path.join(_BASE, "templates")),
    autoescape=select_autoescape(["html", "j2"]),
)


def _slug(texto: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", (texto or "documento").strip().lower())
    return s.strip("_")[:50] or "documento"


def render_documento(doc: Documento, *, logo_data_uri: str | None = None) -> str:
    """Genera el HTML de una guía o evaluación NEEP."""
    titulo = doc.encabezado.titulo
    return _env.get_template("gamma/documento.html.j2").render(
        doc=doc,
        titulo=titulo,
        filename=f"{_slug(titulo)}.html",
        logo_data_uri=logo_data_uri,
    )


def render_planificacion(p: Planificacion) -> str:
    """Genera el HTML de una planificación de clases."""
    return _env.get_template("gamma/planificacion.html.j2").render(
        p=p, titulo=p.titulo, filename=f"{_slug(p.titulo)}.html",
    )

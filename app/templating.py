"""Jinja2 templates compartidos para las páginas web (panel del profesor)."""
from __future__ import annotations

import os

from fastapi.templating import Jinja2Templates

from .config import config

_BASE = os.path.dirname(os.path.dirname(__file__))
templates = Jinja2Templates(directory=os.path.join(_BASE, "templates"))
templates.env.globals["config"] = config


def doc_type_label(t: str) -> str:
    return {"guia": "Guía", "evaluacion": "Evaluación",
            "planificacion": "Planificación"}.get(t, t)


templates.env.filters["doctype"] = doc_type_label

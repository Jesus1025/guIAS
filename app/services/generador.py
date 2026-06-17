"""Orquestador de generación de documentos.

Junta todas las piezas: pide a DeepSeek el CONTENIDO en JSON (con el estándar NEEP),
lo valida con Pydantic (reintentando si falla), lo renderiza al HTML gamma, incrusta
los pictogramas, genera el PDF y guarda todo. Devuelve el GeneratedDoc.
"""
from __future__ import annotations

import json
import os
import re

from pydantic import ValidationError
from sqlalchemy.orm import Session

from ..config import config
from ..esquemas import Documento, Planificacion
from ..logger import get_logger
from ..models import GeneratedDoc, Sample, School, User
from .. import estandar_neep, render
from . import colegios, deepseek, imagenes, validador, whatsapp
from .deepseek import IAError

log = get_logger("generador")


def _media_dir(school_id: int) -> str:
    d = os.path.join(config.MEDIA_DIR, f"school_{school_id}")
    os.makedirs(d, exist_ok=True)
    return d


def _slug(texto: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", (texto or "documento").strip().lower())
    return s.strip("_")[:50] or "documento"


def _limpiar_json(s: str) -> str:
    s = (s or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```[a-zA-Z]*\n?", "", s)
        s = re.sub(r"```\s*$", "", s).strip()
    return s


def _logo_uri(school: School) -> str | None:
    if not school.logo_path or not os.path.exists(school.logo_path):
        return None
    import base64
    ext = os.path.splitext(school.logo_path)[1].lstrip(".").lower() or "png"
    mime = "image/jpeg" if ext in ("jpg", "jpeg") else f"image/{ext}"
    with open(school.logo_path, "rb") as f:
        return f"data:{mime};base64,{base64.b64encode(f.read()).decode('ascii')}"


async def _pedir_contenido(school: School, doc_type: str, peticion: str,
                           samples: list[Sample] | None = None):
    """Pide el JSON a DeepSeek y lo valida; reintenta una vez con el error."""
    if doc_type == "planificacion":
        system = estandar_neep.system_prompt_planificacion(school, samples)
        Modelo = Planificacion
    else:
        system = estandar_neep.system_prompt_documento(school, doc_type, samples)
        Modelo = Documento

    messages = [{"role": "system", "content": system},
                {"role": "user", "content": peticion}]
    ultimo_error = ""
    for intento in range(2):
        msg = await deepseek.chat(messages, json_mode=True, max_tokens=4000, temperature=0.5)
        crudo = _limpiar_json(msg.get("content") or "")
        try:
            data = json.loads(crudo)
            return Modelo(**data)
        except (json.JSONDecodeError, ValidationError, TypeError) as e:
            ultimo_error = str(e)[:500]
            log.info("Contenido inválido (intento %s): %s", intento + 1, ultimo_error)
            messages.append({"role": "assistant", "content": crudo[:4000]})
            messages.append({"role": "user", "content":
                             f"Ese JSON tiene un error: {ultimo_error}. "
                             "Devuélvelo COMPLETO y corregido, solo el JSON."})
    raise IAError(f"No pude generar contenido válido: {ultimo_error}")


async def generar(db: Session, school: School, user: User, doc_type: str,
                  peticion: str) -> GeneratedDoc:
    """Genera un documento completo y lo deja listo (HTML + PDF) en GeneratedDoc."""
    gd = GeneratedDoc(school_id=school.id, user_id=user.id, doc_type=doc_type,
                      request_text=peticion, status="generating")
    db.add(gd)
    db.commit()

    try:
        samples = colegios.samples_de(db, school.id, doc_type)
        modelo = await _pedir_contenido(school, doc_type, peticion, samples)

        if doc_type == "planificacion":
            titulo = modelo.titulo
            html = render.render_planificacion(modelo)
        else:
            titulo = modelo.encabezado.titulo
            avisos = validador.validar_documento(modelo)
            if avisos:
                log.info("Avisos de validación: %s", "; ".join(avisos))
            html = render.render_documento(modelo, logo_data_uri=_logo_uri(school))
            html = await imagenes.incrustar(html)

        carpeta = _media_dir(school.id)
        base = f"{_slug(titulo)}_{gd.id}"
        html_path = os.path.join(carpeta, base + ".html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html)

        # PDF (best-effort: si el puente no está, queda el HTML).
        pdf_path = None
        pdf_bytes = await whatsapp.html_a_pdf(html)
        if pdf_bytes:
            pdf_path = os.path.join(carpeta, base + ".pdf")
            with open(pdf_path, "wb") as f:
                f.write(pdf_bytes)

        gd.title = titulo
        gd.content_json = modelo.model_dump_json()
        gd.html_path = html_path
        gd.pdf_path = pdf_path
        gd.status = "ready"
        db.commit()
        log.info("Documento %s listo: %s (pdf=%s)", gd.id, titulo, bool(pdf_path))
        return gd
    except (IAError, OSError) as e:
        gd.status = "error"
        gd.error = str(e)[:1000]
        db.commit()
        log.warning("Falló la generación %s: %s", gd.id, e)
        raise

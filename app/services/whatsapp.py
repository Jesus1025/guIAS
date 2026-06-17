"""Cliente del puente WhatsApp (Node, whatsapp-web.js).

La app Python le habla al puente por HTTP para: enviar texto, enviar un archivo
(PDF/HTML) y convertir HTML→PDF (el puente usa el Chromium de puppeteer, que ya
trae whatsapp-web.js, así el PDF sale idéntico a imprimir desde Chrome).
Todas las llamadas van firmadas con WHATSAPP_BRIDGE_TOKEN.
"""
from __future__ import annotations

import base64
import os

import httpx

from ..config import config
from ..logger import get_logger

log = get_logger("whatsapp")

_HEADERS = {"X-Bridge-Token": config.WHATSAPP_BRIDGE_TOKEN}


async def enviar_texto(phone: str, mensaje: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(f"{config.WHATSAPP_BRIDGE_URL}/send",
                                  headers=_HEADERS, json={"to": phone, "message": mensaje})
            r.raise_for_status()
            return True
    except httpx.HTTPError as e:
        log.warning("No pude enviar texto a %s: %s", phone, e)
        return False


async def enviar_archivo(phone: str, ruta: str, *, caption: str = "",
                         filename: str | None = None) -> bool:
    """Envía un archivo (PDF/HTML) por WhatsApp. Va como base64 al puente."""
    try:
        with open(ruta, "rb") as f:
            data = base64.b64encode(f.read()).decode("ascii")
        nombre = filename or os.path.basename(ruta)
        mime = "application/pdf" if nombre.lower().endswith(".pdf") else "text/html"
        async with httpx.AsyncClient(timeout=60) as client:
            r = await client.post(f"{config.WHATSAPP_BRIDGE_URL}/send-file", headers=_HEADERS,
                                  json={"to": phone, "filename": nombre, "mimetype": mime,
                                        "data": data, "caption": caption})
            r.raise_for_status()
            return True
    except (httpx.HTTPError, OSError) as e:
        log.warning("No pude enviar archivo a %s: %s", phone, e)
        return False


async def html_a_pdf(html: str) -> bytes | None:
    """Pide al puente convertir HTML→PDF (Chromium/puppeteer). Devuelve los bytes."""
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            r = await client.post(f"{config.WHATSAPP_BRIDGE_URL}/html-to-pdf",
                                  headers=_HEADERS, json={"html": html})
            r.raise_for_status()
            return r.content
    except httpx.HTTPError as e:
        log.warning("No pude generar PDF en el puente: %s", e)
        return None

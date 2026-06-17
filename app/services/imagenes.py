"""Incrustación de pictogramas en el HTML, server-side.

Recorre los slots que dejó el render (`<div class="picto-img|pic-frame"
data-arasaac="palabra">...`) y, por cada uno, busca el pictograma:
  1) ARASAAC oficial (api.arasaac.org) — pictogramas reales para NEE, gratis.
  2) Si no hay, Pollinations.ai (IA, modelo Flux) — respaldo.
La imagen se incrusta como data URI base64, de modo que el HTML y el PDF quedan
autocontenidos (se imprimen sin internet). Adapta `kit_neep/incrustar_arasaac.py`.
"""
from __future__ import annotations

import asyncio
import base64
import re

import httpx

from ..logger import get_logger

log = get_logger("imagenes")

ARASAAC_SEARCH = "https://api.arasaac.org/v1/pictograms/es/search/{kw}"
ARASAAC_IMG = "https://static.arasaac.org/pictograms/{pid}/{pid}_300.png"
POLLINATIONS = ("https://image.pollinations.ai/prompt/{p}"
                "?width=300&height=300&seed=1&model=flux&nologo=true")

# Captura la apertura de un slot con data-arasaac, seguida del placeholder ⏳.
_SLOT = re.compile(
    r'(<div[^>]*\b(?:picto-img|pic-frame)\b[^>]*data-arasaac="([^"]+)"[^>]*>)\s*'
    r'<div class="ld">⏳</div>'
)

_CACHE: dict[str, str | None] = {}  # keyword -> data URI (o None si no se encontró)


def _data_uri(content: bytes, content_type: str) -> str:
    mime = content_type.split(";")[0].strip() or "image/png"
    return f"data:{mime};base64,{base64.b64encode(content).decode('ascii')}"


async def _de_arasaac(client: httpx.AsyncClient, keyword: str) -> str | None:
    try:
        r = await client.get(ARASAAC_SEARCH.format(kw=keyword.strip().lower()), timeout=15)
        r.raise_for_status()
        datos = r.json()
        if not datos:
            return None
        pid = datos[0]["_id"]
        img = await client.get(ARASAAC_IMG.format(pid=pid), timeout=20)
        img.raise_for_status()
        return _data_uri(img.content, img.headers.get("content-type", "image/png"))
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
        log.info("ARASAAC sin resultado para '%s': %s", keyword, e)
        return None


async def _de_pollinations(client: httpx.AsyncClient, keyword: str) -> str | None:
    prompt = (f"ARASAAC pictogram, thick black outlines, flat colors, white "
              f"background, no text: {keyword}")
    from urllib.parse import quote
    try:
        r = await client.get(POLLINATIONS.format(p=quote(prompt)), timeout=45)
        r.raise_for_status()
        return _data_uri(r.content, r.headers.get("content-type", "image/jpeg"))
    except httpx.HTTPError as e:
        log.info("Pollinations falló para '%s': %s", keyword, e)
        return None


async def _resolver(client: httpx.AsyncClient, keyword: str, sem: asyncio.Semaphore) -> None:
    if keyword in _CACHE:
        return
    async with sem:
        uri = await _de_arasaac(client, keyword)
        if uri is None:
            uri = await _de_pollinations(client, keyword)
    _CACHE[keyword] = uri


async def incrustar(html: str) -> str:
    """Devuelve el HTML con los pictogramas incrustados en base64.

    Los slots que no se pudieron resolver quedan con su placeholder ⏳ (el panel
    del navegador permite generarlos/regenerarlos después)."""
    keywords = {m.group(2) for m in _SLOT.finditer(html)}
    if not keywords:
        return html

    sem = asyncio.Semaphore(6)
    async with httpx.AsyncClient(follow_redirects=True) as client:
        await asyncio.gather(*(_resolver(client, kw, sem) for kw in keywords))

    def _rep(m: re.Match) -> str:
        apertura, kw = m.group(1), m.group(2)
        uri = _CACHE.get(kw)
        if not uri:
            return m.group(0)  # se mantiene el placeholder
        img = (f'<img src="{uri}" alt="" style="width:100%;height:100%;'
               f'object-fit:cover;display:block;border-radius:inherit;">')
        return apertura + img

    ok = sum(1 for kw in keywords if _CACHE.get(kw))
    log.info("Pictogramas: %s/%s incrustados", ok, len(keywords))
    return _SLOT.sub(_rep, html)

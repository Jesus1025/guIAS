"""Cliente de la API de DeepSeek (compatible con OpenAI).

Compartido por el agente conversacional (ia.py) y el generador de documentos
(generador.py). Una sola función `chat()` que envía mensajes y devuelve el
`message` de la respuesta. Soporta function calling (tools) y JSON mode.
"""
from __future__ import annotations

import httpx

from ..config import config
from ..logger import get_logger

log = get_logger("deepseek")


class IAError(Exception):
    """La API de DeepSeek falló o respondió algo inusable."""


async def chat(messages: list[dict], *, tools: list[dict] | None = None,
               temperature: float = 0.4, max_tokens: int = 1500,
               json_mode: bool = False, timeout: float = 120.0) -> dict:
    """Una llamada a /chat/completions. Devuelve el `message` de la respuesta.

    - tools: definiciones de function calling (opcional).
    - json_mode: fuerza `response_format=json_object` (el prompt debe pedir JSON).
    """
    if not config.DEEPSEEK_ENABLED:
        raise IAError("DEEPSEEK_API_KEY no configurada")
    payload: dict = {
        "model": config.DEEPSEEK_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if tools:
        payload["tools"] = tools
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            r = await client.post(
                f"{config.DEEPSEEK_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {config.DEEPSEEK_API_KEY}"},
                json=payload,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]
    except (httpx.HTTPError, ValueError, KeyError, IndexError) as e:
        detalle = ""
        if isinstance(e, httpx.HTTPStatusError):
            detalle = f" [{e.response.status_code}] {e.response.text[:200]}"
        log.warning("Error DeepSeek: %s%s", e, detalle)
        raise IAError(f"{e}{detalle}") from e

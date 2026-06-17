"""Orquestador del asistente: conecta un mensaje del profesor con el agente IA.

Devuelve la respuesta y los documentos generados (para que el canal —WhatsApp o
chat web— los envíe). Sin DeepSeek configurado, avisa que el asistente no está
disponible (no hay generación posible sin IA)."""
from __future__ import annotations

import datetime as _dt

from sqlalchemy.orm import Session

from ..config import config
from ..logger import get_logger
from ..models import User
from . import ia
from .deepseek import IAError

log = get_logger("asistente")


async def responder(db: Session, user: User, message: str,
                    today: _dt.date | None = None) -> dict:
    """Procesa un mensaje. Devuelve {'reply': str, 'docs': [GeneratedDoc]}."""
    today = today or _dt.date.today()
    if not config.DEEPSEEK_ENABLED:
        return {"reply": "⚠️ El asistente no está configurado todavía (falta la API de "
                         "DeepSeek). Avísale al administrador.", "docs": []}

    clave = user.phone or f"user-{user.id}"
    historial = ia.memoria_de(clave)
    historial.append({"role": "user", "content": message})
    try:
        out = await ia.conversar(db, user.school, user, historial, today=today)
    except IAError as e:
        log.warning("Agente IA caído: %s", e)
        return {"reply": "😕 Tuve un problema con la IA. Inténtalo de nuevo en un momento.",
                "docs": []}

    ia.recordar(clave, "user", message)
    ia.recordar(clave, "assistant", out["reply"])
    return out

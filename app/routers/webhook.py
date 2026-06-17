"""Webhook que recibe los mensajes desde el puente Node (whatsapp-web.js).

El procesamiento (generar un documento) puede tardar, así que se hace en segundo
plano: se responde rápido al puente y luego se le envía al profesor —de forma
proactiva por el puente— el texto y los archivos (PDF + HTML)."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import config
from ..db import SessionLocal, get_db
from ..logger import get_logger
from ..models import GeneratedDoc, User, WaMessage
from ..services import asistente, colegios, whatsapp

log = get_logger("webhook")
router = APIRouter(prefix="/webhook", tags=["webhook"])


def verificar_token(x_bridge_token: str | None = Header(default=None)) -> None:
    if x_bridge_token != config.WHATSAPP_BRIDGE_TOKEN:
        raise HTTPException(status_code=403, detail="token inválido")


@router.post("/bridge", dependencies=[Depends(verificar_token)])
async def recibir(payload: dict, background: BackgroundTasks, db: Session = Depends(get_db)):
    telefono = (payload.get("from") or "").strip()
    mensaje = (payload.get("message") or "").strip()
    wa_id = payload.get("wa_message_id")
    if not telefono or not mensaje:
        return {"reply": None}

    # Idempotencia: si ya procesamos este id (reintento del puente), no repetir.
    if wa_id and db.scalar(select(WaMessage).where(WaMessage.wa_message_id == wa_id)):
        return {"reply": None}
    db.add(WaMessage(wa_message_id=wa_id, direction="in", phone=telefono, body=mensaje))
    db.commit()

    user = colegios.usuario_por_telefono(db, telefono)
    if not user or not user.is_active:
        log.info("Mensaje de número no autorizado: %s", telefono)
        return {"reply": "👋 Tu número no está registrado. Pídele al administrador que te "
                         "agregue a tu colegio en el panel."}

    log.info("← %s (%s): %s", user.name, telefono, mensaje)
    # Procesa en segundo plano y entrega por el puente (no bloquea esta respuesta).
    background.add_task(_procesar, telefono, user.id, mensaje)
    return {"reply": None}


async def _procesar(telefono: str, user_id: int, mensaje: str) -> None:
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            return
        out = await asistente.responder(db, user, mensaje)
        if out.get("reply"):
            await whatsapp.enviar_texto(telefono, out["reply"])
            db.add(WaMessage(direction="out", phone=telefono, body=out["reply"]))
            db.commit()
        for gd in out.get("docs", []):
            await _enviar_doc(telefono, gd)
        log.info("→ %s: %s (%s docs)", user.name, (out.get("reply") or "")[:50], len(out.get("docs", [])))
    except Exception as e:  # noqa: BLE001 — no dejar morir la tarea de fondo en silencio
        log.exception("Error procesando mensaje de %s: %s", telefono, e)
        await whatsapp.enviar_texto(telefono, "😕 Tuve un problema generando eso. Inténtalo de nuevo.")
    finally:
        db.close()


async def _enviar_doc(telefono: str, gd: GeneratedDoc) -> None:
    if gd.status != "ready":
        return
    if gd.pdf_path:
        await whatsapp.enviar_archivo(telefono, gd.pdf_path,
                                      caption=f"📄 {gd.title} — listo para imprimir")
    if gd.html_path:
        cap = ("✏️ Versión editable: ábrela en el navegador para ajustar imágenes o "
               "textos antes de imprimir.")
        await whatsapp.enviar_archivo(telefono, gd.html_path, caption=cap)


@router.post("/estado", dependencies=[Depends(verificar_token)])
async def estado(payload: dict):
    log.info("Estado del puente: conectado=%s", payload.get("conectado"))
    return {"ok": True}

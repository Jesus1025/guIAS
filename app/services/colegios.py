"""Lógica de negocio compartida: colegios y usuarios (profesores)."""
from __future__ import annotations

import os
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import GeneratedDoc, Sample, School, User


def normaliza_phone(raw: str | None) -> str | None:
    """Normaliza a E.164 sin '+': '56912345678'. None si no parece teléfono."""
    if not raw:
        return None
    digitos = re.sub(r"\D", "", raw)
    if not (10 <= len(digitos) <= 15):
        return None
    return digitos


def usuario_por_telefono(db: Session, phone: str) -> User | None:
    """Busca al profesor por teléfono. Tolera prefijos comparando los últimos 9 dígitos."""
    norm = normaliza_phone(phone)
    if not norm:
        return None
    u = db.scalars(select(User).where(User.phone == norm)).first()
    if u:
        return u
    cola = norm[-9:]
    for cand in db.scalars(select(User).where(User.phone.isnot(None))):
        if cand.phone and cand.phone[-9:] == cola:
            return cand
    return None


def usuario_por_email(db: Session, email: str) -> User | None:
    return db.scalars(select(User).where(User.email == email.lower().strip())).first()


def schools(db: Session) -> list[School]:
    return list(db.scalars(select(School).order_by(School.name)))


def docs_recientes(db: Session, school_id: int, limite: int = 30) -> list[GeneratedDoc]:
    return list(db.scalars(
        select(GeneratedDoc).where(GeneratedDoc.school_id == school_id)
        .order_by(GeneratedDoc.id.desc()).limit(limite)))


def samples_de(db: Session, school_id: int, doc_type: str, limite: int = 3) -> list[Sample]:
    """Ejemplos del colegio para ese tipo de documento (referencia de formato/few-shot)."""
    return list(db.scalars(
        select(Sample).where(Sample.school_id == school_id, Sample.doc_type == doc_type)
        .order_by(Sample.id.desc()).limit(limite)))


def extraer_notas_muestra(ruta: str, doc_type: str) -> str | None:
    """Resume el formato de un ejemplo subido, para el prompt few-shot.

    Lee el texto visible de archivos HTML/TXT/MD (justo lo que produce este sistema);
    para binarios (docx/pdf) deja una nota breve describiendo el ejemplo. Best-effort:
    si algo falla, devuelve None (la generación simplemente no usa este ejemplo)."""
    ext = os.path.splitext(ruta)[1].lower()
    if ext in (".html", ".htm", ".txt", ".md"):
        try:
            with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
                texto = f.read()
        except OSError:
            return None
        if ext in (".html", ".htm"):
            texto = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", texto)
            texto = re.sub(r"(?s)<[^>]+>", " ", texto)
            texto = re.sub(r"&[a-zA-Z#0-9]+;", " ", texto)
        texto = re.sub(r"\s+", " ", texto).strip()
        return texto[:1800] or None
    return f"Ejemplo de {doc_type} subido por el colegio (formato {ext or 'desconocido'})."

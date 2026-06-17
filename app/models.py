"""Modelos de datos (SQLAlchemy 2.0).

Diseño multi-colegio desde el día 1: casi todo cuelga de `school_id`, así
agregar otro colegio es crear un registro, no tocar código.

Dominio:
  School       → un colegio (tenant), con su estándar/estilo y configuración NEEP.
  User         → un profesor (o el dueño/admin del colegio).
  Sample       → un ejemplo (guía/prueba/planificación) que el colegio subió, usado
                 como referencia de formato (few-shot) para la generación.
  GeneratedDoc → cada documento generado (HTML + PDF), con su contenido cacheado.
  WaMessage    → log de WhatsApp; el id del puente da idempotencia.
"""
from __future__ import annotations

import datetime as _dt

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

# Tipos de documento que el sistema sabe generar.
DOC_TYPES = ("guia", "evaluacion", "planificacion")


def utcnow() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


class School(Base):
    """Colegio (tenant). Guarda la configuración que personaliza la generación:
    género del alumnado (clave para NEEP: "todas niñas" → lenguaje femenino),
    niveles que atiende, y `style_notes` (estándar propio del colegio, estilo
    CLAUDE.md, que se inyecta en el prompt del generador)."""
    __tablename__ = "schools"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    # Nombre con el que el asistente se presenta por WhatsApp (vacío = "Profe").
    assistant_name: Mapped[str | None] = mapped_column(String(60))
    # Género del alumnado: "femenino" | "masculino" | "mixto". En NEEP suele ser femenino.
    student_gender: Mapped[str] = mapped_column(String(12), default="mixto")
    # Departamento / asignatura principal (ej: "Ciencias"). Contexto para el prompt.
    department: Mapped[str | None] = mapped_column(String(120))
    # Logo del colegio (ruta a la imagen subida) para incrustar en el header.
    logo_path: Mapped[str | None] = mapped_column(String(500))
    # Estándar de estilo propio del colegio (texto libre, inyectado en el prompt).
    style_notes: Mapped[str | None] = mapped_column(Text)
    timezone: Mapped[str] = mapped_column(String(64), default="America/Santiago")
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)

    users: Mapped[list["User"]] = relationship(
        back_populates="school", cascade="all, delete-orphan")
    samples: Mapped[list["Sample"]] = relationship(
        back_populates="school", cascade="all, delete-orphan")


class User(Base):
    """Profesor. Se identifica por email (login Google) y por teléfono (WhatsApp)."""
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str | None] = mapped_column(String(190), unique=True)
    google_id: Mapped[str | None] = mapped_column(String(120), unique=True)
    # Número E.164 sin "+": ej 56912345678. Clave para identificar en WhatsApp.
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default="member")  # owner | member
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)  # allowlist
    # Contexto pedagógico para el prompt del agente (opcional).
    subject: Mapped[str | None] = mapped_column(String(80))   # asignatura principal
    grade: Mapped[str | None] = mapped_column(String(40))     # nivel/curso habitual
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)

    school: Mapped[School] = relationship(back_populates="users")


class PendingUser(Base):
    """Solicitud de acceso: alguien entró con Google pero el super admin aún no
    lo aprobó ni lo asignó a un colegio. Se borra al aprobar (pasa a `users`)."""
    __tablename__ = "pending_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(190), unique=True, nullable=False, index=True)
    google_id: Mapped[str | None] = mapped_column(String(120))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    # Colegio al que la persona pidió unirse (lo elige en /pendiente). El admin confirma.
    requested_school_id: Mapped[int | None] = mapped_column(
        ForeignKey("schools.id", ondelete="SET NULL"))
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)


class Sample(Base):
    """Ejemplo subido por un colegio (guía/prueba/planificación) que sirve de
    referencia de formato. `extracted_notes` es lo que el sistema extrajo del
    ejemplo (estructura, secciones, tono) para guiar la generación."""
    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    doc_type: Mapped[str] = mapped_column(String(20))  # guia | evaluacion | planificacion
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_path: Mapped[str | None] = mapped_column(String(500))  # archivo subido (docx/pdf/html)
    extracted_notes: Mapped[str | None] = mapped_column(Text)     # resumen de formato para el prompt
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)

    school: Mapped[School] = relationship(back_populates="samples")


class GeneratedDoc(Base):
    """Cada documento generado por el agente (historial, reenvío e idempotencia).

    `content_json` guarda el contenido validado que produjo el LLM, de modo que
    reenviar o re-renderizar el documento NO requiere volver a llamar a la IA."""
    __tablename__ = "generated_docs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_id: Mapped[int] = mapped_column(
        ForeignKey("schools.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    doc_type: Mapped[str] = mapped_column(String(20))  # guia | evaluacion | planificacion
    title: Mapped[str | None] = mapped_column(String(200))
    subject: Mapped[str | None] = mapped_column(String(80))
    grade: Mapped[str | None] = mapped_column(String(40))
    request_text: Mapped[str | None] = mapped_column(Text)   # mensaje original del profe
    content_json: Mapped[str | None] = mapped_column(Text)   # JSON validado del LLM
    html_path: Mapped[str | None] = mapped_column(String(500))
    pdf_path: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(12), default="generating")  # generating|ready|error
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)

    user: Mapped[User] = relationship()


class WaMessage(Base):
    """Log de mensajes de WhatsApp; el id del puente da idempotencia (no doble-procesar)."""
    __tablename__ = "wa_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    wa_message_id: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    direction: Mapped[str] = mapped_column(String(4))  # in | out
    phone: Mapped[str] = mapped_column(String(20))
    body: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[_dt.datetime] = mapped_column(DateTime, default=utcnow)

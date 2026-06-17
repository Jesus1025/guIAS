"""Helpers de sesión / autenticación compartidos entre routers."""
from __future__ import annotations

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import config
from ..models import PendingUser, School, User
from ..services import colegios


def usuario_logueado(request: Request, db: Session) -> User | None:
    """Profesor ya aprobado, según el correo guardado en la sesión."""
    email = request.session.get("email")
    if not email:
        return None
    return db.scalars(select(User).where(User.email == email, User.is_active.is_(True))).first()


def pending_logueado(request: Request, db: Session) -> PendingUser | None:
    email = request.session.get("email")
    if not email:
        return None
    return db.scalars(select(PendingUser).where(PendingUser.email == email)).first()


def es_super_admin(request: Request) -> bool:
    """¿La sesión es del super admin (por correo de Google o password)?"""
    email = request.session.get("email")
    if email and config.SUPER_ADMIN_EMAIL and email == config.SUPER_ADMIN_EMAIL:
        return True
    if request.session.get("is_admin"):
        return True
    # Modo local abierto: sin password de panel y sin OAuth configurado.
    return not config.ADMIN_PASSWORD and not config.GOOGLE_OAUTH_ENABLED


def school_actual(request: Request, db: Session) -> School | None:
    """Colegio que la sesión actual puede ver.

    - Super admin: el seleccionado (`?sc=`) o el primero.
    - Profesor aprobado: SU colegio.
    - Sin login con OAuth activo: ninguno.
    - Sin login y sin OAuth (modo local): el primero.
    """
    escuelas = colegios.schools(db)
    if not escuelas:
        return None
    if es_super_admin(request):
        sc_id = request.session.get("sc_id")
        return next((s for s in escuelas if s.id == sc_id), escuelas[0])
    u = usuario_logueado(request, db)
    if u:
        return next((s for s in escuelas if s.id == u.school_id), None)
    if config.GOOGLE_OAUTH_ENABLED:
        return None
    return escuelas[0]

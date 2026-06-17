"""Panel de super admin: crear colegios y aprobar/gestionar profesores."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import config
from ..db import get_db
from ..logger import get_logger
from ..models import PendingUser, School, User
from ..services import colegios
from ..templating import templates
from .helpers import es_super_admin

log = get_logger("admin")
router = APIRouter(tags=["admin"])


@router.get("/admin")
def admin_panel(request: Request, db: Session = Depends(get_db)):
    if not es_super_admin(request):
        if config.ADMIN_PASSWORD:
            return templates.TemplateResponse(request, "admin_login.html", {})
        return RedirectResponse("/login", status_code=303)
    pendientes = list(db.scalars(select(PendingUser).order_by(PendingUser.id)))
    usuarios = list(db.scalars(select(User).order_by(User.school_id, User.name)))
    return templates.TemplateResponse(request, "admin.html", {
        "schools": colegios.schools(db), "pendientes": pendientes, "usuarios": usuarios,
    })


@router.post("/admin/login")
def admin_login(request: Request, password: str = Form(...)):
    if config.ADMIN_PASSWORD and password == config.ADMIN_PASSWORD:
        request.session["is_admin"] = True
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/school")
def crear_school(request: Request, db: Session = Depends(get_db),
                 name: str = Form(...), student_gender: str = Form("mixto"),
                 department: str = Form(""), assistant_name: str = Form("")):
    if not es_super_admin(request):
        return RedirectResponse("/admin", status_code=303)
    s = School(name=name.strip()[:160], student_gender=student_gender,
               department=department.strip() or None, assistant_name=assistant_name.strip() or None)
    db.add(s)
    db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/aprobar")
def aprobar(request: Request, db: Session = Depends(get_db),
            pending_id: int = Form(...), school_id: int = Form(...),
            role: str = Form("member"), phone: str = Form("")):
    if not es_super_admin(request):
        return RedirectResponse("/admin", status_code=303)
    p = db.get(PendingUser, pending_id)
    school = db.get(School, school_id)
    if not p or not school:
        return RedirectResponse("/admin", status_code=303)
    db.add(User(school_id=school.id, name=p.name, email=p.email, google_id=p.google_id,
                phone=colegios.normaliza_phone(phone or p.phone),
                role=role if role in ("owner", "member") else "member", is_active=True))
    db.delete(p)
    db.commit()
    log.info("Profesor aprobado: %s → %s", p.email, school.name)
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/rechazar")
def rechazar(request: Request, db: Session = Depends(get_db), pending_id: int = Form(...)):
    if not es_super_admin(request):
        return RedirectResponse("/admin", status_code=303)
    p = db.get(PendingUser, pending_id)
    if p:
        db.delete(p)
        db.commit()
    return RedirectResponse("/admin", status_code=303)


@router.post("/admin/usuario/{user_id}/toggle")
def toggle_usuario(user_id: int, request: Request, db: Session = Depends(get_db)):
    if not es_super_admin(request):
        return RedirectResponse("/admin", status_code=303)
    u = db.get(User, user_id)
    if u:
        u.is_active = not u.is_active
        db.commit()
    return RedirectResponse("/admin", status_code=303)

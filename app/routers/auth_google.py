"""Login con Google (OAuth 2.0 / OIDC) + sala de espera de aprobación.

  /login                → página con el botón "Entrar con Google"
  /auth/google          → redirige a Google
  /auth/google/callback → vuelta de Google: valida correo, abre sesión y enruta
  /pendiente            → el profesor elige a qué colegio quiere unirse
  /logout               → cierra la sesión

Sin GOOGLE_CLIENT_ID/SECRET el botón no aparece y la app corre en modo local abierto.
"""
from __future__ import annotations

from authlib.integrations.starlette_client import OAuth, OAuthError
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import config
from ..db import get_db
from ..logger import get_logger
from ..models import PendingUser, User
from ..services import colegios
from ..templating import templates
from .helpers import pending_logueado, usuario_logueado

log = get_logger("auth")
router = APIRouter(tags=["auth"])

_oauth = OAuth()
if config.GOOGLE_OAUTH_ENABLED:
    _oauth.register(
        name="google",
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_id=config.GOOGLE_CLIENT_ID,
        client_secret=config.GOOGLE_CLIENT_SECRET,
        client_kwargs={"scope": config.GOOGLE_SCOPES},
    )


def _enabled_or_404() -> None:
    if not config.GOOGLE_OAUTH_ENABLED:
        raise HTTPException(status_code=404, detail="Login con Google no configurado")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db), error: str | None = None):
    if usuario_logueado(request, db) or request.session.get("email") == config.SUPER_ADMIN_EMAIL:
        return RedirectResponse("/", status_code=303)
    if pending_logueado(request, db):
        return RedirectResponse("/pendiente", status_code=303)
    return templates.TemplateResponse(request, "login.html", {
        "oauth": config.GOOGLE_OAUTH_ENABLED,
        "dominio": config.GOOGLE_HOSTED_DOMAIN,
        "error": error,
    })


@router.get("/auth/google")
async def google_login(request: Request):
    _enabled_or_404()
    redirect_uri = f"{config.APP_URL}/auth/google/callback"
    kwargs = {}
    if config.GOOGLE_HOSTED_DOMAIN:
        kwargs["hd"] = config.GOOGLE_HOSTED_DOMAIN
    return await _oauth.google.authorize_redirect(request, redirect_uri, **kwargs)


@router.get("/auth/google/callback", name="google_callback")
async def google_callback(request: Request, db: Session = Depends(get_db)):
    _enabled_or_404()
    try:
        token = await _oauth.google.authorize_access_token(request)
    except OAuthError as e:
        log.warning("Error OAuth Google: %s", e)
        return RedirectResponse("/login?error=oauth", status_code=303)

    info = token.get("userinfo") or {}
    email = (info.get("email") or "").lower().strip()
    verificado = bool(info.get("email_verified"))
    nombre = (info.get("name") or info.get("given_name") or "").strip()
    google_id = info.get("sub")
    dominio = email.split("@")[-1] if "@" in email else ""

    if not email or not verificado:
        return RedirectResponse("/login?error=no_verificado", status_code=303)
    if config.GOOGLE_HOSTED_DOMAIN and dominio != config.GOOGLE_HOSTED_DOMAIN:
        return RedirectResponse("/login?error=dominio", status_code=303)

    request.session.clear()
    request.session["email"] = email
    request.session["nombre"] = nombre or email.split("@")[0]
    log.info("Login Google: %s", email)

    if config.SUPER_ADMIN_EMAIL and email == config.SUPER_ADMIN_EMAIL:
        return RedirectResponse("/", status_code=303)

    u = db.scalars(select(User).where(User.email == email)).first()
    if u and u.is_active:
        return RedirectResponse("/", status_code=303)
    if u and not u.is_active:
        request.session.clear()
        return RedirectResponse("/login?error=desactivado", status_code=303)

    p = db.scalars(select(PendingUser).where(PendingUser.email == email)).first()
    if not p:
        p = PendingUser(email=email, google_id=google_id, name=nombre or email.split("@")[0])
        db.add(p)
    if google_id and not p.google_id:
        p.google_id = google_id
    db.commit()
    return RedirectResponse("/pendiente", status_code=303)


@router.get("/pendiente", response_class=HTMLResponse)
def pendiente_page(request: Request, db: Session = Depends(get_db)):
    if usuario_logueado(request, db) or request.session.get("email") == config.SUPER_ADMIN_EMAIL:
        return RedirectResponse("/", status_code=303)
    p = pending_logueado(request, db)
    if not p:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, "pendiente.html", {
        "pending": p, "schools": colegios.schools(db),
    })


@router.post("/pendiente")
def pendiente_guardar(request: Request, db: Session = Depends(get_db),
                      nombre: str = Form(...), school_id: str = Form(""),
                      phone: str = Form("")):
    p = pending_logueado(request, db)
    if not p:
        return RedirectResponse("/login", status_code=303)
    p.name = nombre.strip()[:160] or p.name
    p.phone = colegios.normaliza_phone(phone) or None
    try:
        p.requested_school_id = int(school_id) if school_id else None
    except ValueError:
        p.requested_school_id = None
    db.commit()
    return RedirectResponse("/pendiente", status_code=303)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse("/login" if config.GOOGLE_OAUTH_ENABLED else "/", status_code=303)

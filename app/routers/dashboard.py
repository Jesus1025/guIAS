"""Panel web del profesor: crear documentos, descargarlos y configurar el colegio."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..config import config
from ..db import get_db
from ..logger import get_logger
from ..models import DOC_TYPES, GeneratedDoc, Sample, School, User
from ..services import colegios, generador
from ..templating import templates
from .helpers import es_super_admin, school_actual, usuario_logueado

log = get_logger("dashboard")
router = APIRouter(tags=["panel"])


def _autor(request: Request, db: Session, school: School) -> User | None:
    """Profesor que actúa: el logueado, o (super admin) el primero del colegio."""
    u = usuario_logueado(request, db)
    if u and u.school_id == school.id:
        return u
    if es_super_admin(request):
        return school.users[0] if school.users else None
    return None


def _puede_ver(request: Request, db: Session) -> bool:
    return bool(usuario_logueado(request, db)) or es_super_admin(request)


@router.get("/")
def panel(request: Request, db: Session = Depends(get_db), sc: int | None = None):
    if config.GOOGLE_OAUTH_ENABLED and not _puede_ver(request, db):
        return RedirectResponse("/login", status_code=303)
    if es_super_admin(request) and sc:
        request.session["sc_id"] = sc

    school = school_actual(request, db)
    if not school:
        if es_super_admin(request):
            return RedirectResponse("/admin", status_code=303)
        return templates.TemplateResponse(request, "setup.html", {})

    docs = colegios.docs_recientes(db, school.id, 40)
    return templates.TemplateResponse(request, "panel.html", {
        "school": school, "docs": docs, "doc_types": DOC_TYPES,
        "samples": school.samples, "es_admin": es_super_admin(request),
        "schools": colegios.schools(db) if es_super_admin(request) else [],
        "deepseek": config.DEEPSEEK_ENABLED,
    })


@router.post("/generar")
async def generar(request: Request, db: Session = Depends(get_db),
                  tipo: str = Form(...), tema: str = Form(...), curso: str = Form(...),
                  asignatura: str = Form(""), puntaje: str = Form(""), notas: str = Form("")):
    school = school_actual(request, db)
    if not school:
        return RedirectResponse("/", status_code=303)
    autor = _autor(request, db, school)
    if not autor:
        return RedirectResponse("/?error=sin_profesor", status_code=303)
    if tipo not in DOC_TYPES:
        return RedirectResponse("/", status_code=303)

    partes = [f"Crea una {tipo} sobre '{tema.strip()}' para {curso.strip()}."]
    if asignatura.strip():
        partes.append(f"Asignatura: {asignatura.strip()}.")
    if tipo == "evaluacion":
        try:
            pts = int(puntaje)
        except ValueError:
            pts = 30
        partes.append(f"Puntaje total: {pts} puntos.")
    if notas.strip():
        partes.append(f"Indicaciones: {notas.strip()}.")

    try:
        await generador.generar(db, school, autor, tipo, " ".join(partes))
    except Exception as e:  # noqa: BLE001
        log.warning("Error generando desde el panel: %s", e)
        return RedirectResponse("/?error=generacion", status_code=303)
    return RedirectResponse("/?ok=1", status_code=303)


@router.get("/doc/{doc_id}/{fmt}")
def descargar(doc_id: int, fmt: str, request: Request, db: Session = Depends(get_db)):
    school = school_actual(request, db)
    gd = db.get(GeneratedDoc, doc_id)
    if not gd or not school or gd.school_id != school.id:
        return RedirectResponse("/", status_code=303)
    ruta = gd.pdf_path if fmt == "pdf" else gd.html_path
    if not ruta or not os.path.exists(ruta):
        return RedirectResponse("/", status_code=303)
    media = "application/pdf" if fmt == "pdf" else "text/html"
    return FileResponse(ruta, media_type=media, filename=os.path.basename(ruta))


@router.post("/colegio")
def guardar_colegio(request: Request, db: Session = Depends(get_db),
                    name: str = Form(...), assistant_name: str = Form(""),
                    student_gender: str = Form("mixto"), department: str = Form(""),
                    style_notes: str = Form("")):
    school = school_actual(request, db)
    if not school:
        return RedirectResponse("/", status_code=303)
    school.name = name.strip()[:160] or school.name
    school.assistant_name = assistant_name.strip()[:60] or None
    school.student_gender = student_gender if student_gender in ("femenino", "masculino", "mixto") else "mixto"
    school.department = department.strip()[:120] or None
    school.style_notes = style_notes.strip() or None
    db.commit()
    return RedirectResponse("/?ok=cfg", status_code=303)


@router.post("/logo")
async def subir_logo(request: Request, db: Session = Depends(get_db),
                     logo: UploadFile = File(...)):
    school = school_actual(request, db)
    if not school:
        return RedirectResponse("/", status_code=303)
    carpeta = os.path.join(config.MEDIA_DIR, f"school_{school.id}")
    os.makedirs(carpeta, exist_ok=True)
    ext = os.path.splitext(logo.filename or "")[1].lower() or ".png"
    ruta = os.path.join(carpeta, f"logo{ext}")
    with open(ruta, "wb") as f:
        f.write(await logo.read())
    school.logo_path = ruta
    db.commit()
    return RedirectResponse("/?ok=logo", status_code=303)


@router.post("/muestra")
async def subir_muestra(request: Request, db: Session = Depends(get_db),
                        doc_type: str = Form(...), name: str = Form(...),
                        archivo: UploadFile = File(...)):
    school = school_actual(request, db)
    if not school:
        return RedirectResponse("/", status_code=303)
    autor = _autor(request, db, school)
    carpeta = os.path.join(config.MEDIA_DIR, f"school_{school.id}", "muestras")
    os.makedirs(carpeta, exist_ok=True)
    nombre = os.path.basename(archivo.filename or "muestra")
    ruta = os.path.join(carpeta, nombre)
    with open(ruta, "wb") as f:
        f.write(await archivo.read())
    dt = doc_type if doc_type in DOC_TYPES else "guia"
    notas = colegios.extraer_notas_muestra(ruta, dt)
    db.add(Sample(school_id=school.id, doc_type=dt,
                  name=name.strip()[:160] or nombre, source_path=ruta,
                  extracted_notes=notas, created_by=autor.id if autor else None))
    db.commit()
    return RedirectResponse("/?ok=muestra", status_code=303)

"""Crea datos de demo: el colegio María Teresa Cancino y un profesor.

Idempotente: si ya existen, no los duplica. Ejecuta:
    python -m scripts.seed
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db import SessionLocal, init_db  # noqa: E402
from app.models import School, User  # noqa: E402

STYLE_NEEP = (
    "Material para estudiantes con necesidades educativas especiales (incluido "
    "síndrome de Down), de 5° básico a 1° medio. Lenguaje muy simple, frases cortas, "
    "TODO en mayúsculas, pictogramas sobre las palabras clave. La guía se imprime y se "
    "resuelve a mano: nada interactivo."
)


def main() -> None:
    init_db()
    db = SessionLocal()
    try:
        school = db.query(School).filter(School.name.like("%María Teresa Cancino%")).first()
        if not school:
            school = School(name="Colegio María Teresa Cancino", student_gender="femenino",
                            department="Ciencias", assistant_name="Profe IA",
                            style_notes=STYLE_NEEP)
            db.add(school)
            db.commit()
            print(f"✅ Colegio creado: {school.name} (id={school.id})")
        else:
            print(f"• Colegio ya existe: {school.name} (id={school.id})")

        prof = db.query(User).filter(User.name == "Bastián").first()
        if not prof:
            prof = User(school_id=school.id, name="Bastián", role="owner",
                        subject="Ciencias", grade="Quinto a Primero Medio",
                        phone=None, email=None)
            db.add(prof)
            db.commit()
            print(f"✅ Profesor creado: {prof.name} (id={prof.id})")
            print("   ⚠️  Edita su email/teléfono en el panel /admin para conectarlo a Google/WhatsApp.")
        else:
            print(f"• Profesor ya existe: {prof.name} (id={prof.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()

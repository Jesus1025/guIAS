"""Conexión a la base de datos y sesión de SQLAlchemy."""
from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import config

_connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
Base = declarative_base()


def get_db():
    """Dependencia de FastAPI: entrega una sesión y la cierra al terminar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Crea las tablas si no existen y aplica migraciones ligeras idempotentes."""
    from . import models  # noqa: F401  (registra los modelos en Base.metadata)

    Base.metadata.create_all(bind=engine)
    _migraciones_ligeras()


def _migraciones_ligeras() -> None:
    """ALTERs no destructivos para BD que ya existían (SQLite no añade columnas
    nuevas con create_all). Cada paso es idempotente. Aquí se agregan columnas
    a medida que el esquema crezca sin perder datos."""
    if not config.DATABASE_URL.startswith("sqlite"):
        return

    def _cols(tabla: str) -> set[str]:
        return {row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({tabla})")}

    with engine.begin() as conn:
        # Ejemplo de patrón (se irá completando con cada cambio de esquema):
        ucols = _cols("users")
        if ucols and "subject" not in ucols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN subject VARCHAR(80)")
        if ucols and "grade" not in ucols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN grade VARCHAR(40)")

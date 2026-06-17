"""Configuración central, cargada desde variables de entorno (.env)."""
from __future__ import annotations

import os

from dotenv import load_dotenv

load_dotenv()


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on", "si", "sí"}


class Config:
    ENV = os.getenv("ENV", "development")
    DEBUG = ENV == "development"

    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./guias.db")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
    # Puertos elegidos LIBRES para no chocar con otras apps del equipo:
    # 8080/8090/8091 (proyecto 99520), 8088/8099 (finanzas-familia) están ocupados.
    APP_PORT = int(os.getenv("APP_PORT", "8190"))
    APP_URL = os.getenv("APP_URL", "http://localhost:8190").rstrip("/")
    TIMEZONE = os.getenv("TIMEZONE", "America/Santiago")

    # Carpeta donde se guardan las plantillas .docx y los documentos generados.
    MEDIA_DIR = os.getenv("MEDIA_DIR", "./media")

    # --- DeepSeek (API compatible con OpenAI) ---
    DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
    DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")

    # --- Puente WhatsApp privado (Node, whatsapp-web.js) ---
    # NO es la API oficial de Meta: es un canal propio. El puente Node mantiene la
    # sesión (login por QR) y la app Python le habla por HTTP para enviar texto y
    # archivos (.docx). El puente, a su vez, postea los mensajes entrantes al webhook.
    WHATSAPP_BRIDGE_URL = os.getenv("WHATSAPP_BRIDGE_URL", "http://localhost:8191").rstrip("/")
    WHATSAPP_BRIDGE_TOKEN = os.getenv("WHATSAPP_BRIDGE_TOKEN", "bridge-dev-token")

    # --- Login Google (OAuth 2.0 / OIDC) ---
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    # Si se define, solo se aceptan correos de ese dominio (ej: "micolegio.cl").
    GOOGLE_HOSTED_DOMAIN = os.getenv("GOOGLE_HOSTED_DOMAIN", "").strip().lower()

    # --- Super admin (panel /admin: crear colegios, aprobar profesores) ---
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
    SUPER_ADMIN_EMAIL = os.getenv("SUPER_ADMIN_EMAIL", "").strip().lower()

    @property
    def DEEPSEEK_ENABLED(self) -> bool:
        return bool(self.DEEPSEEK_API_KEY)

    @property
    def GOOGLE_OAUTH_ENABLED(self) -> bool:
        return bool(self.GOOGLE_CLIENT_ID and self.GOOGLE_CLIENT_SECRET)

    @property
    def GOOGLE_SCOPES(self) -> str:
        return "openid email profile"


config = Config()

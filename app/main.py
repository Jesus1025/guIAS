"""Aplicación FastAPI: webhook de WhatsApp + panel web del profesor."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from .config import config
from .db import init_db
from .logger import get_logger
from .routers import admin, auth_google, dashboard, webhook

log = get_logger("main")
_BASE = os.path.dirname(os.path.dirname(__file__))


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    os.makedirs(config.MEDIA_DIR, exist_ok=True)
    log.info("Base de datos lista. DeepSeek=%s. App en %s",
             "ON" if config.DEEPSEEK_ENABLED else "OFF", config.APP_URL)
    yield


app = FastAPI(title="Guías Profes", lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY)

app.include_router(webhook.router)
app.include_router(auth_google.router)
app.include_router(admin.router)
app.include_router(dashboard.router)

_static_dir = os.path.join(_BASE, "static")
os.makedirs(_static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=_static_dir), name="static")

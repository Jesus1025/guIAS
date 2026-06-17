"""Punto de entrada: levanta el servidor FastAPI con uvicorn."""
from __future__ import annotations

import uvicorn

from app.config import config

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=config.APP_PORT,
        reload=config.DEBUG,
    )

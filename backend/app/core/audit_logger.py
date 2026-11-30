import json
import logging

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from logging.handlers import RotatingFileHandler

from app.core.config import settings


BACKEND_DIR = Path(__file__).resolve().parents[2]
LOG_DIR = BACKEND_DIR / "logs"
LOG_FILE = LOG_DIR / "audit.log"

LOG_DIR.mkdir(parents=True, exist_ok=True)


audit_logger = logging.getLogger("luz_memoria.audit")
audit_logger.setLevel(logging.INFO)
audit_logger.propagate = False


if not audit_logger.handlers:
    handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=10 * 1024 * 1024,
        backupCount=10,
        encoding="utf-8",
    )

    handler.setFormatter(
        logging.Formatter("%(message)s")
    )

    audit_logger.addHandler(handler)


def registrar_evento(
    *,
    modulo: str,
    accion: str,
    resultado: str,
    usuario_id: int | None = None,
    usuario: str | None = None,
    rol: str | None = None,
    session_id: str | None = None,
    request_id: str | None = None,
    execution_id: str | None = None,
    codigo_http: int | None = None,
    metodo_http: str | None = None,
    ruta: str | None = None,
    duracion_ms: float | None = None,
    detalle: str | None = None,
):
    evento = {
        "timestamp": datetime.now(
            ZoneInfo(settings.TIMEZONE)
        ).isoformat(timespec="milliseconds"),

        "usuario_id": usuario_id,
        "usuario": usuario,
        "rol": rol,
        "session_id": session_id,
        "request_id": request_id,
        "execution_id": execution_id,
        "modulo": modulo,
        "accion": accion,
        "resultado": resultado,
        "codigo_http": codigo_http,
        "metodo_http": metodo_http,
        "ruta": ruta,
        "duracion_ms": duracion_ms,
        "detalle": detalle,
    }

    audit_logger.info(
        json.dumps(evento, ensure_ascii=False)
    )
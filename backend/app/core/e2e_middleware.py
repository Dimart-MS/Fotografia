"""
Middleware ASGI de autorizacion y serializacion
de solicitudes transaccionales E2E.
"""

import asyncio
import re
import secrets

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.core.config import settings

from app.infrastructure.e2e_engine import (
    contexto_e2e,
)


class E2EMiddleware:

    def __init__(self, app):

        self.app = app
        self._request_lock = asyncio.Lock()

    async def __call__(self, scope, receive, send):

        # No intervenir en el ciclo de vida ASGI.
        if scope["type"] != "http":

            await self.app(scope, receive, send)
            return

        state = scope.setdefault("state", {})

        state["e2e_transactional"] = False

        # Conservar el funcionamiento normal.
        if not settings.E2E_TRANSACTION_ENABLED:

            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "")

        # Permitir comprobaciones de disponibilidad.
        if path == "/health" or method == "OPTIONS":

            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)

        execution_id = headers.get(
            "X-Execution-ID", ""
        )

        secret = headers.get(
            "X-E2E-Authorization", ""
        )

        expected_id = (
            settings.E2E_TRANSACTION_EXECUTION_ID
        )

        expected_secret = (
            settings.E2E_TRANSACTION_SECRET
        )

        autorizado = (
            bool(expected_id)
            and bool(expected_secret)
            and secrets.compare_digest(
                execution_id.encode("utf-8"),
                expected_id.encode("utf-8"),
            )
            and secrets.compare_digest(
                secret.encode("utf-8"),
                expected_secret.encode("utf-8"),
            )
        )

        if not autorizado:

            response = JSONResponse(
                status_code=403,
                content={
                    "detail": (
                        "Proceso exclusivo para "
                        "pruebas automatizadas."
                    )
                },
            )

            await response(scope, receive, send)
            return

        # No permitir eliminaciones fisicas
        # durante el circuito automatizado.
        if method == "DELETE":

            response = JSONResponse(
                status_code=403,
                content={
                    "detail": (
                        "Las eliminaciones fisicas estan "
                        "deshabilitadas durante las pruebas E2E."
                    ),
                },
            )

            await response(scope, receive, send)
            return

        if method not in ("GET", "HEAD", "OPTIONS"):
            permitidas = {
                "POST": [r"/api/auth/(login|logout|change-password)", r"/api/clientes", r"/api/clientes/\d+/restablecer-contrasena", r"/api/paquetes", r"/api/reservas", r"/api/reservas/\d+/(confirmar|cancelar|prorroga|e2e-vencimiento)", r"/api/pagos/comprobantes", r"/api/pagos/comprobantes/\d+/(aprobar|rechazar)", r"/api/galerias/\d+/(fotografias|videos)/(solicitar-subida|confirmar-subida)", r"/api/galerias/\d+/videos", r"/api/galerias", r"/api/galerias/entregas"],
                "PUT": [r"/api/e2e-archivos/[a-f0-9]+"],
                "PATCH": [r"/api/clientes/\d+(/(inactivar|reactivar|habilitar-acceso))?", r"/api/paquetes/[^/]+(/(inactivar|reactivar))?", r"/api/galerias/\d+/(publicar|ocultar)", r"/api/galerias/entregas/\d+"],
            }
            if not any(re.fullmatch(p, path.rstrip("/")) for p in permitidas.get(method, [])):
                await JSONResponse(status_code=403, content={"detail": "Operacion fuera del circuito E2E autorizado."})(scope, receive, send)
                return

        # Mantener el bloqueo durante todo el
        # procesamiento de la solicitud ASGI.
        async with self._request_lock:

            controller = getattr(
                scope["app"].state,
                "e2e_controller",
                None,
            )

            if (
                controller is None
                or not controller.active
                or controller.execution_id != execution_id
            ):

                response = JSONResponse(
                    status_code=503,
                    content={
                        "detail": (
                            "Transaccion E2E no disponible."
                        )
                    },
                )

                await response(scope, receive, send)
                return

            state["e2e_transactional"] = True

            with contexto_e2e(execution_id):

                await self.app(scope, receive, send)

from time import perf_counter
from uuid import UUID, uuid4

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.audit_logger import registrar_evento


MODULOS = {
    "auth": "AUTENTICACION",
    "clientes": "CLIENTES",
    "paquetes": "PAQUETES",
    "reservas": "RESERVACIONES",
    "galerias": "GALERIAS",
    "pagos": "PAGOS",
    "ventas": "VENTAS",
}


def identificar_operacion(request: Request):
    ruta = request.url.path
    partes = ruta.strip("/").split("/")

    recurso = partes[1] if len(partes) > 1 else ""
    modulo = MODULOS.get(recurso, "SISTEMA")

    if recurso == "galerias":
        if "entregas" in partes:
            modulo = "ENTREGAS"
        elif "fotografias" in partes:
            modulo = "FOTOGRAFIAS"
        elif "videos" in partes:
            modulo = "VIDEOS"

    endpoint = request.scope.get("endpoint")

    if endpoint:
        accion = endpoint.__name__.upper()
    else:
        accion = f"{request.method}_RUTA_NO_IDENTIFICADA"

    return modulo, accion


class AuditMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):

        # Registrar operaciones de la API.
        if not request.url.path.startswith("/api/"):
            return await call_next(request)

        if request.method == "OPTIONS":
            return await call_next(request)

        inicio = perf_counter()

        request.state.request_id = str(uuid4())
        request.state.audit_user = None
        request.state.session_id = None

        # Identificador de correlacion de pruebas automatizadas.
        execution_id = request.headers.get("X-Execution-ID")

        try:
            execution_id = (
                str(UUID(execution_id))
                if execution_id
                else None
            )
        except (ValueError, TypeError):
            execution_id = None
        request.state.execution_id = execution_id

        codigo_http = 500

        try:
            response = await call_next(request)
            codigo_http = response.status_code

            response.headers["X-Request-ID"] = (
                request.state.request_id
            )

            return response

        finally:
            duracion = round(
                (perf_counter() - inicio) * 1000,
                2,
            )

            modulo, accion = identificar_operacion(request)

            usuario = request.state.audit_user or {}

            if 200 <= codigo_http < 300:
                resultado = "EXITO"
                if getattr(
                    request.state,
                    "e2e_transactional",
                    False,
                ):
                    detalle = (
                        "Operacion E2E procesada dentro de "
                        "una transaccion pendiente de rollback"
                    )
                else:
                    detalle = "Operacion procesada correctamente"

            elif codigo_http == 401:
                resultado = "ERROR"
                detalle = "Autenticacion requerida o invalida"

            elif codigo_http == 403:
                resultado = "ERROR"
                detalle = "Acceso denegado"

            elif codigo_http == 404:
                resultado = "ERROR"
                detalle = "Recurso no encontrado"

            elif codigo_http == 409:
                resultado = "ERROR"
                detalle = "Conflicto con los datos existentes"

            elif codigo_http == 422:
                resultado = "ERROR"
                detalle = "Error de validacion de datos"

            elif codigo_http >= 500:
                resultado = "ERROR"
                detalle = "Error interno del servidor"

            else:
                resultado = "NO_EXITOSO"
                detalle = f"Respuesta HTTP {codigo_http}"

            ruta = request.scope.get("route")

            registrar_evento(
                modulo=modulo,
                accion=accion,
                resultado=resultado,
                usuario_id=usuario.get("id"),
                usuario=usuario.get("email"),
                rol=usuario.get("role"),
                session_id=request.state.session_id,
                request_id=request.state.request_id,
                execution_id=request.state.execution_id,
                codigo_http=codigo_http,
                metodo_http=request.method,
                ruta=getattr(ruta, "path", None),
                duracion_ms=duracion,
                detalle=detalle,
            )
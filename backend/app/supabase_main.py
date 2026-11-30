
"""
API principal de Luz & Memoria conectada a Supabase PostgreSQL.

Inicializa la conexión a la base de datos, los repositorios,
la autenticación JWT y los routers de la aplicación.

No crea ni modifica la estructura de la base de datos.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.clientes import create_clientes_router
from app.api.routes.paquetes import create_paquetes_router
from app.api.routes.reservas import create_reservas_router
from app.api.routes.galerias import create_galerias_router
from app.api.routes.ventas import create_ventas_router
from app.api.routes.pagos import create_pagos_router

from app.auth import create_auth_router
from app.core.config import settings
from app.core.security import require_user
from app.core.audit_middleware import AuditMiddleware
from app.core.audit_logger import registrar_evento
from uuid import UUID
from app.core.e2e_middleware import E2EMiddleware
from app.infrastructure.e2e_transaction import (
    E2ETransaction,
)
from app.infrastructure.e2e_engine import (
    E2EEngine,
)
from app.domain.supabase_models import cargar_modelos_supabase

from app.infrastructure.database import (
    check_database_health,
    supabase_database,
)

from app.infrastructure.supabase_clientes_repository import (
    SupabaseClientesRepository,
)

from app.infrastructure.supabase_users_repository import (
    SupabaseUserRepository,
)

from app.infrastructure.supabase_paquetes_repository import (
    SupabasePaquetesRepository,
)

from app.infrastructure.supabase_reservas_repository import (
    SupabaseReservasRepository,
)

from app.infrastructure.supabase_galerias_repository import (
    SupabaseGaleriasRepository,
)

from app.infrastructure.supabase_storage import SupabaseStorage

from app.infrastructure.supabase_ventas_repository import (
    SupabaseVentasRepository,
)

from app.infrastructure.supabase_pagos_repository import (
    SupabasePagosRepository,
)

from app.infrastructure.supabase_vencimientos_repository import (
    SupabaseVencimientosRepository,
)


logger = logging.getLogger(__name__)


async def revisar_vencimientos_periodicamente(app: FastAPI):
    """
    Revisa los anticipos vencidos cada 60 segundos.
    No cancela automáticamente reservaciones.
    Marca las solicitudes que requieren una
    decisión administrativa.
    """
    while True:
        try:
            resultado = await asyncio.to_thread(
                app.state.vencimientos_repo.cancelar_vencidas
            )

            if resultado["total_pendientes_decision"] > 0:
                logger.info(
                    "Reservaciones pendientes de decisión: %s",
                    resultado["reservaciones_pendientes_decision"],
                )

        except asyncio.CancelledError:
            raise

        except Exception:
            logger.exception(
                "Error al revisar vencimientos de anticipos."
            )

        await asyncio.sleep(60)


# ==============================
# CICLO DE VIDA DE LA APLICACIÓN
# ==============================

@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = supabase_database()
    controller = None
    tarea_vencimientos = None
    try:
        _, tablas = cargar_modelos_supabase(engine)
        motor_repositorios = engine
        if settings.E2E_TRANSACTION_ENABLED:
            if not settings.E2E_ISOLATION_ENABLED:
                raise RuntimeError(
                    "El aislamiento E2E debe estar habilitado."
                )
            execution_id = str(
                UUID(settings.E2E_TRANSACTION_EXECUTION_ID)
            )
            if execution_id != settings.E2E_TRANSACTION_EXECUTION_ID:
                raise RuntimeError(
                    "Identificador E2E no canonico."
                )
            if len(settings.E2E_TRANSACTION_SECRET) < 32:
                raise RuntimeError(
                    "La clave E2E debe tener al menos 32 caracteres."
                )
            controller = E2ETransaction(engine)
            controller.start(execution_id)
            registrar_evento(
                modulo="PRUEBAS_E2E",
                accion="INICIAR_TRANSACCION",
                resultado="EXITO",
                usuario="Ejecutor automatizado",
                rol="Sistema",
                execution_id=execution_id,
                detalle="Transaccion exclusiva E2E iniciada.",
            )
            motor_repositorios = E2EEngine(
                engine,
                controller,
                require_context=True,
            )
            logger.info(
                "Transaccion E2E iniciada: %s",
                execution_id,
            )
        app.state.e2e_controller = controller
        app.state.engine = motor_repositorios
        app.state.database_engine = engine
        app.state.clientes_repo = SupabaseClientesRepository(
            motor_repositorios,
            tablas["clientes"],
            tablas["usuarios"],
            tablas["auditoria"],
        )

        app.state.usuarios_repo = SupabaseUserRepository(
            motor_repositorios,
            tablas["usuarios"],
            tablas["clientes"],
        )

        app.state.paquetes_repo = SupabasePaquetesRepository(
            motor_repositorios,
            tablas["paquetes"],
            tablas["auditoria"],
        )

        app.state.reservas_repo = SupabaseReservasRepository(
            motor_repositorios,
            tablas["reservaciones"],
            tablas["clientes"],
            tablas["paquetes"],
            tablas["pagos"],
            tablas["ventas"],
            tablas["detalle_ventas"],
            tablas["usuarios"],
            tablas["historial_prorrogas_anticipo"],
            tablas["comprobantes_pago"],
            tablas["historial_reservaciones"],
        )

        # Repositorio de galerías y entregas
        app.state.galerias_repo = SupabaseGaleriasRepository(
            motor_repositorios,
            tablas["galerias"],
            tablas["fotografias"],
            tablas["videos"],
            tablas["entregas"],
            tablas["historial_entregas"],
            tablas["reservaciones"],
        )

        # Almacenamiento de fotografías y videos
        if settings.E2E_TRANSACTION_ENABLED:
            from app.infrastructure.e2e_storage import E2EStorage
            app.state.storage = E2EStorage()
        else:
            app.state.storage = SupabaseStorage()

        # Repositorio de ventas
        app.state.ventas_repo = SupabaseVentasRepository(
            motor_repositorios,
            tablas["ventas"],
            tablas["detalle_ventas"],
            tablas["clientes"],
            tablas["reservaciones"],
            tablas["paquetes"],
        )

        # Repositorio de pagos
        app.state.pagos_repo = SupabasePagosRepository(
            motor_repositorios,
            tablas["pagos"],
            tablas["comprobantes_pago"],
            tablas["historial_validaciones_pago"],
            tablas["reservaciones"],
            tablas["ventas"],
            tablas["clientes"],
            tablas["usuarios"],
        )

        # Repositorio de vencimientos de anticipos
        app.state.vencimientos_repo = SupabaseVencimientosRepository(
            motor_repositorios,
            tablas["reservaciones"],
            tablas["ventas"],
            tablas["pagos"],
            tablas["comprobantes_pago"],
        )

        # La tarea automatica solo se ejecuta
        # durante el funcionamiento normal.
        if not settings.E2E_TRANSACTION_ENABLED:
            tarea_vencimientos = asyncio.create_task(
                revisar_vencimientos_periodicamente(app)
            )
        else:
            logger.info(
                "Revision automatica de vencimientos "
                "deshabilitada en el proceso E2E."
            )
        try:
            yield
        finally:
            if tarea_vencimientos is not None:
                tarea_vencimientos.cancel()
                try:
                    await tarea_vencimientos
                except asyncio.CancelledError:
                    pass
    finally:
        if settings.E2E_TRANSACTION_ENABLED and hasattr(app.state, "storage"):
            app.state.storage.objetos.clear()
            app.state.storage.enlaces.clear()
        try:
            if (
                controller is not None
                and controller.execution_id is not None
            ):
                execution_id = controller.execution_id

                try:

                    if not controller.active:
                        raise RuntimeError(
                            "La transaccion E2E no esta activa."
                        )

                    controller.finish(execution_id)

                    if (
                        controller.active
                        or controller.execution_id is not None
                    ):
                        raise RuntimeError(
                            "El controlador no se cerro correctamente."
                        )

                except Exception:

                    registrar_evento(
                        modulo="PRUEBAS_E2E",
                        accion="ROLLBACK",
                        resultado="ERROR",
                        usuario="Ejecutor automatizado",
                        rol="Sistema",
                        execution_id=execution_id,
                        detalle="Rollback no confirmado.",
                    )

                    raise

                else:

                    registrar_evento(
                        modulo="PRUEBAS_E2E",
                        accion="ROLLBACK",
                        resultado="EXITO",
                        usuario="Ejecutor automatizado",
                        rol="Sistema",
                        execution_id=execution_id,
                        detalle=(
                            "Rollback ejecutado y controlador cerrado. "
                            "Pendiente verificar restauracion de datos."
                        ),
                    )

                    logger.info(
                        "Rollback E2E finalizado: %s",
                        execution_id,
                    )

        finally:
            engine.dispose()


# ==============================
# APLICACIÓN FASTAPI
# ==============================

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    lifespan=lifespan,
)


# Control del contexto transaccional E2E.
app.add_middleware(E2EMiddleware)

# Middleware centralizado de auditoria.
app.add_middleware(AuditMiddleware)


# ==============================
# CONFIGURACIÓN CORS
# ==============================

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5175",
        "http://127.0.0.1:5175",
    ],
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "X-Execution-ID",
        "X-E2E-Authorization",
    ],
)


# ==============================
# REPOSITORIO DE USUARIOS
# ==============================

class UsuariosRepoProxy:
    """
    Permite que los routers accedan al repositorio
    inicializado durante el arranque de FastAPI.
    """

    def get_by_email(self, email):
        return app.state.usuarios_repo.get_by_email(email)

    def get_by_id(self, user_id):
        return app.state.usuarios_repo.get_by_id(user_id)

    def register_client(self, body, password_hash):
        return app.state.usuarios_repo.register_client(
            body,
            password_hash,
        )

    def change_password(
        self,
        user_id,
        current_password,
        new_password,
        expected_version,
    ):
        return app.state.usuarios_repo.change_password(
            user_id,
            current_password,
            new_password,
            expected_version,
        )


usuarios_proxy = UsuariosRepoProxy()

# Autenticación básica: permite cambiar la contraseña temporal.
usuario_autenticado_basico = require_user(
    usuarios_proxy,
    allow_password_change=True,
)


def usuario_autenticado(
    usuario=Depends(usuario_autenticado_basico),
):
    """Impide utilizar el sistema con una contraseña temporal."""
    if usuario.get("must_change_password", False):
        raise HTTPException(
            status_code=403,
            detail="Debes cambiar tu contraseña temporal antes de continuar.",
        )

    return usuario


# ==============================
# SEGURIDAD
# ==============================

def solo_administrador(
    usuario=Depends(usuario_autenticado),
):
    if usuario["role"] != "Administrador":
        raise HTTPException(
            status_code=403,
            detail="Acceso exclusivo para administradores.",
        )

    return usuario


# ==============================
# REGISTRO DE ROUTERS
# ==============================

app.include_router(
    create_auth_router(usuarios_proxy)
)

app.include_router(
    create_clientes_router(
        solo_administrador,
        usuario_autenticado,
    )
)

app.include_router(
    create_paquetes_router(
        solo_administrador,
        usuario_autenticado,
    )
)

app.include_router(
    create_reservas_router(usuario_autenticado)
)

app.include_router(
    create_galerias_router(
        usuario_autenticado,
        solo_administrador,
    )
)

app.include_router(
    create_ventas_router(solo_administrador)
)

app.include_router(
    create_pagos_router(usuario_autenticado)
)

if settings.E2E_TRANSACTION_ENABLED:
    from fastapi import Depends, Request, HTTPException
    from starlette.responses import Response

    @app.put("/api/e2e-archivos/{token}")
    async def subir_archivo_e2e(token: str, request: Request, usuario=Depends(solo_administrador)):
        storage = request.app.state.storage
        ruta, _, mime = storage.resolver(token, "PUT")
        contenido = bytearray()
        async for bloque in request.stream():
            contenido.extend(bloque)
            if len(contenido) > 50 * 1024 * 1024:
                raise HTTPException(413, "Archivo demasiado grande")
        if request.headers.get("content-type") != mime:
            raise HTTPException(415, "Tipo incorrecto")
        storage.subir(ruta, contenido, mime)
        return {"ok": True}

    @app.get("/api/e2e-archivos/{token}")
    def descargar_archivo_e2e(token: str, request: Request, usuario=Depends(usuario_autenticado)):
        storage = request.app.state.storage
        ruta, _, _ = storage.resolver(token, "GET")
        contenido, mime = storage.objetos[ruta]
        return Response(contenido, media_type=mime)



# ==============================
# SALUD DEL SERVICIO
# ==============================

@app.get("/health", tags=["Salud"])
def health():
    check_database_health(
        app.state.database_engine
    )
    controller = app.state.e2e_controller
    if settings.E2E_TRANSACTION_ENABLED:

        if controller is None or not controller.active:
            raise HTTPException(
                status_code=503,
                detail="Transaccion E2E no disponible.",
            )
    return {
        "status": "ok",
        "database": "supabase",
        "service": "luz-memoria-api",
        "mode": (
            "e2e"
            if settings.E2E_TRANSACTION_ENABLED
            else "normal"
        ),
    }

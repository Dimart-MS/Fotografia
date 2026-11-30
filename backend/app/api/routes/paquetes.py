"""Endpoints administrativos y de consulta del catálogo de paquetes."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from app.core.e2e_guard import verificar_paquete_e2e
from app.core.config import settings
from app.schemas.paquetes import PaqueteCrear, PaqueteActualizar


def create_paquetes_router(solo_administrador, usuario_autenticado):
    router = APIRouter(
        prefix="/api/paquetes",
        tags=["Paquetes"],
    )

    def obtener_repo(request: Request):
        return request.app.state.paquetes_repo

    def es_paquete_e2e(paquete):
        clave = str(paquete.get("id", ""))

        return (
            clave.startswith("e2e-")
            or (
                bool(settings.E2E_ISOLATION_PACKAGE_KEY)
                and clave == settings.E2E_ISOLATION_PACKAGE_KEY
            )
        )

    def catalogo_comercial(paquetes):
        return [
            paquete
            for paquete in paquetes
            if not es_paquete_e2e(paquete)
        ]

    # Catálogo público: nunca muestra paquetes de prueba.
    @router.get("")
    def listar_paquetes(request: Request):
        paquetes = obtener_repo(request).listar_paquetes()

        return catalogo_comercial(paquetes)

    # Catálogo autenticado según la identidad del usuario.
    @router.get("/catalogo")
    def listar_catalogo(
        request: Request,
        usuario=Depends(usuario_autenticado),
    ):
        paquetes = obtener_repo(request).listar_paquetes()

        es_cliente_e2e = (
            usuario.get("role") == "Cliente"
            and settings.E2E_ISOLATION_CLIENT_ID > 0
            and usuario.get("client_id")
            == settings.E2E_ISOLATION_CLIENT_ID
        )

        if es_cliente_e2e:
            if not settings.E2E_ISOLATION_ENABLED:
                return []

            return [
                paquete
                for paquete in paquetes
                if paquete.get("id")
                == settings.E2E_ISOLATION_PACKAGE_KEY
            ]

        return catalogo_comercial(paquetes)

    # Catálogo administrativo: incluye activos e inactivos.
    @router.get("/administracion")
    def listar_todos(
        request: Request,
        administrador=Depends(solo_administrador),
    ):
        return obtener_repo(request).listar_paquetes(
            incluir_inactivos=True
        )

    @router.post("", status_code=201)
    def crear(
        datos: PaqueteCrear,
        request: Request,
        administrador=Depends(solo_administrador),
    ):
        if settings.E2E_TRANSACTION_ENABLED:
            raise HTTPException(
                status_code=403,
                detail=(
                    "La creacion de paquetes adicionales "
                    "esta deshabilitada durante las pruebas E2E."
                ),
            )

        if es_paquete_e2e({"id": datos.clave}):
            if (
                not settings.E2E_ISOLATION_ENABLED
                or datos.clave != settings.E2E_ISOLATION_PACKAGE_KEY
            ):
                raise HTTPException(
                    403,
                    "La creación de este paquete de prueba no está autorizada",
                )

        try:
            return obtener_repo(request).crear_paquete(
                datos.model_dump(),
                administrador["id"],
            )
        except ValueError as error:
            raise HTTPException(409, str(error))
        except IntegrityError:
            raise HTTPException(409, "La clave del paquete ya existe")

    @router.patch("/{clave}")
    def actualizar(
        clave: str,
        datos: PaqueteActualizar,
        request: Request,
        administrador=Depends(solo_administrador),
    ):
        verificar_paquete_e2e(clave)
        cambios = datos.model_dump(exclude_unset=True)

        if not cambios:
            raise HTTPException(
                400,
                "Debes proporcionar al menos un campo para actualizar",
            )

        try:
            paquete = obtener_repo(request).actualizar_paquete(
                clave,
                cambios,
                administrador["id"],
            )
        except ValueError as error:
            raise HTTPException(400, str(error))
        except IntegrityError:
            raise HTTPException(409, "No se pudo actualizar el paquete")

        if paquete is None:
            raise HTTPException(404, "Paquete no encontrado o inactivo")

        return paquete

    @router.patch("/{clave}/inactivar")
    def inactivar(
        clave: str,
        request: Request,
        administrador=Depends(solo_administrador),
    ):
        verificar_paquete_e2e(clave)
        resultado = obtener_repo(request).cambiar_estado(
            clave,
            False,
            administrador["id"],
        )

        if not resultado:
            raise HTTPException(404, "Paquete no encontrado o ya inactivo")

        return {
            "message": "Paquete inactivado correctamente",
            "active": False,
        }

    @router.patch("/{clave}/reactivar")
    def reactivar(
        clave: str,
        request: Request,
        administrador=Depends(solo_administrador),
    ):
        verificar_paquete_e2e(clave)
        if es_paquete_e2e({"id": clave}):
            if (
                not settings.E2E_ISOLATION_ENABLED
                or clave != settings.E2E_ISOLATION_PACKAGE_KEY
            ):
                raise HTTPException(
                    403,
                    "La reactivación de este paquete de prueba no está autorizada",
                )

        resultado = obtener_repo(request).cambiar_estado(
            clave,
            True,
            administrador["id"],
        )

        if not resultado:
            raise HTTPException(404, "Paquete no encontrado o ya activo")

        return {
            "message": "Paquete reactivado correctamente",
            "active": True,
        }

    return router

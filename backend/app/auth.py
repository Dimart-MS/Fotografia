"""Autenticacion de usuarios de Luz & Memoria."""

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)

from sqlalchemy.exc import IntegrityError
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
    require_user,
    revoke_session,
)

from app.schemas.auth import (
    TokenResponse,
    UserLoginInput,
    UserRegisterInput,
    UserResponse,
    ChangePasswordInput,
)

from app.core.e2e_guard import (
    verificar_cambio_contrasena_e2e,
    verificar_usuario_e2e,
)


def create_auth_router(repository):

    router = APIRouter(
        prefix="/api/auth",
        tags=["Autenticacion"],
    )

    # Permite consultar la cuenta, cambiar la contraseña
    # y cerrar sesión aunque exista un cambio obligatorio.
    current_user = require_user(
        repository,
        allow_password_change=True,
    )

    # ==================================================
    # REGISTRAR CLIENTE
    # ==================================================

    @router.post(
        "/register",
        response_model=UserResponse,
        status_code=201,
    )
    def register(body: UserRegisterInput):
        if settings.E2E_TRANSACTION_ENABLED:
            raise HTTPException(
                status_code=403,
                detail=(
                    "El registro de nuevos usuarios esta "
                    "deshabilitado durante las pruebas E2E."
                ),
            )

        if repository.get_by_email(body.email):
            raise HTTPException(
                status_code=409,
                detail="El correo ya esta registrado",
            )

        try:
            return repository.register_client(
                body,
                hash_password(body.password),
            )

        except IntegrityError:
            raise HTTPException(
                status_code=409,
                detail=(
                    "El correo ya esta registrado "
                    "como cliente o usuario"
                ),
            )

    # ==================================================
    # INICIAR SESION
    # ==================================================

    @router.post(
        "/login",
        response_model=TokenResponse,
    )
    def login(
        body: UserLoginInput,
        request: Request,
        response: Response,
    ):

        user = repository.get_by_email(body.email)

        if (
            not user
            or not user["is_active"]
            or user.get("registro_pendiente", False)
            or not user.get("password_hash")
            or not verify_password(
                body.password,
                user["password_hash"],
            )
        ):
            raise HTTPException(
                status_code=401,
                detail="Correo o contrasena incorrectos",
            )
        verificar_usuario_e2e(user)
        token = create_access_token(
            user["id"],
            user["role"],
            user=user,
        )

        payload = decode_access_token(token)

        request.state.audit_user = user
        request.state.session_id = payload["sid"]

        response.headers["Cache-Control"] = "no-store"

        return {
            "access_token": token,
            "token_type": "bearer",
            "user": user,
        }

    # ==================================================
    # CONSULTAR USUARIO AUTENTICADO
    # ==================================================

    @router.get(
        "/me",
        response_model=UserResponse,
    )
    def me(user=Depends(current_user)):
        return user

    # ==================================================
    # CAMBIAR CONTRASEÑA
    # ==================================================

    @router.post(
        "/change-password",
        response_model=TokenResponse,
    )
    def change_password(
        body: ChangePasswordInput,
        request: Request,
        response: Response,
        user=Depends(current_user),
    ):
        verificar_cambio_contrasena_e2e(user)
        usuario_actualizado = repository.change_password(
            user["id"],
            body.current_password,
            body.new_password,
            request.state.session_version,
        )

        # Invalidar la sesión utilizada antes del cambio.
        revoke_session(
            request.state.session_id,
            request.state.session_expiration,
        )

        # Generar una sesión con la nueva versión
        # de seguridad de la cuenta.
        nuevo_token = create_access_token(
            usuario_actualizado["id"],
            usuario_actualizado["role"],
            user=usuario_actualizado,
        )

        response.headers["Cache-Control"] = "no-store"

        return {
            "access_token": nuevo_token,
            "token_type": "bearer",
            "user": usuario_actualizado,
        }

    # ==================================================
    # CERRAR SESION
    # ==================================================

    @router.post("/logout")
    def logout(
        request: Request,
        user=Depends(current_user),
    ):

        revoke_session(
            request.state.session_id,
            request.state.session_expiration,
        )

        return {
            "success": True,
            "message": "Sesion cerrada correctamente",
        }

    return router

"""
Seguridad para usuarios de Luz & Memoria.

- Hash de contraseñas con PBKDF2-SHA256.
- Verificación de contraseñas.
- Generación y validación de tokens JWT.
"""
from app.core.e2e_guard import verificar_usuario_e2e
import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from app.core.config import settings
import jwt
from uuid import uuid4
from threading import Lock


ALGORITHM = "HS256"
TOKEN_EXPIRATION_MINUTES = 60


# Sesiones revocadas durante la ejecucion del servidor.
_revoked_sessions = {}
_sessions_lock = Lock()


def limpiar_sesiones_expiradas():
    ahora = datetime.now(timezone.utc).timestamp()

    expiradas = [
        sid
        for sid, expiracion in _revoked_sessions.items()
        if expiracion <= ahora
    ]

    for sid in expiradas:
        _revoked_sessions.pop(sid, None)


def revoke_session(session_id: str, expiration: int):
    with _sessions_lock:
        limpiar_sesiones_expiradas()
        _revoked_sessions[session_id] = expiration


def is_session_revoked(session_id: str) -> bool:
    with _sessions_lock:
        limpiar_sesiones_expiradas()
        return session_id in _revoked_sessions


def hash_password(password: str) -> str:
    """Genera un hash seguro para almacenar una contraseña."""

    salt = secrets.token_bytes(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        600_000,
    )

    return (
        f"pbkdf2_sha256$600000$"
        f"{salt.hex()}${password_hash.hex()}"
    )


def verify_password(password: str, stored_hash: str) -> bool:
    """Comprueba una contraseña sin almacenar su valor original."""

    try:
        algorithm, iterations, salt_hex, hash_hex = stored_hash.split("$")

        if algorithm != "pbkdf2_sha256":
            return False

        expected_hash = bytes.fromhex(hash_hex)
        salt = bytes.fromhex(salt_hex)

        calculated_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt,
            int(iterations),
        )

        return hmac.compare_digest(
            calculated_hash,
            expected_hash,
        )

    except (ValueError, TypeError, OverflowError):
        return False


def get_jwt_secret() -> str:
    """Obtiene la clave utilizada para firmar tokens JWT."""

    secret = settings.JWT_SECRET_KEY

    if len(secret) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY debe configurarse con "
            "al menos 32 caracteres."
        )

    if settings.E2E_TRANSACTION_ENABLED:

        execution_id = settings.E2E_TRANSACTION_EXECUTION_ID
        transaction_secret = settings.E2E_TRANSACTION_SECRET

        if not execution_id or len(transaction_secret) < 32:
            raise RuntimeError(
                "Configuracion de seguridad E2E invalida."
            )

        return hmac.new(
            secret.encode("utf-8"),
            (
                f"E2E:{execution_id}:{transaction_secret}"
            ).encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

    return secret


def obtener_version_sesion(user: dict) -> str:
    """Genera una huella de seguridad de la cuenta."""

    datos = "|".join([
        str(user["id"]),
        str(user["role"]),
        str(user.get("is_active")),
        str(user.get("registro_pendiente")),
        str(user.get("must_change_password")),
        str(user["actualizado_en"]),
        str(user["password_hash"]),
    ])

    return hmac.new(
        get_jwt_secret().encode("utf-8"),
        datos.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def create_access_token(
    user_id: int,
    role: str,
    *,
    user: dict,
) -> str:
    """Genera un token asociado al estado actual de la cuenta."""

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "role": role,
        "sid": str(uuid4()),
        "ver": obtener_version_sesion(user),
        "iat": now,
        "exp": now + timedelta(
            minutes=TOKEN_EXPIRATION_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        get_jwt_secret(),
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    """Valida la firma, expiracion y estado de la sesion."""

    payload = jwt.decode(
        token,
        get_jwt_secret(),
        algorithms=[ALGORITHM],
        options={
            "require": [
                "sub",
                "role",
                "sid",
                "ver",
                "iat",
                "exp",
            ]
        },
    )

    session_id = payload["sid"]

    if not isinstance(session_id, str) or not session_id:
        raise InvalidTokenError("Sesion invalida")

    if is_session_revoked(session_id):
        raise InvalidTokenError("La sesion ha sido cerrada")

    return payload


bearer_scheme = HTTPBearer(auto_error=False)


def require_user(
    repository,
    *,
    allow_password_change=False,
):
    """Exige un usuario autenticado y activo."""

    def validate_user(
        request: Request,
        credentials: HTTPAuthorizationCredentials | None = Depends(
            bearer_scheme
        ),
    ):

        if credentials is None:
            raise HTTPException(
                status_code=401,
                detail="Debes iniciar sesion",
            )

        try:
            payload = decode_access_token(
                credentials.credentials
            )

            user_id = int(payload["sub"])

            if user_id <= 0:
                raise ValueError("Identificador invalido")

        except (
            InvalidTokenError,
            ValueError,
            KeyError,
            TypeError,
        ):
            raise HTTPException(
                status_code=401,
                detail="Token invalido, expirado o sesion cerrada",
            )

        user = repository.get_by_id(user_id)

        if (
            not user
            or not user["is_active"]
            or user.get("registro_pendiente", False)
        ):
            raise HTTPException(
                status_code=401,
                detail="Usuario inactivo o inexistente",
            )

        if payload.get("role") != user["role"]:
            raise HTTPException(
                status_code=401,
                detail="El rol del usuario ha cambiado",
            )

        version_token = payload.get("ver")

        if (
            not isinstance(version_token, str)
            or not hmac.compare_digest(
                version_token,
                obtener_version_sesion(user),
            )
        ):
            raise HTTPException(
                status_code=401,
                detail=(
                    "La seguridad de la cuenta ha cambiado. "
                    "Debes iniciar sesión nuevamente."
                ),
            )

        verificar_usuario_e2e(user)
        # Informacion utilizada por el middleware de auditoria.
        request.state.audit_user = user
        request.state.session_id = payload["sid"]
        request.state.session_expiration = payload["exp"]
        request.state.session_version = version_token

        # Una cuenta con contraseña temporal no puede
        # realizar operaciones comerciales.
        if (
            user.get("must_change_password", False)
            and not allow_password_change
        ):
            raise HTTPException(
                status_code=403,
                detail=(
                    "Debes cambiar tu contraseña "
                    "antes de continuar."
                ),
            )

        return user

    return validate_user


def require_role(repository, *allowed_roles):
    """Permite acceder solamente a los roles autorizados."""

    get_current_user = require_user(repository)

    def validate_role(user=Depends(get_current_user)):

        if user["role"] not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail="No tienes permisos para esta operación",
            )

        return user

    return validate_role

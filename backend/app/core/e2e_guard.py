from fastapi import HTTPException
from app.core.config import settings


def verificar_cliente_e2e(id_cliente: int):

    if not settings.E2E_TRANSACTION_ENABLED:
        return

    cliente_autorizado = settings.E2E_ISOLATION_CLIENT_ID

    if (
        cliente_autorizado <= 0
        or id_cliente != cliente_autorizado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "El cliente no pertenece a los "
                "recursos autorizados para pruebas E2E."
            ),
        )


def verificar_paquete_e2e(clave: str):

    if not settings.E2E_TRANSACTION_ENABLED:
        return

    paquete_autorizado = settings.E2E_ISOLATION_PACKAGE_KEY

    if (
        not paquete_autorizado
        or clave != paquete_autorizado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "El paquete no pertenece a los "
                "recursos autorizados para pruebas E2E."
            ),
        )


def verificar_cambio_contrasena_e2e(usuario: dict):

    if not settings.E2E_TRANSACTION_ENABLED:
        return

    if usuario.get("role") != "Cliente":
        raise HTTPException(
            status_code=403,
            detail=(
                "No se permite cambiar la contrasena "
                "administrativa durante las pruebas E2E."
            ),
        )

    verificar_cliente_e2e(usuario.get("client_id"))

def verificar_usuario_e2e(usuario: dict):

    if not settings.E2E_TRANSACTION_ENABLED:
        return

    rol = usuario.get("role")

    if rol == "Administrador":

        correo_autorizado = (
            settings.E2E_TRANSACTION_ADMIN_EMAIL
            .strip()
            .lower()
        )

        correo_usuario = (
            str(usuario.get("email") or "")
            .strip()
            .lower()
        )

        if correo_autorizado and correo_usuario == correo_autorizado:
            return

    elif rol == "Cliente":

        verificar_cliente_e2e(
            usuario.get("client_id")
        )

        return

    raise HTTPException(
        status_code=403,
        detail=(
            "Usuario no autorizado para "
            "la ejecucion de pruebas E2E."
        ),
    )


def verificar_recurso_e2e(request, tipo, identificador):
    if not settings.E2E_TRANSACTION_ENABLED:
        return
    from sqlalchemy import select
    repo = request.app.state.reservas_repo
    r = repo.reservaciones
    p = repo.paquetes
    consulta = select(r.c.id_cliente, p.c.clave).join(p, r.c.id_paquete == p.c.id_paquete)
    if tipo == "reservacion":
        consulta = consulta.where(r.c.id_reservacion == identificador)
    else:
        galerias = request.app.state.galerias_repo
        tabla = galerias.galerias if tipo == "galeria" else galerias.entregas
        columna = tabla.c.id_galeria if tipo == "galeria" else tabla.c.id_entrega
        consulta = consulta.join(tabla, tabla.c.id_reservacion == r.c.id_reservacion).where(columna == identificador)
    with repo.engine.connect() as conexion:
        fila = conexion.execute(consulta).first()
    if fila is None:
        raise HTTPException(403, "Recurso E2E no autorizado.")
    verificar_cliente_e2e(fila[0])
    verificar_paquete_e2e(fila[1])

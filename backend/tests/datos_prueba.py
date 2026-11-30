import os


def obtener_datos_cliente():
    """Obtiene la identidad permanente del cliente E2E."""

    datos = {
        "name": os.getenv("E2E_CLIENT_NAME", "").strip(),
        "email": os.getenv("E2E_CLIENT_EMAIL", "").strip().lower(),
        "phone": os.getenv("E2E_CLIENT_PHONE", "").strip(),
        "address": os.getenv("E2E_CLIENT_ADDRESS", "").strip(),
    }

    if not all(datos.values()):
        raise RuntimeError(
            "Faltan los datos permanentes del cliente "
            "en el archivo .env.e2e"
        )

    if not datos["email"].startswith("e2e-"):
        raise RuntimeError(
            "El correo no corresponde a un cliente E2E."
        )

    if not datos["email"].endswith("@example.com"):
        raise RuntimeError(
            "El dominio del correo de prueba no es valido."
        )

    return datos


def verificar_identidad(cliente, datos):
    """Impide modificar accidentalmente un cliente real."""

    id_configurado = os.getenv("E2E_CLIENT_ID", "").strip()

    if id_configurado:
        if cliente["id"] != int(id_configurado):
            raise RuntimeError(
                "El ID del cliente no coincide con el autorizado."
            )

    if cliente["email"].lower() != datos["email"]:
        raise RuntimeError(
            "El correo del cliente no coincide."
        )

    if cliente["phone"] != datos["phone"]:
        raise RuntimeError(
            "El telefono del cliente no coincide."
        )

    return cliente


def buscar_cliente(api):
    """Busca el cliente permanente, incluso si esta inactivo."""

    datos = obtener_datos_cliente()

    respuesta = api.get(
        "/api/clientes/buscar",
        params={"correo": datos["email"]},
    )

    if respuesta.status_code == 404:
        return None

    respuesta.raise_for_status()

    cliente = respuesta.json()

    return verificar_identidad(cliente, datos)


def preparar_cliente(api, permitir_creacion=False):
    """
    Recupera el cliente permanente.
    Solo permite crearlo cuando se autoriza expresamente.
    """

    datos = obtener_datos_cliente()

    cliente = buscar_cliente(api)

    if cliente is None:

        if os.getenv("E2E_CLIENT_ID", "").strip():
            raise RuntimeError(
                "El cliente permanente configurado no existe. "
                "Se cancela la prueba para evitar duplicados."
            )

        if not permitir_creacion:
            raise RuntimeError(
                "La creacion inicial no esta autorizada."
            )

        respuesta = api.post(
            "/api/clientes",
            json=datos,
        )

        assert respuesta.status_code == 201

        cliente = verificar_identidad(
            respuesta.json(),
            datos,
        )

        print(
            f"[DATOS] Cliente creado por primera vez: "
            f"ID {cliente['id']}"
        )

        return cliente, "CREAR"

    cliente_id = cliente["id"]

    if cliente["active"] is False:

        respuesta = api.patch(
            f"/api/clientes/{cliente_id}/reactivar"
        )

        assert respuesta.status_code == 200

        assert respuesta.json()["active"] is True

        print(
            f"[DATOS] Cliente existente reactivado: "
            f"ID {cliente_id}"
        )

        operacion = "REACTIVAR"

    else:

        print(
            f"[DATOS] Cliente existente recuperado: "
            f"ID {cliente_id}"
        )

        operacion = "REUTILIZAR"

    cliente = buscar_cliente(api)

    assert cliente is not None
    assert cliente["active"] is True

    # Restaurar los datos originales si una prueba
    # anterior los modifico.

    cambios = {
        campo: valor
        for campo, valor in datos.items()
        if cliente.get(campo) != valor
    }

    if cambios:

        respuesta = api.patch(
            f"/api/clientes/{cliente_id}",
            json=cambios,
        )

        assert respuesta.status_code == 200

        print("[DATOS] Datos originales restaurados")

    cliente = buscar_cliente(api)

    assert cliente["active"] is True

    return cliente, operacion


def finalizar_cliente(api):
    """
    Restaura los datos originales e inactiva
    exclusivamente al cliente permanente.
    """

    datos = obtener_datos_cliente()

    cliente = buscar_cliente(api)

    if cliente is None:
        return

    cliente_id = cliente["id"]

    if cliente["active"] is False:

        print(
            f"[LIMPIEZA] Cliente ID {cliente_id} "
            "ya se encuentra inactivo."
        )

        return

    try:

        cambios = {
            campo: valor
            for campo, valor in datos.items()
            if cliente.get(campo) != valor
        }

        if cambios:

            respuesta = api.patch(
                f"/api/clientes/{cliente_id}",
                json=cambios,
            )

            assert respuesta.status_code == 200

            print("[LIMPIEZA] Datos originales restaurados")

    finally:

        respuesta = api.patch(
            f"/api/clientes/{cliente_id}/inactivar"
        )

        assert respuesta.status_code == 200

        cliente = buscar_cliente(api)

        assert cliente is not None
        assert cliente["id"] == cliente_id
        assert cliente["active"] is False

        print(
            f"[LIMPIEZA] Cliente ID {cliente_id} "
            "inactivado correctamente."
        )


def obtener_datos_paquete():
    """Obtiene los datos del paquete permanente E2E."""

    import re

    clave = os.getenv(
        "E2E_PACKAGE_KEY", ""
    ).strip()

    nombre = os.getenv(
        "E2E_PACKAGE_NAME", ""
    ).strip()

    descripcion = os.getenv(
        "E2E_PACKAGE_DESCRIPTION", ""
    ).strip()

    precio = os.getenv(
        "E2E_PACKAGE_PRICE_CENTS", ""
    ).strip()

    if not all([
        clave,
        nombre,
        descripcion,
        precio,
    ]):
        raise RuntimeError(
            "Faltan los datos del paquete permanente."
        )

    if not clave.startswith("e2e-"):
        raise RuntimeError(
            "La clave no corresponde a un paquete E2E."
        )

    if not re.fullmatch(
        r"[a-z0-9]+(?:-[a-z0-9]+)*",
        clave,
    ):
        raise RuntimeError(
            "La clave del paquete no es valida."
        )

    if not 2 <= len(clave) <= 40:
        raise RuntimeError(
            "Longitud de clave incorrecta."
        )

    if not nombre.startswith("Paquete E2E"):
        raise RuntimeError(
            "El nombre no corresponde a un paquete E2E."
        )

    if not 3 <= len(nombre) <= 120:
        raise RuntimeError(
            "Longitud de nombre incorrecta."
        )

    if len(descripcion) > 500:
        raise RuntimeError(
            "Descripcion demasiado extensa."
        )

    if not precio.isdigit() or int(precio) <= 0:
        raise RuntimeError(
            "El precio debe ser un entero positivo."
        )

    return {
        "clave": clave,
        "nombre": nombre,
        "descripcion": descripcion,
        "precio_centavos": int(precio),
    }


def buscar_paquete(api):
    """Busca el paquete permanente, activo o inactivo."""

    datos = obtener_datos_paquete()

    respuesta = api.get(
        "/api/paquetes/administracion"
    )

    respuesta.raise_for_status()

    coincidencias = [
        paquete
        for paquete in respuesta.json()
        if paquete["id"] == datos["clave"]
    ]

    if not coincidencias:
        return None

    if len(coincidencias) != 1:
        raise RuntimeError(
            "Se encontraron paquetes duplicados."
        )

    paquete = coincidencias[0]

    if not paquete["name"].startswith("Paquete E2E"):
        raise RuntimeError(
            "El paquete encontrado no tiene "
            "una identidad E2E autorizada."
        )

    return paquete


def verificar_datos_paquete(paquete):
    """Comprueba los datos originales del paquete."""

    datos = obtener_datos_paquete()

    assert paquete is not None, (
        "No se encontro el paquete permanente."
    )

    equivalencias = {
        "id": "clave",
        "name": "nombre",
        "description": "descripcion",
        "price_cents": "precio_centavos",
    }

    for campo_api, campo_config in equivalencias.items():

        valor_real = paquete.get(campo_api)
        valor_esperado = datos[campo_config]

        assert valor_real == valor_esperado, (
            f"\nIdentidad del paquete incorrecta."
            f"\nCampo: {campo_api}"
            f"\nValor en API: {valor_real!r}"
            f"\nValor esperado: {valor_esperado!r}"
        )

    return paquete


def finalizar_paquete(api):
    """
    Restaura los datos originales e inactiva
    exclusivamente el paquete permanente E2E.
    """

    if os.getenv(
        "E2E_ALLOW_WRITES", "false"
    ).lower() != "true":
        raise RuntimeError(
            "Las escrituras no estan autorizadas."
        )

    datos = obtener_datos_paquete()

    paquete = buscar_paquete(api)

    if paquete is None:
        return

    clave = datos["clave"]

    ruta = f"/api/paquetes/{clave}"

    cambios = {}

    equivalencias = {
        "nombre": "name",
        "descripcion": "description",
        "precio_centavos": "price_cents",
    }

    for campo, respuesta in equivalencias.items():

        if paquete[respuesta] != datos[campo]:

            cambios[campo] = datos[campo]

    try:

        if cambios:

            if not paquete["active"]:

                respuesta = api.patch(
                    f"{ruta}/reactivar"
                )

                respuesta.raise_for_status()

            respuesta = api.patch(
                ruta,
                json=cambios,
            )

            respuesta.raise_for_status()

            print(
                "[LIMPIEZA] Datos originales "
                "del paquete restaurados"
            )

    finally:

        paquete = buscar_paquete(api)

        assert paquete is not None

        if paquete["active"]:

            respuesta = api.patch(
                f"{ruta}/inactivar"
            )

            respuesta.raise_for_status()

        paquete = buscar_paquete(api)

        verificar_datos_paquete(paquete)

        assert paquete["active"] is False

        print(
            f"[LIMPIEZA] Paquete {clave} "
            "inactivado correctamente"
        )

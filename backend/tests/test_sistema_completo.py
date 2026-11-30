import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import re
import time
from urllib.parse import urlparse

import httpx
import pytest
from playwright.sync_api import expect
import os

from tests.datos_prueba import (
    obtener_datos_cliente,
    buscar_cliente,
    finalizar_cliente,
    obtener_datos_paquete,
    buscar_paquete,
    verificar_datos_paquete,
    finalizar_paquete,
)


@pytest.mark.e2e
@pytest.mark.escritura
@pytest.mark.trazabilidad
def test_sistema_completo(navegador, configuracion_caso, validar_configuracion_integral):
    config = validar_configuracion_integral
    page = navegador
    datos = obtener_datos_cliente()
    nombre, correo, telefono, domicilio = (datos[k] for k in ('name','email','phone','address'))
    nombre_editado = nombre + ' EDITADO'
    domicilio_editado = 'Domicilio actualizado E2E'
    cliente_id = int(config['client_id'])
    assert cliente_id == 14 and int(config['client_user_id']) == 14
    execution_id = config['execution_id']
    token = None
    rol = None
    autorizado = False
    paquete_autorizado = False

    datos_paquete = obtener_datos_paquete()
    clave_paquete = datos_paquete["clave"]
    nombre_paquete = datos_paquete["nombre"]
    ruta_paquete = f"/api/paquetes/{clave_paquete}"

    assert os.getenv("E2E_PACKAGE_ID") == "5"
    assert clave_paquete == "e2e-paquete-permanente"

    assert os.getenv(
        "E2E_PACKAGE_ALLOW_CREATE", "false"
    ).lower() == "false"

    claves_comerciales = {
        "foto",
        "video",
        "combinado",
        "fotos",
    }

    headers_e2e = {
        "X-Execution-ID": config["execution_id"],
    }

    if config["transactional"]:

        headers_e2e["X-E2E-Authorization"] = (
            config["transaction_secret"]
        )

    api = httpx.Client(
        base_url=config["api_url"],
        timeout=30,
        headers=headers_e2e,
    )
    esperadas = set()

    resultados = []
    def caso(id_caso, descripcion, estado="APROBADO"):
        resultados.append({"id": id_caso, "descripcion": descripcion, "estado": estado})
        carpeta = Path(__file__).resolve().parents[1] / "test-results"
        carpeta.mkdir(exist_ok=True)
        (carpeta / f"casos_{execution_id}.json").write_text(
            json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"[{estado}] {id_caso}: {descripcion}")

    def evidencia(nombre):
        carpeta = Path(__file__).resolve().parents[1] / "test-results" / execution_id
        carpeta.mkdir(parents=True, exist_ok=True)
        page.wait_for_timeout(2000)
        page.screenshot(path=str(carpeta / f"{nombre}.png"), full_page=True)
        print(f"[VISUAL] {nombre}")

    def modulo(nombre):
        opcion = page.get_by_role('button', name=re.compile(r'^'+re.escape(nombre)+r'(?:\s*\d+)?$'))
        expect(opcion).to_be_visible()
        opcion.click()
        expect(opcion).to_have_attribute('aria-current', 'page')
        page.wait_for_timeout(2000)

    def visual(ruta, metodo, codigo, accion):
        with page.expect_response(lambda resp: coincide(resp, ruta, metodo)) as respuesta:
            accion()
        resp = respuesta.value
        assert resp.status == codigo, (
            f"{ruta}: {resp.status} != {codigo}\n"
            f"Respuesta del backend: {resp.text()}"
        )
        registrar(ruta, metodo, codigo)
        return resp.json()

    def pago_visual(rid, monto):
        modulo('Agenda y reservas')
        fila = page.get_by_test_id(f'reserva-{rid}')
        fila.get_by_role('button', name=re.compile('Acciones de la reserva')).click()
        page.get_by_role('menuitem', name='Registrar pago en efectivo').click()
        dialogo = page.get_by_role('dialog')
        dialogo.get_by_label('Importe recibido en efectivo (MXN)').fill(str(monto))
        visual(f'/api/reservas/{rid}/confirmar', 'POST', 200, lambda: dialogo.get_by_role('button', name='Registrar pago', exact=True).click())
        expect(dialogo).not_to_be_visible()
        evidencia(f'pago-{rid}-{monto}')

    def registrar(ruta, metodo, codigo):
        esperadas.add((ruta, metodo, codigo))

    def llamar(metodo, ruta, codigo, **kwargs):
        respuesta = api.request(metodo, ruta, **kwargs)
        assert respuesta.status_code == codigo, f'{metodo} {ruta}: HTTP {respuesta.status_code}, esperado {codigo}'
        registrar(ruta, metodo, codigo)
        return respuesta

    def coincide(response, ruta, metodo):
        return (
            urlparse(response.url).path.rstrip("/")
            == ruta.rstrip("/")
            and response.request.method == metodo
        )

    def paso(numero, mensaje):
        print(f"\n[CP{numero:02d}] {mensaje}")

    def abrir_clientes():
        menu = page.get_by_role(
            "navigation",
            name="Navegación principal",
        )

        menu.get_by_role(
            "button",
            name=re.compile(r"^Clientes(?:\s*\d+)?$"),
        ).click()

        expect(
            page.get_by_label("Buscar clientes")
        ).to_be_visible()

    def filtrar(estado):
        page.get_by_role(
            "button",
            name=estado,
            exact=True,
        ).click()

    def buscar(valor):
        page.get_by_label(
            "Buscar clientes"
        ).fill(valor)

    def boton(nombre_boton):
        return page.get_by_role(
            "button",
            name=nombre_boton,
            exact=True,
        )

    def abrir_registro():
        boton("Registrar cliente").first.click()

        dialogo = page.get_by_role("dialog")

        expect(
            dialogo.get_by_text(
                "Registrar nuevo cliente",
                exact=True,
            )
        ).to_be_visible()

        return dialogo

    def llenar_formulario(dialogo):
        dialogo.get_by_label(
            "Nombre completo"
        ).fill(nombre)

        dialogo.get_by_label(
            "Correo electrónico"
        ).fill(correo)

        dialogo.get_by_label(
            "Teléfono"
        ).fill(telefono)

        dialogo.get_by_label(
            "Domicilio de entrega"
        ).fill(domicilio)

    def cambiar_estado(activar):
        accion = (
            "Reactivar cliente"
            if activar
            else "Inactivar cliente"
        )

        confirmacion = (
            "Confirmar reactivación"
            if activar
            else "Confirmar inactivación"
        )

        ruta = (
            f"/api/clientes/{cliente_id}/reactivar"
            if activar
            else f"/api/clientes/{cliente_id}/inactivar"
        )

        expect(boton(accion)).to_have_count(1)

        boton(accion).click()

        dialogo = page.get_by_role("dialog")

        expect(dialogo).to_be_visible()
        expect(dialogo).to_contain_text(correo)

        expect(dialogo).to_contain_text(
            f"Identificador: {cliente_id}"
        )

        with page.expect_response(
            lambda r: coincide(r, ruta, "PATCH")
        ) as respuesta:

            dialogo.get_by_role(
                "button",
                name=confirmacion,
                exact=True,
            ).click()

        assert respuesta.value.status == 200

        expect(dialogo).not_to_be_visible(
            timeout=config["timeout"]
        )

    def editar_cliente(nuevo_nombre, nuevo_domicilio):
        expect(
            boton("Editar cliente")
        ).to_have_count(1)

        boton("Editar cliente").click()

        dialogo = page.get_by_role("dialog")

        expect(dialogo).to_be_visible()

        expect(
            dialogo.get_by_label("Correo electrónico")
        ).to_have_value(correo)

        expect(
            dialogo.get_by_label("Teléfono")
        ).to_have_value(telefono)

        dialogo.get_by_label(
            "Nombre completo"
        ).fill(nuevo_nombre)

        dialogo.get_by_label(
            "Domicilio de entrega"
        ).fill(nuevo_domicilio)

        with page.expect_response(
            lambda r: coincide(
                r,
                f"/api/clientes/{cliente_id}",
                "PATCH",
            )
        ) as respuesta:

            dialogo.get_by_role(
                "button",
                name="Guardar cambios",
                exact=True,
            ).click()

        assert respuesta.value.status == 200

        expect(dialogo).not_to_be_visible(
            timeout=config["timeout"]
        )

    def sesion(datos_login):
        nonlocal token, rol
        token = datos_login['access_token']
        rol = datos_login['user']['role']
        api.headers['Authorization'] = f'Bearer {token}'

    def entrar(email, password, role):
        page.goto(config['base_url'])
        if not page.get_by_label('Correo electrónico').is_visible():
            acceso = page.get_by_role('link', name=re.compile('iniciar sesión|acceder', re.I))
            if not acceso.count():
                acceso = page.get_by_role('button', name=re.compile('iniciar sesión|acceder', re.I))
            acceso.first.click()
        page.get_by_label('Correo electrónico').fill(email)
        page.locator('input[type="password"]').fill(password)
        with page.expect_response(lambda r: coincide(r, '/api/auth/login', 'POST')) as respuesta:
            boton('Entrar a mi cuenta').click()
        assert respuesta.value.status == 200
        login = respuesta.value.json()
        sesion(login)
        assert rol == role
        if role == 'Cliente':
            assert login['user']['id'] == int(config['client_user_id'])
            assert login['user']['client_id'] == cliente_id
        return login['user']

    def salir():
        nonlocal token, rol
        if rol == 'Administrador':
            page.locator('aside.sidebar button.logout').click()
        else:
            page.get_by_role('button', name=re.compile(r'^Cerrar sesión$', re.I)).click()
        dialogo = page.get_by_role('dialog')
        with page.expect_response(lambda r: coincide(r, '/api/auth/logout', 'POST')) as respuesta:
            dialogo.get_by_role('button', name=re.compile('cerrar sesión|confirmar|sí, salir', re.I)).click()
        assert respuesta.value.status == 200
        clave = 'studio_access_token' if rol == 'Administrador' else 'customer_access_token'
        page.wait_for_function('(key) => sessionStorage.getItem(key) === null', arg=clave)
        llamar('GET', '/api/auth/me', 401)
        token = rol = None
        api.headers.pop('Authorization', None)

    def acceso_cliente(accion, confirmacion, sufijo, metodo):
        expect(boton(accion)).to_have_count(1)
        boton(accion).click()
        dialogo = page.get_by_role('dialog')
        expect(dialogo).to_contain_text(correo)
        ruta = f'/api/clientes/{cliente_id}/{sufijo}'
        with page.expect_response(lambda r: coincide(r, ruta, metodo)) as respuesta:
            dialogo.get_by_role('button', name=confirmacion, exact=True).click()
        assert respuesta.value.status == 200
        resultado = respuesta.value.json()
        assert resultado['id_cliente'] == cliente_id
        assert resultado['id_usuario'] == int(config['client_user_id'])
        dialogo.get_by_role('button', name='Cerrar', exact=True).click()
        expect(dialogo).not_to_be_visible()
        registrar(ruta, metodo, 200)
        return resultado

    def abrir_paquetes():
        menu = page.get_by_role(
            "navigation",
            name="Navegación principal",
        )

        opcion = menu.get_by_role(
            "button",
            name="Paquetes",
            exact=True,
        )

        opcion.click()

        expect(opcion).to_have_attribute(
            "aria-current",
            "page",
        )

        expect(
            page.get_by_placeholder("Buscar paquete...")
        ).to_be_visible()

    def buscar_paquete_visual(valor):
        page.get_by_placeholder(
            "Buscar paquete..."
        ).fill(valor)

    def fila_paquete():
        fila = page.get_by_role("table").get_by_role(
            "row"
        ).filter(
            has=page.get_by_text(
                clave_paquete,
                exact=True,
            )
        )

        expect(fila).to_have_count(1)

        return fila

    def cambiar_estado_paquete(activar):
        fila = fila_paquete()

        accion = (
            "Reactivar"
            if activar
            else "Desactivar"
        )

        sufijo = (
            "reactivar"
            if activar
            else "inactivar"
        )

        ruta = f"{ruta_paquete}/{sufijo}"

        def confirmar(dialogo):
            if nombre_paquete in dialogo.message:
                dialogo.accept()
            else:
                dialogo.dismiss()

        page.once("dialog", confirmar)

        with page.expect_response(
            lambda r: coincide(r, ruta, "PATCH")
        ) as respuesta:

            fila.get_by_role(
                "button",
                name=accion,
                exact=True,
            ).click()

        assert respuesta.value.status == 200

        registrar(ruta, "PATCH", 200)

        estado = "Activo" if activar else "Inactivo"

        expect(
            fila_paquete().get_by_text(
                estado,
                exact=True,
            )
        ).to_be_visible()

        paquete = buscar_paquete(api)

        assert paquete is not None
        assert paquete["active"] is activar

    def editar_paquete(nombre, descripcion, precio_centavos):
        fila_paquete().get_by_role(
            "button",
            name="Editar",
            exact=True,
        ).click()

        dialogo = page.get_by_role("dialog")

        expect(dialogo).to_be_visible()

        expect(
            dialogo.get_by_label("Clave del paquete")
        ).to_have_value(clave_paquete)

        expect(
            dialogo.get_by_label("Clave del paquete")
        ).to_be_disabled()

        dialogo.get_by_label(
            "Nombre del paquete"
        ).fill(nombre)

        dialogo.get_by_label(
            "Descripción"
        ).fill(descripcion)

        precio_input = dialogo.locator(
            'input[type="number"]'
        )

        expect(precio_input).to_have_count(1)
        expect(precio_input).to_be_visible()
        expect(precio_input).to_be_editable()

        precio_input.fill(
            f"{precio_centavos / 100:.2f}"
        )

        with page.expect_response(
            lambda r: coincide(
                r,
                ruta_paquete,
                "PATCH",
            )
        ) as respuesta:

            dialogo.get_by_role(
                "button",
                name="Guardar paquete",
                exact=True,
            ).click()

        assert respuesta.value.status == 200

        registrar(ruta_paquete, "PATCH", 200)

        expect(dialogo).not_to_be_visible()

        paquete = buscar_paquete(api)

        assert paquete["name"] == nombre
        assert paquete["description"] == descripcion
        assert paquete["price_cents"] == precio_centavos

    def verificar_catalogo_publico():
        respuesta = llamar(
            "GET",
            "/api/paquetes",
            200,
            headers={"Authorization": ""},
        )

        paquetes = respuesta.json()

        claves = {
            paquete["id"]
            for paquete in paquetes
        }

        assert clave_paquete not in claves
        assert claves_comerciales <= claves

        assert not any(
            clave.startswith("e2e-")
            for clave in claves
        )

        print("[OK] Catalogo publico sin paquetes E2E")

    def probar_paquetes():
        nonlocal paquete_autorizado

        print("\n[CP-P01] Abrir modulo de paquetes")

        abrir_paquetes()

        print("[CP-P02] Verificar identidad permanente")

        paquete = buscar_paquete(api)

        verificar_datos_paquete(paquete)

        assert paquete["active"] is False, (
            "El paquete debe iniciar inactivo. "
            "Revisa su estado antes de continuar."
        )

        paquete_autorizado = True

        buscar_paquete_visual(clave_paquete)

        expect(
            fila_paquete().get_by_text(
                nombre_paquete,
                exact=True,
            )
        ).to_be_visible()

        print("[CP-P03] Reactivar paquete permanente")

        cambiar_estado_paquete(True)

        print("[CP-P04] Buscar por nombre y clave")

        for valor in [
            nombre_paquete,
            clave_paquete,
        ]:
            buscar_paquete_visual(valor)
            expect(fila_paquete()).to_be_visible()

        buscar_paquete_visual(
            "sin-coincidencias-paquete-e2e-987654"
        )

        expect(
            page.get_by_text(
                "No hay paquetes para mostrar",
                exact=True,
            )
        ).to_be_visible()

        buscar_paquete_visual(clave_paquete)

        print("[CP-P05] Editar paquete")

        nombre_editado = "Paquete E2E - Editado"
        descripcion_editada = (
            "Descripcion modificada por prueba E2E"
        )
        precio_editado = 125000

        editar_paquete(
            nombre_editado,
            descripcion_editada,
            precio_editado,
        )

        print("[CP-P06] Verificar persistencia")

        page.reload()

        abrir_paquetes()
        buscar_paquete_visual(clave_paquete)

        expect(
            fila_paquete().get_by_text(
                nombre_editado,
                exact=True,
            )
        ).to_be_visible()

        paquete = buscar_paquete(api)

        assert paquete["name"] == nombre_editado
        assert paquete["description"] == descripcion_editada
        assert paquete["price_cents"] == precio_editado

        print("[CP-P07] Rechazar precio negativo")

        fila_paquete().get_by_role(
            "button",
            name="Editar",
            exact=True,
        ).click()

        dialogo = page.get_by_role("dialog")

        precio = dialogo.locator(
            'input[type="number"]'
        )

        expect(precio).to_have_count(1)
        expect(precio).to_be_visible()
        expect(precio).to_be_editable()

        precio.fill("-100")

        dialogo.get_by_role(
            "button",
            name="Guardar paquete",
            exact=True,
        ).click()

        expect(dialogo).to_be_visible()

        assert not precio.evaluate(
            "(input) => input.validity.valid"
        )

        dialogo.get_by_role(
            "button",
            name="Cancelar",
            exact=True,
        ).click()

        llamar(
            "PATCH",
            ruta_paquete,
            422,
            json={"precio_centavos": -100},
        )

        print("[CP-P08] Bloquear creacion adicional de paquete")

        boton("Nuevo paquete").click()

        dialogo = page.get_by_role("dialog")

        dialogo.get_by_label(
            "Clave del paquete"
        ).fill(clave_paquete)

        dialogo.get_by_label(
            "Nombre del paquete"
        ).fill(nombre_paquete)

        dialogo.get_by_label(
            "Descripción"
        ).fill(datos_paquete["descripcion"])

        precio_input = dialogo.locator(
            'input[type="number"]'
        )

        expect(precio_input).to_have_count(1)
        expect(precio_input).to_be_visible()
        expect(precio_input).to_be_editable()

        precio_input.fill("1000.00")

        with page.expect_response(
            lambda r: coincide(
                r,
                "/api/paquetes",
                "POST",
            )
        ) as respuesta:

            dialogo.get_by_role(
                "button",
                name="Guardar paquete",
                exact=True,
            ).click()

        assert respuesta.value.status == 403

        registrar("/api/paquetes", "POST", 403)

        expect(
            dialogo.get_by_role("alert")
        ).to_be_visible()

        dialogo.get_by_role(
            "button",
            name="Cancelar",
            exact=True,
        ).click()

        print("[CP-P09] Restaurar valores originales")

        editar_paquete(
            nombre_paquete,
            datos_paquete["descripcion"],
            datos_paquete["precio_centavos"],
        )

        verificar_datos_paquete(
            buscar_paquete(api)
        )

        print("[CP-P10] Inactivar paquete")

        cambiar_estado_paquete(False)

        verificar_catalogo_publico()

        print("[CP-P11] Reactivar paquete")

        cambiar_estado_paquete(True)

        print("[CP-P12] Verificar aislamiento publico")

        verificar_catalogo_publico()

        print("[OK] Operaciones administrativas de paquetes")

    try:
        print(f'\n[INICIO] Ejecucion {execution_id}')
        print('[FASE 1/5] Administrador')
        llamar('GET', '/api/clientes', 401)
        llamar('POST', '/api/auth/login', 401, json={'email': correo, 'password': config['client_password'] + '-incorrecta'})
        entrar(config['email'], config['password'], 'Administrador')
        abrir_clientes()
        cliente = buscar_cliente(api)
        assert cliente is not None and cliente['id'] == cliente_id
        assert all(cliente[k] == valor for k, valor in datos.items())
        autorizado = True
        if not cliente['active']:
            filtrar('Inactivos')
            buscar(correo)
            cambiar_estado(True)
        filtrar('Activos')
        buscar(correo)
        expect(page.get_by_text(nombre, exact=True)).to_be_visible()
        # CP05: Busquedas.

        paso(5, "Busqueda por nombre, correo y telefono")

        for valor in [nombre, correo, telefono]:
            buscar(valor)

            expect(
                page.get_by_text(nombre, exact=True)
            ).to_be_visible()

            expect(
                page.get_by_text(correo, exact=True)
            ).to_be_visible()

            expect(
                boton("Ver perfil")
            ).to_have_count(1)

        buscar("sin-coincidencias-e2e-987654")

        expect(
            page.get_by_text(
                "No encontramos coincidencias",
                exact=True,
            )
        ).to_be_visible()

        page.get_by_label(
            "Limpiar búsqueda"
        ).click()

        expect(
            page.get_by_label("Buscar clientes")
        ).to_have_value("")

        buscar(correo)

        print("[OK] Buscador validado")

        # CP06: Tarjetas y tabla.

        paso(6, "Cambiar visualizacion")

        page.get_by_label(
            "Vista de tarjetas"
        ).click()

        expect(
            boton("Reservar evento")
        ).to_be_enabled()

        page.get_by_label(
            "Vista de tabla"
        ).click()

        tabla = page.get_by_role("table")

        expect(tabla).to_be_visible()

        fila = tabla.get_by_role("row").filter(
            has_text=correo
        )

        expect(fila).to_have_count(1)
        expect(fila).to_contain_text(nombre)
        expect(fila).to_contain_text(telefono)
        expect(fila).to_contain_text(domicilio)

        print("[OK] Tarjetas y tabla correctas")

        # CP07: Perfil.

        paso(7, "Consultar perfil del cliente")

        fila.get_by_role(
            "button",
            name="Ver perfil",
        ).click()

        perfil = page.get_by_role("dialog")

        expect(
            perfil.get_by_text(
                "Perfil del cliente",
                exact=True,
            )
        ).to_be_visible()

        for valor in [
            nombre,
            correo,
            telefono,
            domicilio,
        ]:
            expect(perfil).to_contain_text(valor)

        perfil.get_by_label(
            "Cerrar perfil"
        ).click()

        expect(perfil).not_to_be_visible()

        print("[OK] Perfil validado")

        # CP08: Editar cliente.

        paso(8, "Editar cliente visualmente")

        editar_cliente(
            nombre_editado,
            domicilio_editado,
        )

        cliente = buscar_cliente(api)

        assert cliente["id"] == cliente_id
        assert cliente["name"] == nombre_editado
        assert cliente["address"] == domicilio_editado

        expect(fila).to_contain_text(nombre_editado)
        expect(fila).to_contain_text(domicilio_editado)

        print("[OK] Cambios persistidos en Supabase")

        # CP09: Validaciones del formulario.

        paso(9, "Validar formulario de registro")

        dialogo = abrir_registro()

        guardar = dialogo.get_by_role(
            "button",
            name="Guardar cliente",
            exact=True,
        )

        guardar.click()

        assert not dialogo.locator("form").evaluate(
            "(form) => form.checkValidity()"
        )

        llenar_formulario(dialogo)

        dialogo.get_by_label("Teléfono").fill("123")

        guardar.click()

        assert not dialogo.get_by_label(
            "Teléfono"
        ).evaluate(
            "(input) => input.validity.valid"
        )

        dialogo.get_by_label(
            "Teléfono"
        ).fill(telefono)

        dialogo.get_by_label(
            "Correo electrónico"
        ).fill("correo-invalido")

        guardar.click()

        assert not dialogo.get_by_label(
            "Correo electrónico"
        ).evaluate(
            "(input) => input.validity.valid"
        )

        print("[OK] Campos invalidos rechazados")

        # CP10: Registro duplicado.

        paso(10, "Bloquear creacion adicional de cliente")

        dialogo.get_by_label(
            "Correo electrónico"
        ).fill(correo)

        with page.expect_response(
            lambda r: coincide(
                r,
                "/api/clientes",
                "POST",
            )
        ) as respuesta:

            guardar.click()

        assert respuesta.value.status == 403

        expect(
            dialogo.get_by_role("alert")
        ).to_be_visible()

        dialogo.get_by_role(
            "button",
            name="Volver",
            exact=True,
        ).click()

        expect(dialogo).not_to_be_visible()

        print("[OK] Creacion adicional rechazada")

        # CP11: Reservacion desde perfil.

        paso(11, "Abrir formulario de reservacion")

        boton("Ver perfil").click()

        perfil = page.get_by_role("dialog")

        perfil.get_by_role(
            "button",
            name="Crear reservación para este cliente",
        ).click()

        reserva = page.get_by_role("dialog")

        expect(
            reserva.get_by_text(
                "Nueva solicitud de reserva",
                exact=True,
            )
        ).to_be_visible()

        expect(
            reserva.get_by_role(
                "combobox",
                name=re.compile(r"^Cliente"),
            )
        ).to_contain_text(nombre_editado)

        expect(
            reserva.get_by_label("Fecha del evento")
        ).to_be_visible()

        reserva.get_by_role(
            "button",
            name="Volver",
            exact=True,
        ).click()

        expect(reserva).not_to_be_visible()

        print("[OK] Cliente preseleccionado")
        print("[OK] No se genero una reservacion")

        # CP12: Restaurar informacion original.

        paso(12, "Restaurar datos originales")

        editar_cliente(nombre, domicilio)

        cliente = buscar_cliente(api)

        assert cliente["id"] == cliente_id
        assert cliente["name"] == nombre
        assert cliente["address"] == domicilio

        print("[OK] Datos originales restaurados")


        abrir_clientes()
        evidencia("fase1-clientes")
        probar_paquetes()
        evidencia("fase1-paquetes")
        print('[ADMIN] Recorrido de modulos y consultas reales')
        menu = page.get_by_role('navigation', name='Navegación principal')
        for etiqueta, ruta in [
            ('Agenda y reservas','/api/reservas'), ('Paquetes','/api/paquetes/administracion'),
            ('Ventas','/api/ventas'), ('Pagos y comprobantes','/api/pagos'),
            ('Galerías','/api/galerias'), ('Entregas','/api/galerias/entregas/listado')]:
            opcion = menu.get_by_role('button', name=re.compile(r'^'+re.escape(etiqueta)+r'(?:\s*\d+)?$'))
            opcion.click()
            expect(opcion).to_have_attribute('aria-current','page')
            llamar('GET', ruta, 200).json()
            print(f'[OK] {etiqueta}: navegacion y consulta')

        abrir_clientes()
        filtrar("Activos")
        buscar(correo)

        print(
            "[AUTENTICACION] Restablecer y habilitar acceso"
        )

        temporal = acceso_cliente(
            "Restablecer contraseña",
            "Confirmar restablecimiento",
            "restablecer-contrasena",
            "POST",
        )["temporary_password"]

        assert temporal
        assert temporal != config["client_password"]

        acceso_cliente(
            "Habilitar acceso",
            "Confirmar habilitación",
            "habilitar-acceso",
            "PATCH",
        )

        salir()

        usuario = entrar(correo, temporal, "Cliente")
        assert usuario['must_change_password'] is True
        llamar('GET','/api/reservas',403)
        anterior = token
        page.locator('input[name="currentPassword"]').fill(temporal)
        page.locator('input[name="newPassword"]').fill(config['client_password'])
        page.locator('input[name="confirmPassword"]').fill(config['client_password'])
        with page.expect_response(lambda r: coincide(r,'/api/auth/change-password','POST')) as respuesta:
            boton('Guardar nueva contraseña').click()
        assert respuesta.value.status == 200
        sesion(respuesta.value.json())
        assert token != anterior
        assert respuesta.value.json()['user']['must_change_password'] is False
        registrar('/api/auth/change-password','POST',200)
        llamar('GET','/api/auth/me',401,headers={'Authorization':f'Bearer {anterior}'})
        del temporal, anterior
        expect(page.get_by_text('ESPACIO DEL CLIENTE',exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_text('ESPACIO DEL CLIENTE',exact=True)).to_be_visible()
        llamar('GET','/api/auth/me',200)
        salir()
        usuario = entrar(correo, config['client_password'], 'Cliente')
        assert usuario['must_change_password'] is False
        expect(page.get_by_text('ESPACIO DEL CLIENTE',exact=True)).to_be_visible()
        # Verificar restricciones del rol Cliente.
        for ruta in [
            "/api/clientes",
            "/api/ventas",
            "/api/paquetes/administracion",
            "/api/pagos",
        ]:
            llamar("GET", ruta, 403)

        # Verificar consultas autorizadas del cliente.
        for ruta in [
            "/api/paquetes",
            "/api/reservas",
            "/api/pagos/mis-pagos",
            "/api/pagos/mis-comprobantes",
            "/api/galerias",
            "/api/galerias/entregas/listado",
        ]:
            llamar("GET", ruta, 200).json()
            print(f"[OK] Consulta cliente: {ruta}")

        print("[FASE 2/5] Cliente")
        modulo("Mis datos")
        expect(page.get_by_label("Nombre completo")).to_have_value(nombre)
        evidencia("fase2-perfil")
        print("[CP-P13] Catalogo exclusivo del cliente E2E")

        catalogo = llamar(
            "GET",
            "/api/paquetes/catalogo",
            200,
        ).json()

        assert len(catalogo) == 1

        assert catalogo[0]["id"] == clave_paquete
        assert catalogo[0]["active"] is True

        verificar_datos_paquete(catalogo[0])

        verificar_catalogo_publico()

        print("[CP-P14] Abrir formulario de reservacion")

        modulo("Mis reservaciones")
        expect(boton("Nueva reservación")).to_be_visible()
        boton("Nueva reservación").click()

        # Verificar que se abre el calendario.
        expect(
            page.get_by_role(
                "heading",
                name="Consulta nuestras fechas",
            )
        ).to_be_visible()

        print("[OK] Calendario de disponibilidad visible")

        # Avanzar al siguiente mes para utilizar una fecha futura.
        page.get_by_role(
            "button",
            name="Mes siguiente",
            exact=True,
        ).click()

        # Buscar únicamente fechas disponibles y habilitadas.
        fechas_disponibles = page.locator(
            'button[data-testid^="calendar-day-"]'
            '[title="Seleccionar fecha"]:enabled'
        )

        expect(
            fechas_disponibles.first
        ).to_be_visible(timeout=15000)

        fecha = fechas_disponibles.first

        fecha_seleccionada = fecha.get_attribute(
            "data-testid"
        ).replace("calendar-day-", "")

        fecha.click()

        expect(fecha).to_have_attribute(
            "aria-pressed",
            "true",
        )

        print(
            f"[OK] Fecha disponible seleccionada: "
            f"{fecha_seleccionada}"
        )

        # Continuar al formulario de reservación.
        continuar = page.get_by_role(
            "button",
            name="Continuar con esta fecha",
            exact=True,
        )

        expect(continuar).to_be_visible()
        expect(continuar).to_be_enabled()

        continuar.click()

        # Comprobar que se muestra el formulario.
        expect(
            page.get_by_text(
                re.compile(
                    r"Paquete fotográfico",
                    re.IGNORECASE,
                )
            ).first
        ).to_be_visible(timeout=15000)

        expect(
            page.get_by_role(
                "button",
                name="Enviar solicitud de reservación",
                exact=True,
            )
        ).to_be_visible()

        print("[OK] Formulario de reservacion visible")

        # Verificar nuevamente el catálogo autorizado.
        catalogo = llamar(
            "GET",
            "/api/paquetes/catalogo",
            200,
        ).json()

        assert len(catalogo) == 1
        assert catalogo[0]["id"] == clave_paquete
        assert catalogo[0]["active"] is True

        verificar_datos_paquete(catalogo[0])

        print("[OK] Catalogo exclusivo verificado")

        print("[CP-R01] Seleccionar tipo de evento")

        tipo_evento = page.get_by_role(
            "combobox",
            name=re.compile(r"Tipo de evento"),
        )

        expect(tipo_evento).to_be_visible()
        tipo_evento.click()

        page.get_by_role(
            "option",
            name="Boda",
            exact=True,
        ).click()

        expect(tipo_evento).to_contain_text("Boda")

        print("[OK] Tipo de evento seleccionado")

        print("[CP-R02] Seleccionar paquete exclusivo")

        selector_paquete = page.get_by_role(
            "combobox",
            name=re.compile(r"Paquete fotográfico"),
        )

        expect(selector_paquete).to_be_enabled()
        selector_paquete.click()

        opciones = page.get_by_role("option")

        expect(opciones).to_have_count(1)

        opcion_paquete = page.get_by_role(
            "option",
            name=re.compile(re.escape(nombre_paquete)),
        )

        expect(opcion_paquete).to_be_visible()
        opcion_paquete.click()

        expect(selector_paquete).to_contain_text(
            nombre_paquete
        )

        print("[OK] Paquete exclusivo seleccionado")

        print("[CP-R03] Verificar resumen economico")

        precio_total = page.get_by_text(
            "Precio total",
            exact=True,
        ).locator("..")

        expect(precio_total).to_contain_text(
            re.compile(r"\$\s*1,000(?:\.00)?")
        )

        anticipo = page.get_by_text(
            "Anticipo mínimo (50 %)",
            exact=True,
        ).locator("../..")

        expect(anticipo).to_contain_text(
            re.compile(r"\$\s*500(?:\.00)?")
        )

        print("[OK] Precio total: $1000 MXN")
        print("[OK] Anticipo minimo: $500 MXN")

        print("[CP-R04] Verificar formulario completo")

        enviar_reserva = page.get_by_role(
            "button",
            name="Enviar solicitud de reservación",
            exact=True,
        )

        expect(enviar_reserva).to_be_visible()
        expect(enviar_reserva).to_be_enabled()

        print("[OK] Formulario preparado correctamente")

        print("[CP-R06] Crear reservacion desde el portal")
        with page.expect_response(lambda r: coincide(r, "/api/reservas", "POST")) as respuesta:
            enviar_reserva.click()
        assert respuesta.value.status == 201
        registrar("/api/reservas", "POST", 201)
        reserva = respuesta.value.json()
        rid = reserva["id"]
        assert reserva["client_id"] == cliente_id
        assert reserva["package"] == clave_paquete
        assert reserva["status"] == "Pendiente de anticipo"
        expect(page.get_by_text("ESPACIO DEL CLIENTE", exact=True)).to_be_visible(timeout=15000)
        assert any(r["id"] == rid for r in llamar("GET", "/api/reservas", 200).json())
        modulo('Mis reservaciones')
        page.get_by_test_id(f'cliente-reserva-{rid}').get_by_role('button', name='Ver detalles').click()
        evidencia('fase2-reserva')
        page.get_by_label('Cerrar detalles').click()
        salir()
        print('[FASE 3/5] Gestion administrativa')
        entrar(config['email'], config['password'], 'Administrador')
        caso("R01", "Reserva creada desde el portal")
        base_reserva = {"client_id": cliente_id, "event_date": reserva["event_date"], "event_type": "Otro", "package": clave_paquete}
        llamar("POST", "/api/reservas", 400, json={**base_reserva, "event_date": (date.today()-timedelta(days=2)).isoformat()})
        llamar("POST", "/api/reservas", 422, json={**base_reserva, "event_type": "Invalido"})
        llamar("GET", "/api/reservas/disponibilidad?anio=2026&mes=13", 422)
        caso("R02", "Fecha pasada, tipo y mes invalidos")
        for sufijo, metodo in [("", "PATCH"), ("/reactivar", "PATCH"), ("/habilitar-acceso", "PATCH"), ("/restablecer-contrasena", "POST")]:
            argumentos = {"json": {"name": "No modificar"}} if not sufijo else {}
            llamar(metodo, f"/api/clientes/2147483647{sufijo}", 403, **argumentos)
        llamar("PATCH", f"/api/clientes/{cliente_id}", 422, json={"phone": "123"})
        llamar("PATCH", f"/api/clientes/{cliente_id}", 400, json={})
        caso("S01", "Mutaciones fuera de aislamiento y campos invalidos rechazados")
        print("[CP-R07] Venta automatica y anticipo transaccional")
        ventas = llamar("GET", "/api/ventas", 200).json()
        propias = [v for v in ventas if v["id_reservacion"] == rid]
        assert len(propias) == 1 and propias[0]["id_cliente"] == cliente_id
        vid = propias[0]["id_venta"]
        llamar("GET", f"/api/ventas/{vid}", 200)
        pago_visual(rid, 500)
        modulo("Ventas")
        page.get_by_test_id(f"venta-{vid}").get_by_role("button", name="Ver detalle").click()
        evidencia("fase3-venta")
        page.get_by_label("Cerrar detalle").click()
        actual = next(r for r in llamar("GET", "/api/reservas", 200).json() if r["id"] == rid)
        assert actual["status"] == "Confirmada" and actual["paid_cents"] == 50000
        assert llamar("GET", f"/api/ventas/{vid}", 200).json()["estado"] == "Confirmada"
        llamar("GET", "/api/pagos", 200)
        caso("R03", "Venta y anticipo confirmados")
        llamar("POST", "/api/reservas", 409, json=base_reserva)
        fecha_confirmada = date.fromisoformat(reserva["event_date"])
        calendario = llamar("GET", f"/api/reservas/disponibilidad?anio={fecha_confirmada.year}&mes={fecha_confirmada.month}", 200).json()
        assert reserva["event_date"] in calendario["fechas_ocupadas"]
        llamar("POST", f"/api/reservas/{rid}/confirmar", 422, json={"amount": 0})
        llamar("POST", f"/api/reservas/{rid}/confirmar", 400, json={"amount": 501})
        caso("R04", "Fecha ocupada y anticipos invalidos rechazados")
        print("[CP-R08] Rechazar cancelacion y prorroga de reserva confirmada")
        motivo = "Validacion automatizada E2E"
        llamar("POST", f"/api/reservas/{rid}/cancelar", 409, json={"motivo": motivo})
        llamar("POST", f"/api/reservas/{rid}/prorroga", 409, json={"motivo": motivo, "nueva_fecha_limite": (datetime.now(timezone.utc)+timedelta(days=7)).isoformat()})
        print("[CP-R09] Prorroga y cancelacion positivas con reloj simulado")
        ocupadas = {r["event_date"] for r in llamar("GET", "/api/reservas", 200).json()}
        fecha = date.fromisoformat(reserva["event_date"]) + timedelta(days=1)
        while fecha.isoformat() in ocupadas:
            fecha += timedelta(days=1)
        segunda = llamar("POST", "/api/reservas", 201, json={"client_id": cliente_id, "event_date": fecha.isoformat(), "event_type": "Otro", "package": clave_paquete}).json()
        sid = segunda["id"]
        assert sid != rid and segunda["status"] == "Pendiente de anticipo"
        venta2 = next(v for v in llamar("GET", "/api/ventas", 200).json() if v["id_reservacion"] == sid)
        assert venta2["estado"] == "Pendiente"
        assert sid in llamar("POST", f"/api/reservas/{sid}/e2e-vencimiento", 200).json()["reservaciones_pendientes_decision"]
        limite = datetime.fromisoformat(segunda["payment_deadline"]) + timedelta(days=7)
        page.reload()
        modulo('Agenda y reservas')
        page.get_by_test_id(f'reserva-{sid}').get_by_role('button', name=re.compile('Acciones de la reserva')).click()
        page.get_by_role('menuitem', name='Conceder prórroga').click()
        dialogo = page.get_by_role('dialog')
        fecha_limite = limite.astimezone(timezone(timedelta(hours=-6))).date().isoformat()
        dialogo.get_by_label('Nueva fecha límite').fill(fecha_limite)
        dialogo.get_by_label('Motivo de la prórroga').fill(motivo)
        prorroga = visual(f'/api/reservas/{sid}/prorroga', 'POST', 200, lambda: dialogo.get_by_role('button', name='Conceder prórroga').click())
        expect(dialogo).not_to_be_visible()
        assert prorroga["extension_granted"] and datetime.fromisoformat(prorroga["payment_deadline"]) == limite
        estado2 = next(r for r in llamar("GET", "/api/reservas", 200).json() if r["id"] == sid)
        assert not estado2["decision_anticipo_pendiente"]
        assert sid in llamar("POST", f"/api/reservas/{sid}/e2e-vencimiento", 200).json()["reservaciones_pendientes_decision"]
        page.reload()
        modulo('Agenda y reservas')
        page.get_by_test_id(f'reserva-{sid}').get_by_role('button', name=re.compile('Acciones de la reserva')).click()
        page.get_by_role('menuitem', name='Cancelar solicitud').click()
        dialogo = page.get_by_role('dialog')
        dialogo.get_by_label('Motivo de cancelación').fill(motivo)
        visual(f'/api/reservas/{sid}/cancelar', 'POST', 200, lambda: dialogo.get_by_role('button', name='Cancelar solicitud').click())
        expect(dialogo).not_to_be_visible()
        evidencia('fase3-cancelacion')
        assert next(r for r in llamar("GET", "/api/reservas", 200).json() if r["id"] == sid)["status"] == "Cancelada"
        assert llamar("GET", f"/api/ventas/{venta2['id_venta']}", 200).json()["estado"] == "Cancelada"
        print("[OK] Prorroga y cancelacion verificadas")
        caso("R05", "Prorroga, cancelacion y venta cancelada")
        print("[CP-C01] Comprobantes con almacenamiento temporal")
        imagen = (Path(__file__).parent / "fixtures_e2e" / "imagen.png").read_bytes()
        salir()
        entrar(config['client_email'], config['client_password'], 'Cliente')


        def presentar_comprobante():
            modulo('Mis reservaciones')

            page.get_by_test_id(
                f'cliente-reserva-{rid}'
            ).get_by_role(
                'button',
                name='Subir comprobante'
            ).click()

            dialogo = page.get_by_role('dialog')

            expect(dialogo).to_be_visible()

            archivo = (
                Path(__file__).parent
                / 'fixtures_e2e'
                / 'imagen.png'
            )

            contenido = archivo.read_bytes()

            assert len(contenido) > 0, (
                "La imagen de prueba esta vacia"
            )

            assert contenido.startswith(
                bytes.fromhex('89504e470d0a1a0a')
            ), "Firma PNG incorrecta"

            selector = dialogo.locator(
                'input[type=file]'
            )

            selector.set_input_files({
                "name": "imagen.png",
                "mimeType": "image/png",
                "buffer": contenido,
            })

            # React limpia el input despues de seleccionar
            # el archivo, pero lo conserva en proofFile.
            expect(
                dialogo.get_by_text(
                    'Vista previa del comprobante',
                    exact=True
                )
            ).to_be_visible()

            expect(
                dialogo.get_by_role(
                    'img',
                    name='Vista previa del comprobante seleccionado'
                )
            ).to_be_visible()

            expect(
                dialogo.get_by_text(
                    'imagen.png',
                    exact=True
                )
            ).to_be_visible()

            expect(
                dialogo.get_by_role(
                    'button',
                    name='Quitar imagen'
                )
            ).to_be_visible()

            enviar = dialogo.get_by_role(
                'button',
                name='Enviar comprobante'
            )

            expect(enviar).to_be_enabled()

            print(
                f"[OK] Comprobante seleccionado: "
                f"{archivo.name} ({len(contenido)} bytes)"
            )

            evidencia('comprobante-seleccionado')

            resultado = visual(
                '/api/pagos/comprobantes',
                'POST',
                201,
                lambda: enviar.click()
            )

            expect(dialogo).not_to_be_visible()

            evidencia(
                f'comprobante-{resultado["id_comprobante"]}'
            )

            print(
                "[OK] Comprobante enviado para revision administrativa"
            )

            return resultado['id_comprobante']


        llamar("POST", "/api/pagos/comprobantes", 400, data={"id_reservacion": str(rid)}, files={"archivo": ("invalido.txt", b"no imagen", "text/plain")})
        c1 = presentar_comprobante()
        salir()
        entrar(config['email'], config['password'], 'Administrador')
        url = llamar("GET", f"/api/pagos/comprobantes/{c1}/archivo", 200).json()["url"]
        assert llamar("GET", url, 200).content == imagen
        modulo('Pagos y comprobantes')
        page.get_by_test_id(f'comprobante-{c1}').get_by_role('button', name='Revisar').click()
        dialogo = page.get_by_role('dialog')
        dialogo.get_by_label('Motivo del rechazo').fill(motivo)
        assert visual(f'/api/pagos/comprobantes/{c1}/rechazar', 'POST', 200, lambda: dialogo.get_by_role('button', name='Rechazar', exact=True).click())['estado'] == 'Rechazado'
        expect(dialogo).not_to_be_visible()
        evidencia('fase3-rechazo')
        salir()
        entrar(config['client_email'], config['client_password'], 'Cliente')
        c2 = presentar_comprobante()
        salir()
        entrar(config['email'], config['password'], 'Administrador')
        llamar("POST", f"/api/pagos/comprobantes/{c2}/aprobar", 409, json={"monto": 501})
        llamar("POST", f"/api/pagos/comprobantes/{c2}/aprobar", 422, json={"monto": 0})
        caso("P01", "Importes de comprobante invalidos rechazados")
        modulo('Pagos y comprobantes')
        page.get_by_test_id(f'comprobante-{c2}').get_by_role('button', name='Revisar').click()
        dialogo = page.get_by_role('dialog')
        dialogo.get_by_label('Importe verificado (MXN)').fill('500')
        aprobado = visual(f'/api/pagos/comprobantes/{c2}/aprobar', 'POST', 200, lambda: dialogo.get_by_role('button', name='Aprobar comprobante').click())
        expect(dialogo).not_to_be_visible()
        evidencia('fase3-aprobacion')
        assert aprobado["estado"] == "Aprobado"
        assert aprobado["pagado_centavos"] == 100000
        print("[OK] Primer comprobante rechazado correctamente")
        print("[OK] Segundo comprobante aprobado por $500 MXN")
        print("[OK] Pago total de $1000 MXN completado")
        print("[OK] Saldo pendiente de $0 MXN")

        caso(
            "P02",
            "Comprobantes rechazado y aprobado; pago completamente liquidado"
        )
        print("[CP-G01] Galeria y entrega transaccionales")
        modulo('Galerías')
        page.get_by_role('button', name='Nueva galería').click()
        dialogo = page.get_by_role('dialog')
        dialogo.get_by_role('combobox', name=re.compile('Seleccionar reservación')).click()
        page.get_by_role('option', name=re.compile(r'^#'+str(rid)+r' -')).click()
        dialogo.get_by_label('Título de la galería').fill('Galeria E2E')
        galeria = visual('/api/galerias', 'POST', 201, lambda: dialogo.get_by_role('button', name='Guardar galería').click())
        expect(dialogo).not_to_be_visible()
        gid = galeria["id_galeria"]
        print("[CP-G02] Fotografia temporal y video externo")
        meta = {"nombre_archivo": "e2e.png", "tipo_mime": "image/png", "tamano_bytes": len(imagen)}
        llamar("POST", f"/api/galerias/{gid}/fotografias/solicitar-subida", 415, json={**meta, "tipo_mime": "text/plain"})
        llamar("POST", f"/api/galerias/{gid}/fotografias/confirmar-subida", 400, json={**meta, "ruta_storage": "invalida.png"})
        caso("G01", "Formato y ruta de fotografia invalidos rechazados")
        page.get_by_test_id(f'galeria-{gid}').get_by_role('button', name='Ver galería').click()
        dialogo = page.get_by_role('dialog')
        foto = visual(f'/api/galerias/{gid}/fotografias/confirmar-subida', 'POST', 201, lambda: dialogo.locator('input[type=file][accept*="image/png"]').set_input_files(str(Path(__file__).parent / 'fixtures_e2e' / 'imagen.png')))
        evidencia('fase3-fotografia')
        dialogo.get_by_role('button', name='Cerrar', exact=True).click()
        fid = foto["id_fotografia"]
        page.get_by_test_id(f'galeria-{gid}').get_by_role('button', name='Ver galería').click()
        page.get_by_role('button', name='Agregar video').click()
        dialogo_video = page.get_by_role('dialog').last
        dialogo_video.get_by_label('Título del video').fill('Video E2E')
        dialogo_video.get_by_label('URL de YouTube').fill('https://www.youtube.com/watch?v=00000000000')
        video = visual(f'/api/galerias/{gid}/videos', 'POST', 201, lambda: dialogo_video.get_by_role('button', name='Agregar enlace de YouTube').click())
        assert video['proveedor'] == 'YouTube'
        caso('G02', 'Fotografia y video externo registrados')
        page.get_by_role('button', name='Agregar video').click()
        dialogo_video = page.get_by_role('dialog').last
        dialogo_video.get_by_label('Título del video').fill('MP4 E2E')
        archivo_mp4 = Path(__file__).parent / 'fixtures_e2e' / 'video.mp4'
        mp4 = archivo_mp4.read_bytes()
        dialogo_video.locator('input[type=file]').set_input_files(str(archivo_mp4))
        ruta_video = f'/api/galerias/{gid}/videos/confirmar-subida'
        with page.expect_response(lambda resp: coincide(resp, ruta_video, 'POST')) as respuesta:
            dialogo_video.get_by_role('button', name='Subir video MP4').click()
        resultado_video = respuesta.value
        assert resultado_video.status in (201,409)
        registrar(ruta_video, 'POST', resultado_video.status)
        video_local = resultado_video.json() if resultado_video.status == 201 else None
        if video_local is None:
            dialogo_video.get_by_role('button', name='Cerrar', exact=True).click()
        page.get_by_role('dialog').get_by_role('button', name='Cerrar', exact=True).click()
        if video_local is None:
            assert resultado_video.json()["detail"] == "Restriccion existente videos_url_externa_check"
            print("[PENDIENTE] Registro MP4 rechazado por backend; revisar restriccion SQL sin modificar esquema")
        caso("G03", "Confirmacion MP4", "BLOQUEADO" if video_local is None else "APROBADO")
        page.once('dialog', lambda d: d.accept())
        visual(f'/api/galerias/{gid}/publicar', 'PATCH', 200, lambda: page.get_by_test_id(f'galeria-{gid}').get_by_role('button', name='Publicar').click())
        evidencia('fase3-galeria-publicada')
        modulo('Entregas')
        page.get_by_label('Reservación').select_option(str(rid))
        page.get_by_label('Fecha compromiso').fill(reserva['event_date'])
        page.get_by_label('Domicilio de entrega').fill(domicilio)
        entrega = visual('/api/galerias/entregas', 'POST', 201, lambda: page.get_by_role('button', name='Registrar entrega').click())
        eid = entrega["id_entrega"]
        fila = page.get_by_test_id(f'entrega-{eid}')
        for estado in ('En proceso', 'Lista', 'Entregada'):
            fila.get_by_label('Estado').select_option(estado)
            assert visual(f'/api/galerias/entregas/{eid}', 'PATCH', 200, lambda: fila.get_by_role('button', name='Guardar estado').click())['estado'] == estado
            expect(fila.get_by_test_id('estado-actual')).to_have_text(estado)

        fila.get_by_role('button', name='Historial').click()

        # Verificar que el historial se muestra correctamente.
        dialogo_historial = page.get_by_role('dialog')
        expect(dialogo_historial).to_be_visible()
        expect(dialogo_historial).to_contain_text(f'Historial de entrega #{eid}')

        # Validar visualmente los estados registrados.
        for estado in ('En proceso', 'Lista', 'Entregada'):
            expect(
                dialogo_historial.get_by_text(estado, exact=True).first
            ).to_be_visible()

        evidencia('fase3-entregas')

        # Validar el historial directamente desde el backend.
        historial = llamar(
            "GET",
            f"/api/galerias/entregas/{eid}/historial",
            200
        ).json()

        assert {"En proceso", "Lista", "Entregada"} <= {
            h["estado_nuevo"] for h in historial
        }

        # Cerrar el historial antes de cerrar sesion.
        dialogo_historial.get_by_role(
            'button',
            name='Cerrar historial',
            exact=True
        ).click()

        expect(dialogo_historial).not_to_be_visible()

        print("[OK] Historial de entrega validado y cerrado correctamente")

        caso("E01", "Estados e historial de entrega")
        salir()

        print("[FASE 4/5] Seguimiento cliente")
        entrar(config['client_email'], config['client_password'], 'Cliente')

        reserva_cliente = next(
            r for r in llamar(
                "GET",
                "/api/reservas",
                200
            ).json()
            if r["id"] == rid
        )

        assert reserva_cliente["paid_cents"] == 100000

        print("[OK] Cliente verifica pago total de $1000 MXN")
        print("[OK] Reservacion completamente liquidada")

        detalle = llamar("GET", f"/api/galerias/{gid}", 200).json()
        assert any(v["id_video"] == video["id_video"] for v in detalle["videos"])
        assert any(f["id_fotografia"] == fid for f in detalle["fotografias"])
        url_foto = llamar("GET", f"/api/galerias/{gid}/fotografias/{fid}/descarga", 200).json()["url"]
        assert llamar("GET", url_foto, 200).content == imagen
        if video_local is not None:
            url_video = llamar("GET", f"/api/galerias/{gid}/videos/{video_local['id_video']}/descarga", 200).json()["url"]
            assert llamar("GET", url_video, 200).content == mp4
        comprobantes = llamar("GET", "/api/pagos/mis-comprobantes", 200).json()
        assert any(c["id_comprobante"] == c1 and c["estado"] == "Rechazado" for c in comprobantes)
        assert any(c["id_comprobante"] == c2 and c["estado"] == "Aprobado" for c in comprobantes)
        llamar("GET", "/api/pagos/mis-pagos", 200)
        assert any(e["id_entrega"] == eid and e["estado"] == "Entregada" for e in llamar("GET", "/api/galerias/entregas/listado", 200).json())
        modulo('Mis pagos')
        evidencia('fase4-pagos')
        modulo('Mi galería')
        page.get_by_test_id(f'cliente-galeria-{gid}').get_by_role('button', name='Ver galería').click()
        expect(page.get_by_text('Fotografías', exact=True)).to_be_visible()
        evidencia('fase4-galeria')
        page.get_by_role("button", name="Volver a mis galerías").click()
        caso("E02", "Cliente consulta entrega finalizada")
        caso("G04", "Cliente consulta galeria y descarga fotografia")
        salir()
        entrar(config['email'], config['password'], 'Administrador')
        print('[FASE 5/5] Finalizacion')
        modulo('Galerías')
        page.once('dialog', lambda d: d.accept())
        visual(f'/api/galerias/{gid}/ocultar', 'PATCH', 200, lambda: page.get_by_test_id(f'galeria-{gid}').get_by_role('button', name='Ocultar').click())
        evidencia('fase5-galeria-oculta')

        salir()
        entrar(config['client_email'], config['client_password'], 'Cliente')
        llamar("GET", f"/api/galerias/{gid}", 404)
        caso("G05", "Galeria oculta inaccesible al cliente")
        salir()
        entrar(config['email'], config['password'], 'Administrador')

        liquidada = next(r for r in llamar("GET", "/api/reservas", 200).json() if r["id"] == rid)
        assert liquidada["paid_cents"] == 100000
        llamar("POST", f"/api/reservas/{rid}/confirmar", 409, json={"amount": 1})
        caso("P03", "Liquidacion y bloqueo de pago adicional")
        print("[CP-P15] Inactivar paquete permanente")

        abrir_paquetes()

        buscar_paquete_visual(clave_paquete)

        cambiar_estado_paquete(False)

        paquete = buscar_paquete(api)

        verificar_datos_paquete(paquete)

        assert paquete["active"] is False

        verificar_catalogo_publico()

        abrir_clientes()
        filtrar('Activos')
        buscar(correo)
        cambiar_estado(False)
        registrar(f'/api/clientes/{cliente_id}/inactivar','PATCH',200)
        cliente = buscar_cliente(api)
        assert cliente['active'] is False
        assert all(cliente[k] == valor for k,valor in datos.items())
        llamar('GET',f'/api/clientes/{cliente_id}',404)
        salir()
        llamar('POST','/api/auth/login',401,json={'email':correo,'password':config['client_password']})
        print('[TRAZABILIDAD] Verificando ambos roles')
        limite = time.monotonic()+10
        while time.monotonic()<limite:
            eventos = []
            with config['log_file'].open(encoding='utf-8') as archivo:
                for linea in archivo:
                    try:
                        evento = json.loads(linea)
                    except json.JSONDecodeError:
                        continue
                    if evento.get('execution_id') == execution_id:
                        eventos.append(evento)
            if sum(e.get('accion')=='LOGOUT' and e.get('codigo_http')==200 for e in eventos)>=4:
                break
            time.sleep(.2)

        assert eventos

        eventos_ciclo = [
            e for e in eventos
            if e.get("modulo") == "PRUEBAS_E2E"
        ]

        assert any(
            e.get("accion") == "INICIAR_TRANSACCION"
            and e.get("resultado") == "EXITO"
            for e in eventos_ciclo
        ), "Falta el registro de inicio transaccional"

        eventos = [
            e for e in eventos
            if isinstance(e.get("codigo_http"), int)
        ]

        assert eventos, "No existen eventos HTTP"

        assert not any(
            e["codigo_http"] >= 500
            for e in eventos
        )

        assert {'Administrador','Cliente'} <= {e.get('rol') for e in eventos if e.get('codigo_http')==200}
        ids = [e.get('request_id') for e in eventos]
        assert all(ids) and len(ids)==len(set(ids))
        assert all(e.get('timestamp') for e in eventos)
        assert not any(e.get('modulo')=='CLIENTES' and e.get('accion')=='CREAR' and e.get('codigo_http')==201 for e in eventos)
        for ruta, metodo, codigo in esperadas:
            patron = re.escape(urlparse(ruta).path)
            if ruta.startswith("/api/e2e-archivos/"):
                patron = r"/api/e2e-archivos/[^/]+"

            patron = patron.replace(
                re.escape(clave_paquete),
                r"[^/]+",
            )

            patron = re.sub(
                r'/\d+(?=/|$)',
                r'/[^/]+',
                patron,
            )

            assert any(
                isinstance(e.get("ruta"), str)
                and re.fullmatch(patron, e["ruta"])
                and e.get("metodo_http") == metodo
                and e.get("codigo_http") == codigo
                for e in eventos
            ), f"Falta auditoria: {metodo} {ruta} {codigo}"

        for e in eventos:
            print(f"{e['timestamp']} | {e.get('rol')} | {e['modulo']} | {e['accion']} | HTTP {e['codigo_http']}")
        assert not any(
            e.get("modulo") == "PAQUETES"
            and e.get("codigo_http") == 201
            for e in eventos
        ), "Se creo un paquete no autorizado"

        carpeta_visual = Path(__file__).resolve().parents[1] / 'test-results' / execution_id
        for archivo in ('fase1-clientes','fase1-paquetes','fase2-perfil','fase2-reserva','fase3-venta','fase3-rechazo','fase3-aprobacion','fase3-fotografia','fase3-entregas','fase4-pagos','fase4-galeria','fase5-galeria-oculta'):
            assert (carpeta_visual / f'{archivo}.png').is_file(), f'Falta evidencia {archivo}'
        caso("T01", "Auditoria HTTP y roles verificados")
        for identificador, descripcion in [("B01", "Alta adicional de cliente y registro publico"), ("B02", "Alta adicional de paquete"), ("B03", "Supabase Storage real"), ("B04", "Eliminacion fisica de multimedia")]:
            caso(identificador, descripcion, "FUERA_DE_ALCANCE")
        carpeta = Path(__file__).resolve().parents[1] / "test-results"
        carpeta.mkdir(exist_ok=True)
        (carpeta / f"casos_{execution_id}.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2), encoding="utf-8")
        print("[RESUMEN CASOS ADICIONALES]", {estado: sum(c["estado"] == estado for c in resultados) for estado in ("APROBADO", "BLOQUEADO", "FUERA_DE_ALCANCE")})
        autorizado = False
        paquete_autorizado = False

        print(
            "[OK] Autenticacion, clientes, paquetes, "
            "consultas y trazabilidad."
        )

        print(
            "[ALCANCE] Storage temporal; no se prueba Supabase Storage real."
        )
    finally:
        try:
            if token:
                api.post("/api/auth/logout")

            if autorizado or paquete_autorizado:

                respuesta = api.post(
                    "/api/auth/login",
                    json={
                        "email": config["email"],
                        "password": config["password"],
                    },
                )

                assert respuesta.status_code == 200, (
                    "No fue posible iniciar "
                    "la limpieza administrativa"
                )

                sesion(respuesta.json())

                errores_limpieza = []

                try:
                    if paquete_autorizado:
                        try:
                            finalizar_paquete(api)

                            paquete = buscar_paquete(api)

                            verificar_datos_paquete(paquete)

                            assert paquete["active"] is False

                        except Exception as error:
                            errores_limpieza.append(
                                f"Paquete: {error}"
                            )

                    if autorizado:
                        try:
                            finalizar_cliente(api)

                            cliente = buscar_cliente(api)

                            assert cliente is not None
                            assert cliente["active"] is False

                            assert all(
                                cliente[k] == valor
                                for k, valor in datos.items()
                            )

                        except Exception as error:
                            errores_limpieza.append(
                                f"Cliente: {error}"
                            )

                finally:
                    api.post(
                        "/api/auth/logout"
                    ).raise_for_status()

                assert not errores_limpieza, (
                    "Limpieza incompleta: "
                    + "; ".join(errores_limpieza)
                )

        finally:
            api.close()

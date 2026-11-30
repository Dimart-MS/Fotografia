import os
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright


BACKEND_DIR = Path(__file__).resolve().parents[1]

load_dotenv(BACKEND_DIR / ".env.e2e")


@pytest.fixture(scope="session")
def configuracion():

    email = os.getenv("E2E_ADMIN_EMAIL")
    password = os.getenv("E2E_ADMIN_PASSWORD")

    if not email or not password:
        pytest.fail(
            "Configura las credenciales administrativas "
            "en backend/.env.e2e"
        )

    return {
        "base_url": os.getenv(
            "E2E_BASE_URL",
            "http://127.0.0.1:5175",
        ).rstrip("/"),

        "api_url": os.getenv(
            "E2E_API_URL",
            "http://127.0.0.1:8000",
        ).rstrip("/"),

        # Credenciales administrativas.
        "email": email,
        "password": password,

        # Cliente permanente.
        "client_email": os.getenv(
            "E2E_CLIENT_EMAIL", ""
        ).strip().lower(),

        "client_password": os.getenv(
            "E2E_CLIENT_PASSWORD", ""
        ),

        "client_id": os.getenv(
            "E2E_CLIENT_ID", ""
        ).strip(),

        "client_user_id": os.getenv(
            "E2E_CLIENT_USER_ID", ""
        ).strip(),

        # Configuracion del navegador.
        "headless": os.getenv(
            "E2E_HEADLESS", "false"
        ).lower() == "true",

        "slow_mo": int(
            os.getenv("E2E_SLOW_MO", "500")
        ),

        "timeout": int(
            os.getenv("E2E_TIMEOUT", "30000")
        ),

        # Seguridad de las operaciones.
        "allow_writes": os.getenv(
            "E2E_ALLOW_WRITES", "false"
        ).lower() == "true",

        # Configuracion transaccional.
        "transactional": os.getenv(
            "E2E_TRANSACTION_ENABLED", "false"
        ).strip().lower() == "true",

        "transaction_secret": os.getenv(
            "E2E_TRANSACTION_SECRET", ""
        ),

        "execution_id": (
            os.getenv(
                "E2E_TRANSACTION_EXECUTION_ID", ""
            ).strip()
            or str(uuid4())
        ),

        "log_file": BACKEND_DIR / "logs" / "audit.log",
    }


@pytest.fixture
def configuracion_caso(configuracion):

    execution_id = (
        configuracion["execution_id"]
        if configuracion["transactional"]
        else str(uuid4())
    )

    return {
        **configuracion,
        "suite_id": configuracion["execution_id"],
        "execution_id": execution_id,
    }


@pytest.fixture
def validar_configuracion_integral(configuracion_caso):

    config = configuracion_caso

    campos_requeridos = (
        "client_email",
        "client_password",
        "client_id",
        "client_user_id",
    )

    for campo in campos_requeridos:

        if not config[campo]:

            pytest.fail(
                f"Falta configurar el campo: {campo}"
            )

    if config["headless"]:

        pytest.fail(
            "La prueba integral requiere "
            "un navegador visible."
        )

    if not config["allow_writes"]:

        pytest.fail(
            "La prueba integral requiere autorizacion "
            "explicita de escritura."
        )

    correo = config["client_email"]

    if (
        not correo.startswith("e2e-")
        or not correo.endswith("@example.com")
    ):

        pytest.fail(
            "El correo no corresponde a un cliente E2E."
        )

    if not config["client_id"].isdigit():

        pytest.fail(
            "El identificador del cliente no es valido."
        )

    if not config["client_user_id"].isdigit():

        pytest.fail(
            "El identificador del usuario no es valido."
        )

    if config["client_email"] == config["email"].lower():

        pytest.fail(
            "Las cuentas de administrador y cliente "
            "deben ser diferentes."
        )

    # El circuito integral solamente puede ejecutarse
    # utilizando el backend transaccional exclusivo.
    if not config["transactional"]:

        pytest.fail(
            "La prueba integral requiere "
            "el backend transaccional exclusivo."
        )

    try:

        execution_id = str(
            UUID(config["execution_id"])
        )

    except (ValueError, TypeError):

        pytest.fail(
            "Identificador transaccional E2E invalido."
        )

    if execution_id != config["execution_id"]:

        pytest.fail(
            "Identificador transaccional no canonico."
        )

    if len(config["transaction_secret"]) < 32:

        pytest.fail(
            "Autorizacion transaccional insuficiente."
        )

    if config["execution_id"] != config["suite_id"]:

        pytest.fail(
            "Los identificadores de ejecucion no coinciden."
        )

    # Conservar los puertos originales del proyecto.
    if config["api_url"] != "http://127.0.0.1:8000":

        pytest.fail(
            "Direccion del backend no autorizada."
        )

    if config["base_url"] != "http://127.0.0.1:5175":

        pytest.fail(
            "Direccion del frontend no autorizada."
        )

    headers = {
        "X-Execution-ID": config["execution_id"],
        "X-E2E-Authorization": config["transaction_secret"],
    }

    # Verificar el backend antes de abrir Chromium.
    with httpx.Client(
        timeout=15,
        trust_env=False,
        follow_redirects=False,
    ) as api:

        salud = api.get(
            f'{config["api_url"]}/health'
        )

        if (
            salud.status_code != 200
            or salud.json().get("mode") != "e2e"
        ):

            pytest.fail(
                "El backend no esta en modo transaccional."
            )

        # Comprobar la API directa y el proxy de Vite.
        for origen in (
            config["api_url"],
            config["base_url"],
        ):

            url = f"{origen}/api/paquetes"

            respuesta = api.get(url)

            if respuesta.status_code != 403:

                pytest.fail(
                    f"Servicio no protegido: {origen}"
                )

            respuesta = api.get(
                url,
                headers=headers,
            )

            if respuesta.status_code != 200:

                pytest.fail(
                    f"Autorizacion E2E rechazada: {origen}"
                )

    return config


@pytest.fixture
def navegador(validar_configuracion_integral):

    config = validar_configuracion_integral

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(
            headless=config["headless"],
            slow_mo=config["slow_mo"],
        )

        context = browser.new_context(
            viewport={
                "width": 1440,
                "height": 900,
            },
            service_workers="block",
            record_video_dir=str(Path(__file__).resolve().parents[1] / "test-results" / config["execution_id"] / "videos"),
        )

        token_actual = None


        def identificar_peticion(route):
            nonlocal token_actual

            headers = {
                **route.request.headers,
                "X-Execution-ID": config["execution_id"],
            }

            if config["transactional"]:
                headers["X-E2E-Authorization"] = (
                    config["transaction_secret"]
                )

            if headers.get("authorization"):
                token_actual = headers["authorization"]

            if (
                "/api/e2e-archivos/" in route.request.url
                and not headers.get("authorization")
            ):
                if token_actual:
                    headers["Authorization"] = token_actual

            tipo_contenido = headers.get(
                "content-type", ""
            ).lower()

            # Conservar el envio original de archivos.
            if "multipart/form-data" in tipo_contenido:
                print("[E2E] Envio multipart desde Chromium")

                route.continue_(headers=headers)
                return

            respuesta = route.fetch(
                headers=headers,
                max_redirects=0,
                timeout=config["timeout"],
            )

            if (
                route.request.url.endswith("/api/auth/logout")
                and respuesta.ok
            ):
                token_actual = None

            route.fulfill(response=respuesta)


        # Solicitudes mediante el proxy de Vite.
        context.route(
            f'{config["base_url"]}/api/**',
            identificar_peticion,
        )

        # Solicitudes directas al backend.
        if config["api_url"] != config["base_url"]:

            context.route(
                f'{config["api_url"]}/api/**',
                identificar_peticion,
            )

        # Una sola pagina para todo el circuito.
        page = context.new_page()

        page.set_default_timeout(
            config["timeout"]
        )

        try:

            yield page

        finally:

            context.close()
            browser.close()


@pytest.fixture
def permitir_escritura(configuracion):

    if not configuracion["allow_writes"]:

        pytest.skip(
            "Operaciones de escritura deshabilitadas. "
            "Configura E2E_ALLOW_WRITES=true."
        )

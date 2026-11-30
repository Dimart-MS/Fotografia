import os
import subprocess
import sys
import xml.etree.ElementTree as ET
import time
import secrets
import threading
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import httpx
from dotenv import load_dotenv


BACKEND_DIR = Path(__file__).resolve().parent

load_dotenv(BACKEND_DIR / ".env.e2e")


def verificar_servicios():

    api_url = os.getenv(
        "E2E_API_URL",
        "http://127.0.0.1:8000",
    ).rstrip("/")

    base_url = os.getenv(
        "E2E_BASE_URL",
        "http://127.0.0.1:5175",
    ).rstrip("/")

    servicios = {
        "Backend FastAPI": f"{api_url}/health",
        "Frontend Vite": f"{base_url}/",
    }

    for nombre, url in servicios.items():

        try:

            respuesta = httpx.get(
                url,
                timeout=15,
            )

            respuesta.raise_for_status()

            print(f"[OK] {nombre} disponible")

        except httpx.HTTPError:

            print(f"[ERROR] {nombre} no disponible")
            print(f"Verifica el servicio: {url}")

            return False

    return True


def validar_reporte(reporte):

    if not reporte.exists():

        print("[ERROR] No se genero el reporte XML")
        return False

    try:

        raiz = ET.parse(reporte).getroot()

    except ET.ParseError:

        print("[ERROR] El reporte XML no es valido")
        return False

    casos = list(raiz.iter("testcase"))

    if len(casos) != 1:

        print(
            "[ERROR] Se esperaba exactamente "
            "una prueba integral"
        )

        return False

    caso = casos[0]

    for estado in ("failure", "error", "skipped"):

        if caso.find(estado) is not None:

            print(
                f"[ERROR] La prueba termino con: {estado}"
            )

            return False

    return True


def ejecutar_circuito():

    print("=" * 65)
    print("LUZ & MEMORIA")
    print("PRUEBA AUTOMATIZADA INTEGRAL")
    print("Circuito completo: Administrador y Cliente")
    print("Sistema conectado a Supabase")
    print("=" * 65)

    if os.getenv(
        "E2E_ALLOW_WRITES", "false"
    ).lower() != "true":

        print(
            "[ERROR] Las escrituras no estan autorizadas"
        )

        print(
            "Configura E2E_ALLOW_WRITES=true "
            "para esta ejecucion."
        )

        return 1

    if os.getenv(
        "E2E_HEADLESS", "false"
    ).lower() == "true":

        print(
            "[ERROR] La prueba requiere "
            "un navegador visible"
        )

        return 1

    if not verificar_servicios():
        return 1

    archivo_prueba = (
        BACKEND_DIR
        / "tests"
        / "test_sistema_completo.py"
    )

    if (
        not archivo_prueba.exists()
        or archivo_prueba.stat().st_size == 0
    ):

        print(
            "[ERROR] La prueba integral "
            "todavia no esta implementada"
        )

        return 1

    reportes = BACKEND_DIR / "test-results"

    reportes.mkdir(
        parents=True,
        exist_ok=True,
    )

    fecha = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    reporte = (
        reportes
        / f"sistema_completo_{fecha}.xml"
    )

    comando = [
        sys.executable,
        "-m",
        "pytest",
        str(archivo_prueba),
        "-v",
        "-s",
        "--tb=short",
        f"--junitxml={reporte}",
    ]

    print("[MODO] Circuito integral")
    print("[MODO] Navegador visible")
    print("[MODO] Escrituras autorizadas")
    print("[AVISO] Solo utilizar recursos E2E autorizados")

    resultado = subprocess.run(
        comando,
        cwd=BACKEND_DIR,
    )

    aprobado = (
        resultado.returncode == 0
        and validar_reporte(reporte)
    )

    print("\n" + "=" * 65)

    if aprobado:

        print("RESULTADO PYTEST: APROBADO (pendiente rollback)")

    else:

        print("RESULTADO GENERAL: NO APROBADO")

    print(f"Reporte: {reporte}")
    print("=" * 65)

    return 0 if aprobado else 1


def snapshot():
    from sqlalchemy import MetaData, Table, select, or_
    from app.infrastructure.database import supabase_database
    engine = supabase_database()
    try:
        m = MetaData()
        with engine.connect() as c:
            def tabla(n): return Table(n, m, autoload_with=c)
            def filas(t, condicion): return [dict(r) for r in c.execute(select(t).where(condicion)).mappings()]
            clientes, usuarios, paquetes, reservas, ventas = [tabla(n) for n in ("clientes", "usuarios", "paquetes", "reservaciones", "ventas")]
            cl = filas(clientes, clientes.c.id_cliente == 14)
            us = filas(usuarios, usuarios.c.id_cliente == 14)
            pa = filas(paquetes, paquetes.c.id_paquete == 5)
            assert len(cl) == len(us) == len(pa) == 1
            assert cl[0]["correo"] == os.environ["E2E_CLIENT_EMAIL"] and us[0]["id_usuario"] == 14
            assert pa[0]["clave"] == "e2e-paquete-permanente"
            assert not cl[0]["activo"] and not us[0]["activo"] and not pa[0]["activo"]
            assert not filas(reservas, or_(reservas.c.id_cliente == 14, reservas.c.id_paquete == 5))
            assert not filas(ventas, ventas.c.id_cliente == 14)
            return cl, us, pa
    finally:
        engine.dispose()


def comprobar_backend_transaccional(integral=False):

    execution_id = str(uuid4())
    secret = secrets.token_urlsafe(48)

    host = "127.0.0.1"
    port = 8000

    api_url = f"http://{host}:{port}"

    variables = {
        "E2E_TRANSACTION_ENABLED": "true",
        "E2E_TRANSACTION_EXECUTION_ID": execution_id,
        "E2E_TRANSACTION_SECRET": secret,
    }

    anteriores = {
        clave: os.environ.get(clave)
        for clave in variables
    }

    os.environ.update(variables)

    server = None
    hilo = None

    try:

        import uvicorn

        from app.supabase_main import app
        from app.core.config import settings

        assert settings.E2E_TRANSACTION_ENABLED
        assert settings.E2E_ISOLATION_ENABLED

        assert (
            settings.E2E_TRANSACTION_EXECUTION_ID
            == execution_id
        )

        assert (
            settings.E2E_TRANSACTION_SECRET
            == secret
        )

        if integral:
            inicial = snapshot()
        print("=" * 60)
        print("COMPROBACION DEL BACKEND TRANSACCIONAL")
        print("=" * 60)

        print(f"[INFO] Ejecucion: {execution_id}")
        print(f"[INFO] Backend: {api_url}")

        configuracion = uvicorn.Config(
            app,
            host=host,
            port=port,
            workers=1,
            reload=False,
            log_level="info",
            lifespan="on",
        )

        server = uvicorn.Server(configuracion)

        hilo = threading.Thread(
            target=server.run,
            daemon=False,
        )

        hilo.start()

        limite = time.monotonic() + 60

        while not server.started:

            if not hilo.is_alive():
                raise RuntimeError(
                    "El backend E2E no pudo iniciar."
                )

            if time.monotonic() >= limite:
                raise TimeoutError(
                    "Tiempo de inicio agotado."
                )

            time.sleep(0.25)

        print("[OK] Backend exclusivo iniciado")

        with httpx.Client(
            base_url=api_url,
            timeout=30,
            trust_env=False,
        ) as api:

            respuesta = api.get("/health")

            assert respuesta.status_code == 200
            assert respuesta.json()["mode"] == "e2e"

            print("[OK] Modo transaccional confirmado")

            controller = app.state.e2e_controller

            assert controller.active
            assert controller.execution_id == execution_id

            print("[OK] Transaccion Supabase activa")

            respuesta = api.get("/api/paquetes")

            assert respuesta.status_code == 403

            print("[OK] Solicitud sin clave rechazada")

            respuesta = api.get(
                "/api/paquetes",
                headers={
                    "X-Execution-ID": execution_id,
                    "X-E2E-Authorization": "incorrecta",
                },
            )

            assert respuesta.status_code == 403

            print("[OK] Clave incorrecta rechazada")

            headers = {
                "X-Execution-ID": execution_id,
                "X-E2E-Authorization": secret,
            }

            respuesta = api.get(
                "/api/paquetes",
                headers=headers,
            )

            assert respuesta.status_code == 200

            paquetes = respuesta.json()

            assert isinstance(paquetes, list)

            assert all(
                not str(p.get("id", "")).startswith("e2e-")
                for p in paquetes
            )

            print("[OK] Consulta real a Supabase")
            print("[OK] Catalogo comercial protegido")
            print("[INFO] Paquetes publicos:", len(paquetes))

            respuesta = api.get(
                "/api/clientes",
                headers=headers,
            )

            assert respuesta.status_code == 401

            print("[OK] Autenticacion JWT conservada")

        codigo = ejecutar_circuito() if integral else 0
        server.should_exit = True

        hilo.join(timeout=60)

        if hilo.is_alive():
            raise RuntimeError(
                "El backend no finalizo correctamente."
            )

        assert not controller.active
        assert controller.execution_id is None

        print("[OK] Backend finalizado")
        print("[OK] Controlador transaccional cerrado")

        print("=" * 60)
        print("RESULTADO: BACKEND TRANSACCIONAL VALIDADO")
        print("=" * 60)

        if integral:
            from app.core.audit_logger import registrar_evento
            import json
            eventos = [json.loads(l) for l in (BACKEND_DIR / "logs/audit.log").read_text(encoding="utf-8").splitlines() if l.strip()]
            rollback = any(e.get("execution_id") == execution_id and e.get("accion") == "ROLLBACK" and e.get("resultado") == "EXITO" for e in eventos)
            restaurado = snapshot() == inicial and rollback
            registrar_evento(modulo="PRUEBAS_E2E", accion="VERIFICAR_RESTAURACION", resultado="EXITO" if restaurado else "ERROR", execution_id=execution_id, rol="Sistema")
            print("[OK] Rollback y restauracion de recursos permanentes verificados" if restaurado else "[ERROR] Restauracion no verificada")
            aprobado = codigo == 0 and restaurado
            reporte_casos = BACKEND_DIR / "test-results" / f"casos_{execution_id}.json"
            casos = json.loads(reporte_casos.read_text(encoding="utf-8")) if reporte_casos.exists() else []
            bloqueados = [c for c in casos if c["estado"] == "BLOQUEADO"]
            if aprobado and casos and bloqueados:
                print("RESULTADO GENERAL: PARCIAL - casos bloqueados:", ", ".join(c["id"] for c in bloqueados))
                return 2
            aprobado = aprobado and bool(casos)
            print("RESULTADO GENERAL:", "APROBADO (alcance autorizado)" if aprobado else "NO APROBADO")
            return 0 if aprobado else 1
        return 0

    finally:

        if server is not None:
            server.should_exit = True

        if hilo is not None and hilo.is_alive():
            hilo.join(timeout=60)

        for clave, valor in anteriores.items():

            if valor is None:
                os.environ.pop(clave, None)

            else:
                os.environ[clave] = valor


if __name__ == "__main__":
    if "--verificar-backend" in sys.argv:
        sys.exit(
            comprobar_backend_transaccional()
        )
    sys.exit(comprobar_backend_transaccional(integral=True))

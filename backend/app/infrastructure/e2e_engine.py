"""
Adaptador de conexiones SQLAlchemy para ejecuciones E2E.

Conserva el comportamiento normal del motor cuando no
existe un contexto transaccional autorizado.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from sqlalchemy import Engine

from app.infrastructure.e2e_transaction import E2ETransaction


_contexto_e2e = ContextVar(
    "contexto_transaccional_e2e",
    default=None,
)


@contextmanager
def contexto_e2e(execution_id: str):

    execution_id = str(UUID(execution_id))

    token = _contexto_e2e.set(execution_id)

    try:
        yield

    finally:
        _contexto_e2e.reset(token)


def obtener_ejecucion_e2e():
    return _contexto_e2e.get()


class E2EEngine:

    def __init__(
        self,
        engine: Engine,
        controller: E2ETransaction,
        *,
        require_context: bool = False,
    ):
        self._engine = engine
        self._controller = controller
        self._require_context = require_context

    @property
    def dialect(self):
        return self._engine.dialect

    @contextmanager
    def begin(self):

        execution_id = obtener_ejecucion_e2e()

        if execution_id is None:
            if self._require_context:
                raise PermissionError(
                    "Escritura sin contexto E2E autorizado."
                )
            with self._engine.begin() as conn:
                yield conn
            return

        with self._controller.operation(
            execution_id
        ) as conn:
            yield conn

    @contextmanager
    def connect(self):

        execution_id = obtener_ejecucion_e2e()

        if execution_id is None:
            if self._require_context:
                raise PermissionError(
                    "Conexion sin contexto E2E autorizado."
                )
            with self._engine.connect() as conn:
                yield conn
            return

        with self._controller.operation(
            execution_id
        ) as conn:

            # Conservar la semantica de una conexion
            # que no confirma escrituras explicitamente.
            lectura = conn.begin_nested()

            try:
                yield conn

            finally:
                if lectura.is_active:
                    lectura.rollback()

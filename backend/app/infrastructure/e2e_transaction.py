"""
Control de transacciones para pruebas automatizadas E2E.

Permite ejecutar operaciones SQL dentro de una transaccion
externa y revertirlas al finalizar.

No modifica la estructura de la base de datos.
"""

from contextlib import contextmanager
from threading import RLock
from uuid import UUID

from sqlalchemy import Engine


class E2ETransaction:

    def __init__(self, engine: Engine):
        self._engine = engine
        self._connection = None
        self._transaction = None
        self._execution_id = None
        self._lock = RLock()

    @property
    def active(self) -> bool:
        with self._lock:
            return (
                self._connection is not None
                and not self._connection.closed
                and self._transaction is not None
                and self._transaction.is_active
            )

    @property
    def execution_id(self):
        with self._lock:
            return self._execution_id

    def start(self, execution_id: str):
        execution_id = str(UUID(execution_id))

        with self._lock:

            if self._connection is not None:
                raise RuntimeError(
                    "Ya existe una transaccion E2E."
                )

            connection = self._engine.connect()

            try:
                transaction = connection.begin()

            except BaseException:
                connection.close()
                raise

            self._connection = connection
            self._transaction = transaction
            self._execution_id = execution_id

    @contextmanager
    def operation(self, execution_id: str):
        execution_id = str(UUID(execution_id))

        with self._lock:

            if not self.active:
                raise RuntimeError(
                    "No existe una transaccion E2E activa."
                )

            if execution_id != self._execution_id:
                raise PermissionError(
                    "Identificador de ejecucion incorrecto."
                )

            with self._connection.begin_nested():
                yield self._connection

    def finish(self, execution_id: str):
        execution_id = str(UUID(execution_id))

        with self._lock:

            if self._connection is None:
                raise RuntimeError(
                    "No existe una transaccion E2E."
                )

            if execution_id != self._execution_id:
                raise PermissionError(
                    "Identificador de ejecucion incorrecto."
                )

            try:
                if (
                    self._transaction is not None
                    and self._transaction.is_active
                ):
                    self._transaction.rollback()

            finally:
                try:
                    self._connection.close()

                finally:
                    self._connection = None
                    self._transaction = None
                    self._execution_id = None

"""Trabajo de datos en segundo plano; entrega al hilo Qt mediante señales."""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot, Qt


class Results(QObject):
    ready = Signal(int, object, object)


class Work(QRunnable):
    def __init__(self, ticket, function):
        super().__init__()
        self.ticket = ticket
        self.function = function
        self.signals = Results()

    @Slot()
    def run(self):
        try:
            result = self.function()
        except Exception as error:
            self.signals.ready.emit(self.ticket, None, str(error))
        else:
            self.signals.ready.emit(self.ticket, result, None)


class Dispatcher(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.pool = QThreadPool.globalInstance()
        self._next = 0
        self._pending = {}

    def submit(self, function, callback):
        self._next += 1
        work = Work(self._next, function)
        self._pending[self._next] = (work, callback)
        work.signals.ready.connect(self._receive, Qt.ConnectionType.QueuedConnection)
        self.pool.start(work)
        return self._next

    @Slot(int, object, object)
    def _receive(self, ticket, value, error):
        pending = self._pending.pop(ticket, None)
        if pending:
            pending[1](value, error)

    def discard(self, ticket):
        self._pending.pop(ticket, None)

    def close(self):
        self._pending.clear()

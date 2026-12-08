import threading

from .errors import ClosedView


class Snapshot:
    """A reading frozen at the moment it was opened.

    The rows are materialized by :class:`~wavevault.state.VersionState` while
    holding the commit lock, so ``rows()`` always returns the original bytes
    that were visible when the snapshot was opened, sorted by key.
    """

    def __init__(self, rows):
        self._rows = rows
        self._closed = False
        self._lock = threading.Lock()

    def rows(self):
        with self._lock:
            if self._closed:
                raise ClosedView('reading was released')
            return list(self._rows)

    def close(self):
        with self._lock:
            self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

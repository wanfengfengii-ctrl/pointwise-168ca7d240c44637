import threading

from .errors import ClosedView


class Snapshot:
    def __init__(self, state, bounds, position):
        self._state = state
        self._bounds = bounds
        self._position = position
        self._closed = False
        self._lock = threading.Lock()

    def rows(self):
        with self._lock:
            if self._closed:
                raise ClosedView('reading was released')
            return self._state.read_at(self._position, self._bounds)

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                self._state.release_view()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

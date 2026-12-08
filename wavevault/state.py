import threading

from .clock import TicketClock
from .snapshot import Snapshot


class VersionState:
    def __init__(self, index, position):
        self.index = index
        self.clock = TicketClock(position)
        self.lock = threading.RLock()
        self._views = 0

    def reserve(self):
        with self.lock:
            return self.clock.reserve()

    def publish(self, position, rows):
        with self.lock:
            self.index.apply(position, rows)

    def get(self, key):
        with self.lock:
            return self.index.get(key, self.clock.current)

    def read_at(self, position, bounds):
        with self.lock:
            return self.index.rows(position, bounds)

    def current_rows(self):
        with self.lock:
            return self.index.rows(self.clock.current)

    def open_view(self, bounds):
        with self.lock:
            self._views += 1
            return Snapshot(self, bounds, self.clock.current)

    def release_view(self):
        with self.lock:
            self._views -= 1
            if self._views == 0:
                self.index.keep_latest()

    def prune(self):
        with self.lock:
            if self._views == 0:
                self.index.keep_latest()

import threading

from .clock import TicketClock
from .snapshot import Snapshot


class VersionState:
    """In-memory version map.

    The commit position (ticket clock) advances only when a batch becomes
    durable, and it is assigned under :attr:`lock`, so positions strictly
    follow confirmation order rather than the order writes were started.
    Disk I/O for a batch happens while this lock is released, which lets other
    batches confirm and compaction make progress while a batch is half written.
    """

    def __init__(self, index, position):
        self.index = index
        self.clock = TicketClock(position)
        self.lock = threading.RLock()

    def publish(self, rows):
        """Assign the next commit position and publish an already-durable batch."""
        with self.lock:
            position = self.clock.reserve()
            self.index.apply(position, rows)
            return position

    def get(self, key):
        with self.lock:
            return self.index.get(key, self.clock.current)

    def current_rows(self):
        with self.lock:
            return self.index.rows(self.clock.current)

    def open_view(self, bounds):
        # Materialize the reading under the commit lock. The returned rows are
        # plain byte references captured at open time, so later commits or
        # compaction pruning can never mix new samples into an open snapshot.
        with self.lock:
            rows = self.index.rows(self.clock.current, bounds)
        return Snapshot(rows)

    def prune(self):
        with self.lock:
            self.index.keep_latest()

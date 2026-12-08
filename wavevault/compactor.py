import threading


class Compactor:
    def __init__(self, state, checkpoint, segments, legacy_journal=None):
        self.state = state
        self.checkpoint = checkpoint
        self.segments = segments
        self.legacy_journal = legacy_journal
        self._single = threading.Lock()

    def compact(self):
        with self._single:
            # Capture a consistent view and its commit position atomically.
            # Any batch committing after this stays in its segment and will be
            # replayed on the next open, even though it is not in this table.
            with self.state.lock:
                rows = self.state.current_rows()
                through = self.state.clock.current
            prepared = self.checkpoint.prepare(rows)
            with self.state.lock:
                self.checkpoint.install(prepared, through)
                self.segments.release(through)
                if self.legacy_journal is not None:
                    self.legacy_journal.remove()
                self.state.prune()
            return through

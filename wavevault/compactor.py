import threading


class Compactor:
    def __init__(self, state, checkpoint, journal):
        self.state = state
        self.checkpoint = checkpoint
        self.journal = journal
        self._single = threading.Lock()

    def compact(self):
        with self._single:
            rows = self.state.current_rows()
            prepared = self.checkpoint.prepare(rows)
            with self.state.lock:
                through = self.state.clock.current
                self.checkpoint.install(prepared, through)
                self.journal.reset_if_idle()
                self.state.prune()
            return through

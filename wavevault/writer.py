from .batch import encode_batch, normalize


class BatchWriter:
    def __init__(self, state, segments, events):
        self.state = state
        self.segments = segments
        self.events = events

    def write(self, mapping, tag):
        if not isinstance(tag, str):
            raise ValueError('tag must be a string')
        rows = normalize(mapping)
        body = encode_batch(rows)

        # Durable I/O happens without the version lock so a batch paused at its
        # observation hook neither blocks other confirmations nor compaction.
        temporary = self.segments.prepare(body, tag, self.events)
        try:
            # Assign the commit position and make the rename visible under one
            # lock, guaranteeing confirmation order == visibility order.
            with self.state.lock:
                position = self.state.publish(rows)
                self.segments.commit(temporary, position)
        except BaseException:
            self.segments.abandon(temporary)
            raise
        return position

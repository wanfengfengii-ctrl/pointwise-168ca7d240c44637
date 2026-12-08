import itertools
import os
import struct
import threading

from . import record
from .errors import FormatError
from .layout import (
    is_segment,
    is_segment_temp,
    segment_name,
    segment_position,
    segment_temp,
)


class SegmentLog:
    """Durable batch log with one segment file per committed batch.

    A batch is first fully written and fsynced to a unique temporary file
    (``prepare``), without holding the version lock so the observation hook can
    block while other batches confirm. ``commit`` then assigns the commit
    position under the version lock, patches it into the frame header, fsyncs
    again and atomically renames the file to ``seg-<position>.bin``. The rename
    is the commit point, so a batch interrupted mid-write only leaves a ``.tmp``
    file which recovery ignores wholesale and can never hide a later good batch.
    """

    _SERIAL = struct.Struct('<Q')
    _SERIAL_OFFSET = 4

    def __init__(self, disk):
        self.disk = disk
        self._tokens = itertools.count(1)
        self._token_lock = threading.Lock()

    def prepare(self, body, tag, events):
        with self._token_lock:
            token = next(self._tokens)
        temporary = segment_temp(token)
        # Serial 0 is a placeholder; commit() patches in the real position.
        frame = record.encode_placeholder(body)
        middle = record.HEADER.size + len(body) // 2
        with self.disk.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY) as descriptor:
            self.disk.write(descriptor, frame[:middle], 0)
            self.disk.sync(descriptor)
            events.emit('batch-partial', tag)
            self.disk.write(descriptor, frame[middle:], middle)
            self.disk.sync(descriptor)
        return temporary

    def commit(self, temporary, position):
        with self.disk.open(temporary, os.O_WRONLY) as descriptor:
            self.disk.write(descriptor, self._SERIAL.pack(position), self._SERIAL_OFFSET)
            self.disk.sync(descriptor)
        target = segment_name(position)
        self.disk.replace(temporary, target)
        self.disk.sync_directory()

    def abandon(self, temporary):
        self.disk.unlink(temporary)
        self.disk.sync_directory()

    def scan(self):
        """Return committed records ordered by their commit position."""
        entries = []
        for name in self.disk.names():
            if not is_segment(name):
                continue
            entry, _ = record.read_record_bytes(name, self.disk.read_all(name))
            if entry.serial != segment_position(name):
                raise FormatError(f'segment {name} does not match its frame position')
            entries.append(entry)
        entries.sort(key=lambda entry: entry.serial)
        return entries

    def release(self, through):
        """Delete every committed segment whose position is <= through."""
        for name in self.disk.names():
            if is_segment(name) and segment_position(name) <= through:
                self.disk.unlink(name)
        self.disk.sync_directory()

    def drop_temporaries(self):
        for name in self.disk.names():
            if is_segment_temp(name):
                self.disk.unlink(name)
        self.disk.sync_directory()

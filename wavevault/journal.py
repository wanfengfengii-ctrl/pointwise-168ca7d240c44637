import os
import threading

from . import record
from .errors import FormatError
from .layout import JOURNAL


class Journal:
    def __init__(self, disk, events):
        self.disk = disk
        self.events = events
        self._guard = threading.Lock()
        self._pending = 0
        with disk.open(JOURNAL, os.O_CREAT | os.O_RDWR) as descriptor:
            self._end = disk.size(descriptor)
        disk.sync_directory()

    def append(self, serial, body, tag):
        frame = record.encode(serial, body)
        middle = record.HEADER.size + len(body) // 2
        with self._guard:
            offset = self._end
            self._end += len(frame)
            self._pending += 1
        try:
            with self.disk.open(JOURNAL, os.O_RDWR) as descriptor:
                self.disk.write(descriptor, frame[:middle], offset)
                self.disk.sync(descriptor)
                self.events.emit('batch-partial', tag)
                self.disk.write(descriptor, frame[middle:], offset + middle)
                self.disk.sync(descriptor)
        finally:
            with self._guard:
                self._pending -= 1

    def scan(self):
        records = []
        offset = 0
        with self.disk.open(JOURNAL) as descriptor:
            size = self.disk.size(descriptor)
            while offset < size:
                try:
                    entry, next_offset = record.read_record(self.disk, descriptor, offset, size)
                except FormatError:
                    break
                records.append(entry)
                offset = next_offset
        return records, offset

    def repair_tail(self, good_end):
        with self._guard:
            if self._pending:
                raise RuntimeError('cannot repair an active journal')
            with self.disk.open(JOURNAL, os.O_RDWR) as descriptor:
                if self.disk.size(descriptor) != good_end:
                    self.disk.truncate(descriptor, good_end)
                    self.disk.sync(descriptor)
            self._end = good_end

    def reset_if_idle(self):
        with self._guard:
            if self._pending:
                return False
            with self.disk.open(JOURNAL, os.O_RDWR) as descriptor:
                self.disk.truncate(descriptor, 0)
                self.disk.sync(descriptor)
            self._end = 0
            return True

from . import record
from .errors import FormatError
from .layout import JOURNAL


class LegacyJournal:
    """Read-only access to V1 directories that still use ``journal.bin``.

    New batches are persisted as per-commit segments; this class only replays
    intact legacy frames during recovery. A torn terminal frame (or any frame
    that fails validation) terminates the scan, exactly as V1 recovery did.
    """

    def __init__(self, disk):
        self.disk = disk

    def exists(self):
        return self.disk.exists(JOURNAL)

    def scan(self):
        if not self.exists():
            return [], 0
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

    def remove(self):
        if self.exists():
            self.disk.unlink(JOURNAL)
            self.disk.sync_directory()

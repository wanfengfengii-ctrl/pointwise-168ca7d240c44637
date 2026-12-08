from .checkpoint import CheckpointStore
from .compactor import Compactor
from .disk import Disk
from .hooks import StorageEvents
from .journal import LegacyJournal
from .keys import KeyRange, key_bytes
from .recovery import restore
from .segment import SegmentLog
from .writer import BatchWriter


class Vault:
    def __init__(self, path, hook=None):
        self._disk = Disk(path)
        events = StorageEvents(hook)
        self._events = events
        self._checkpoint = CheckpointStore(self._disk, events)
        self._legacy_journal = LegacyJournal(self._disk)
        self._segments = SegmentLog(self._disk)
        self._state = restore(
            self._checkpoint, self._legacy_journal, self._segments)
        self._writer = BatchWriter(self._state, self._segments, events)
        self._compactor = Compactor(
            self._state, self._checkpoint, self._segments, self._legacy_journal)
        self._closed = False

    def _check_open(self):
        if self._closed:
            raise RuntimeError('vault is closed')

    @property
    def disk_peak(self):
        return self._disk.peak

    def write(self, mapping, tag=''):
        self._check_open()
        return self._writer.write(mapping, tag)

    def get(self, key):
        self._check_open()
        key_bytes(key)
        return self._state.get(key)

    def snapshot(self, start=None, stop=None):
        self._check_open()
        return self._state.open_view(KeyRange(start, stop))

    def compact(self):
        self._check_open()
        return self._compactor.compact()

    def close(self):
        self._closed = True

    def __enter__(self):
        self._check_open()
        return self

    def __exit__(self, *exc):
        self.close()

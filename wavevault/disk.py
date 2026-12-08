import os
import threading
from contextlib import contextmanager
from pathlib import Path

from .space import SpaceGauge


class Disk:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._space = SpaceGauge(self.root)
        self._space.observe()

    @property
    def peak(self):
        with self._lock:
            return self._space.peak

    def exists(self, name):
        return (self.root / name).exists()

    def names(self):
        return [path.name for path in self.root.iterdir() if path.is_file()]

    @contextmanager
    def open(self, name, flags=os.O_RDONLY):
        with self._lock:
            descriptor = os.open(self.root / name, flags, 0o600)
            self._space.opened(descriptor)
        try:
            yield descriptor
        finally:
            with self._lock:
                os.close(descriptor)
                self._space.closed(descriptor)

    def size(self, descriptor):
        return os.fstat(descriptor).st_size

    def write(self, descriptor, data, offset):
        view = memoryview(data)
        position = 0
        while position < len(view):
            with self._lock:
                written = os.pwrite(descriptor, view[position:], offset + position)
                if written <= 0:
                    raise OSError('storage write made no progress')
                self._space.observe()
            position += written

    def read(self, descriptor, size, offset):
        parts = []
        remaining = size
        while remaining:
            data = os.pread(descriptor, remaining, offset)
            if not data:
                break
            parts.append(data)
            remaining -= len(data)
            offset += len(data)
        return b''.join(parts)

    def read_all(self, name):
        with self.open(name) as descriptor:
            return self.read(descriptor, self.size(descriptor), 0)

    def truncate(self, descriptor, size):
        with self._lock:
            os.ftruncate(descriptor, size)
            self._space.observe()

    def sync(self, descriptor):
        os.fsync(descriptor)

    def replace(self, source, target):
        with self._lock:
            os.replace(self.root / source, self.root / target)
            self._space.observe()

    def unlink(self, name):
        with self._lock:
            try:
                os.unlink(self.root / name)
            except FileNotFoundError:
                return
            self._space.observe()

    def sync_directory(self):
        descriptor = os.open(self.root, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

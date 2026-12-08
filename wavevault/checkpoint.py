import os

from . import manifest, table
from .layout import CURRENT_TEMP, is_table_artifact, is_segment_temp, run_name, run_temp


class CheckpointStore:
    def __init__(self, disk, events):
        self.disk = disk
        self.events = events
        self.current = manifest.load(disk)

    def rows(self):
        if self.current.table is None:
            return []
        return table.decode(self.disk.read_all(self.current.table))

    def cleanup(self):
        for name in self.disk.names():
            if name == CURRENT_TEMP or is_table_artifact(name) or is_segment_temp(name):
                if name != self.current.table:
                    self.disk.unlink(name)
        self.disk.sync_directory()

    def prepare(self, rows):
        number = self.current.generation + 1
        target = run_name(number)
        temporary = run_temp(number)
        content = table.encode(rows)
        middle = max(1, len(content) // 2)
        with self.disk.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY) as descriptor:
            self.disk.write(descriptor, content[:middle], 0)
            self.disk.sync(descriptor)
            self.events.emit('compact-partial')
            self.disk.write(descriptor, content[middle:], middle)
            self.disk.sync(descriptor)
        self.disk.replace(temporary, target)
        self.disk.sync_directory()
        return target

    def install(self, prepared, through):
        previous = self.current.table
        updated = manifest.Manifest(prepared, through)
        manifest.publish(self.disk, updated)
        self.current = updated
        if previous is not None and previous != prepared:
            self.disk.unlink(previous)
            self.disk.sync_directory()

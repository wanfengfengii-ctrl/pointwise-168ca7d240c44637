from .index import VersionIndex
from .state import VersionState


def restore(checkpoint, journal):
    index = VersionIndex()
    through = checkpoint.current.through
    index.apply(through, checkpoint.rows())
    records, good_end = journal.scan()
    position = through
    for entry in records:
        position = max(position, entry.serial)
        if entry.serial > through:
            index.apply(entry.serial, entry.rows)
    journal.repair_tail(good_end)
    checkpoint.cleanup()
    index.keep_latest()
    return VersionState(index, position)

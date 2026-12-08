from .index import VersionIndex
from .state import VersionState


def restore(checkpoint, legacy_journal, segments):
    """Rebuild the in-memory state from every durable batch.

    Sources, in order of durability semantics:

    * the compacted table named by CURRENT (rows visible at ``through``);
    * intact frames of a legacy V1 ``journal.bin``;
    * per-commit segment files, each of which is fully durable or absent.

    A half-written batch only leaves an ignored ``.tmp`` file, so it can never
    hide a later good batch. Records at or below the checkpoint position are
    already represented by the table and are skipped.
    """
    index = VersionIndex()
    through = checkpoint.current.through
    index.apply(through, checkpoint.rows())

    legacy, _ = legacy_journal.scan()
    segment_records = segments.scan()

    records = {}
    for entry in legacy:
        records[entry.serial] = entry.rows
    for entry in segment_records:
        records[entry.serial] = entry.rows

    position = through
    for serial in sorted(records):
        position = max(position, serial)
        if serial > through:
            index.apply(serial, records[serial])

    # Tidy leftovers from interrupted runs before accepting new batches.
    segments.drop_temporaries()
    checkpoint.cleanup()
    index.keep_latest()
    return VersionState(index, position)

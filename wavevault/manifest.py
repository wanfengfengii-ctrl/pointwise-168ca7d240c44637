import json
from dataclasses import dataclass
from typing import Optional

from .atomic import write_atomic
from .errors import FormatError
from .layout import CURRENT, CURRENT_TEMP, run_number


@dataclass(frozen=True)
class Manifest:
    table: Optional[str]
    through: int

    @property
    def generation(self):
        return 0 if self.table is None else run_number(self.table)


def load(disk):
    if not disk.exists(CURRENT):
        return Manifest(None, 0)
    try:
        data = json.loads(disk.read_all(CURRENT))
        name = data['table']
        through = data['through']
        run_number(name)
        if type(through) is not int or through < 0:
            raise ValueError('invalid checkpoint position')
    except (ValueError, KeyError, TypeError) as exc:
        raise FormatError('invalid CURRENT descriptor') from exc
    return Manifest(name, through)


def publish(disk, manifest):
    data = json.dumps({'table': manifest.table, 'through': manifest.through},
                      sort_keys=True, separators=(',', ':')).encode('utf-8')
    write_atomic(disk, CURRENT, CURRENT_TEMP, data)

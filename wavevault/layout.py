import re

JOURNAL = 'journal.bin'
CURRENT = 'CURRENT'
CURRENT_TEMP = '.current.tmp'
_RUN = re.compile(r'run-([1-9][0-9]*)\.bin\Z')
_TEMP = re.compile(r'run-([1-9][0-9]*)\.tmp\Z')
# One segment per committed batch, named by its commit position.
_SEGMENT = re.compile(r'seg-([1-9][0-9]*)\.bin\Z')
_SEGMENT_TEMP = re.compile(r'seg-[1-9][0-9]*\.tmp\Z')


def run_name(number):
    if number <= 0:
        raise ValueError('invalid table generation')
    return f'run-{number}.bin'


def run_temp(number):
    if number <= 0:
        raise ValueError('invalid table generation')
    return f'run-{number}.tmp'


def run_number(name):
    match = _RUN.fullmatch(name)
    if match is None:
        raise ValueError('invalid table filename')
    return int(match.group(1))


def is_table_artifact(name):
    return bool(_RUN.fullmatch(name) or _TEMP.fullmatch(name))


def segment_name(position):
    if position <= 0:
        raise ValueError('invalid segment position')
    return f'seg-{position}.bin'


def segment_temp(token):
    return f'seg-{token}.tmp'


def segment_position(name):
    match = _SEGMENT.fullmatch(name)
    if match is None:
        raise ValueError('invalid segment filename')
    return int(match.group(1))


def is_segment(name):
    return bool(_SEGMENT.fullmatch(name))


def is_segment_temp(name):
    return bool(_SEGMENT_TEMP.fullmatch(name))

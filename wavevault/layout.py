import re

JOURNAL = 'journal.bin'
CURRENT = 'CURRENT'
CURRENT_TEMP = '.current.tmp'
_RUN = re.compile(r'run-([1-9][0-9]*)\.bin\Z')
_TEMP = re.compile(r'run-([1-9][0-9]*)\.tmp\Z')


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

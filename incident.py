import argparse
import hashlib
import json
import os
import selectors
import signal
import struct
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from wavevault import Vault, review

MARKER = 'BATCH_VISIBILITY_RECOVERY_MISMATCH'
MIB = 1024 * 1024
LIMIT = 40 * MIB
CASES = ('half-a', 'half-after-b', 'after-a')


def batches(payload_mib):
    each = 64 if payload_mib == 0 else payload_mib * MIB // 2
    if each < 8 or each % 8:
        raise ValueError('each waveform must occupy a positive multiple of eight bytes')

    def waveform(samples):
        return struct.pack('<hhhh', *samples) * (each // 8)

    return ({'k': waveform((-7, 4, 0, 2)), 'x': waveform((-3, 7, 8, 1))},
            {'k': waveform((11, 12, 13, 14)), 'y': waveform((-9, 6, 3, 0))})


def ordered(mapping):
    return sorted(mapping.items())


def describe(rows):
    results = review(rows)
    for result, (_, raw) in zip(results, rows):
        result['bytes'] = len(raw)
        result['sha256'] = hashlib.sha256(raw).hexdigest()
    return results


def read_current(vault):
    with vault.snapshot() as view:
        return view.rows()


class Task:
    def __init__(self, operation):
        self.done = threading.Event()
        self.value = None
        self.error = None

        def run():
            try:
                self.value = operation()
            except BaseException as exc:
                self.error = exc
            finally:
                self.done.set()

        self.thread = threading.Thread(target=run, daemon=True)
        self.thread.start()

    def result(self):
        if not self.done.wait(30):
            raise RuntimeError('operation did not finish at the observation gate')
        if self.error is not None:
            raise RuntimeError('worker operation failed') from self.error
        self.thread.join()
        return self.value


def reached(event, description):
    if not event.wait(30):
        raise RuntimeError(f'observation gate not reached: {description}')


def worker(root, cut, payload_mib):
    a, b = batches(payload_mib)
    at_a = threading.Event()
    release_a = threading.Event()
    at_compact = threading.Event()
    release_compact = threading.Event()

    def hook(event, tag):
        if event == 'batch-partial' and tag == 'A':
            at_a.set()
            release_a.wait()
        elif event == 'compact-partial':
            at_compact.set()
            release_compact.wait()

    vault = Vault(root, hook=hook)
    a_task = Task(lambda: vault.write(a, tag='A'))
    reached(at_a, 'A partial')
    if cut == 'half-a':
        compact_task = Task(vault.compact)
        reached(at_compact, 'compact partial')
        b_receipt = Task(lambda: vault.write(b, tag='B')).result()
    else:
        b_receipt = Task(lambda: vault.write(b, tag='B')).result()
        compact_task = Task(vault.compact)
        reached(at_compact, 'compact partial')

    if a_task.done.is_set():
        raise RuntimeError('A did not remain at its observation gate')
    old_view = vault.snapshot()
    old_before = old_view.rows()
    release_compact.set()
    compact_task.result()
    if a_task.done.is_set():
        raise RuntimeError('A returned before its gate was released')

    a_receipt = None
    expected_current = dict(b)
    if cut == 'after-a':
        release_a.set()
        a_receipt = a_task.result()
        expected_current.update(a)

    old_after = old_view.rows()
    current = read_current(vault)
    observed = {
        'ready': True,
        'cut': cut,
        'a_receipt': a_receipt,
        'b_receipt': b_receipt,
        'compact_finished': True,
        'a_released': release_a.is_set(),
        'old_before_ok': old_before == ordered(b),
        'old_after_ok': old_after == ordered(b),
        'current_ok': current == ordered(expected_current),
        'old_before': describe(old_before),
        'old_after': describe(old_after),
        'current': describe(current),
        'peak_bytes': vault.disk_peak,
    }
    old_view.close()
    print(json.dumps(observed, ensure_ascii=False), flush=True)
    threading.Event().wait()


def kill_at_observation(root, cut, payload_mib):
    argv = [sys.executable, '-B', str(Path(__file__).resolve()),
            '--worker', str(root), '--cut', cut, '--payload-mib', str(payload_mib)]
    child = subprocess.Popen(argv, stdout=subprocess.PIPE, text=True)
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ)
            if not selector.select(90):
                raise RuntimeError('child produced no observation')
            line = child.stdout.readline()
        if not line:
            raise RuntimeError('child exited without an observation')
        observed = json.loads(line)
        if observed.get('ready') is not True or observed.get('cut') != cut:
            raise RuntimeError('invalid child observation')
        if child.poll() is not None:
            raise RuntimeError('child exited before interruption')
        os.kill(child.pid, signal.SIGKILL)
        code = child.wait(timeout=20)
        if code != -signal.SIGKILL:
            raise RuntimeError(f'unexpected child exit code {code}')
        observed['exit_code'] = code
        return observed
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=20)
        child.stdout.close()


def run_case(cut, payload_mib):
    a, b = batches(payload_mib)
    expected = dict(b)
    if cut == 'after-a':
        expected.update(a)
    with tempfile.TemporaryDirectory(prefix='wavevault-incident-') as root:
        observed = kill_at_observation(root, cut, payload_mib)
        with Vault(root) as reopened:
            actual = read_current(reopened)
            reopened.write({'z': b'\x01\x00'}, tag='continued')
            continued = read_current(reopened)
            expected_continued = dict(expected)
            expected_continued['z'] = b'\x01\x00'
            peak = max(observed['peak_bytes'], reopened.disk_peak)
        observed['reopened'] = describe(actual)
        observed['expected_reopened'] = describe(ordered(expected))
        observed['reopened_ok'] = actual == ordered(expected)
        observed['continued_ok'] = continued == ordered(expected_continued)
        observed['peak_bytes'] = peak
        observed['space_ok'] = peak <= LIMIT if payload_mib == 8 else True
        print(json.dumps(observed, ensure_ascii=False, sort_keys=True))
        checks = ('old_before_ok', 'old_after_ok', 'current_ok',
                  'reopened_ok', 'continued_ok', 'space_ok')
        return all(observed[field] for field in checks)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cut', choices=(*CASES, 'all'), default='all')
    parser.add_argument('--payload-mib', type=int, choices=(0, 8), default=8)
    parser.add_argument('--worker', help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    if arguments.worker is not None:
        if arguments.cut not in CASES:
            parser.error('a worker requires one cut')
        worker(arguments.worker, arguments.cut, arguments.payload_mib)
        return 0
    cases = CASES if arguments.cut == 'all' else (arguments.cut,)
    results = [run_case(cut, arguments.payload_mib) for cut in cases]
    if not all(results):
        print(MARKER)
        return 1
    print('全部班次的原样、重开结果及资源核对通过')
    return 0


if __name__ == '__main__':
    sys.exit(main())

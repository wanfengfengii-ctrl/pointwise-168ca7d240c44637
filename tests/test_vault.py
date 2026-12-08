import os
import tempfile
import threading
import unittest
from pathlib import Path

from wavevault import Vault, encode_samples, review
from wavevault.errors import ClosedView
from wavevault.space import logical_bytes
from wavevault.batch import encode_batch
from wavevault.record import encode


class VaultTests(unittest.TestCase):
    def test_batch_points_ranges_and_review(self):
        with tempfile.TemporaryDirectory() as root, Vault(root) as vault:
            a = encode_samples([-8, 3, 5])
            b = encode_samples([7, 7])
            vault.write({'d': b, 'a': a, 'c': b''})
            self.assertEqual(vault.get('a'), a)
            self.assertIsNone(vault.get('missing'))
            with vault.snapshot('a', 'd') as view:
                self.assertEqual(view.rows(), [('a', a), ('c', b'')])
                self.assertEqual(review(view.rows()), [
                    {'key': 'a', 'count': 3, 'peak_to_peak': 13},
                    {'key': 'c', 'count': 0, 'peak_to_peak': None},
                ])

    def test_rejected_batch_changes_nothing(self):
        with tempfile.TemporaryDirectory() as root, Vault(root) as vault:
            first = encode_samples([42])
            vault.write({'k': first})
            with self.assertRaises(ValueError):
                vault.write({'k': b'\x00', 'new': b''})
            with self.assertRaises(ValueError):
                vault.write({})
            with self.assertRaises(ValueError):
                vault.write({'': b''})
            with vault.snapshot() as view:
                self.assertEqual(view.rows(), [('k', first)])

    def test_snapshot_and_reopen(self):
        with tempfile.TemporaryDirectory() as root:
            with Vault(root) as vault:
                original = encode_samples([1, 2])
                newer = encode_samples([-4, 6])
                vault.write({'k': original})
                with vault.snapshot() as before:
                    vault.write({'k': newer, 'z': original})
                    vault.compact()
                    self.assertEqual(before.rows(), [('k', original)])
                    with vault.snapshot() as now:
                        self.assertEqual(now.rows(), [('k', newer), ('z', original)])
                with self.assertRaises(ClosedView):
                    before.rows()
            with Vault(root) as reopened:
                self.assertEqual(reopened.get('k'), newer)
                self.assertEqual(reopened.get('z'), original)
                reopened.write({'p': original})
            with Vault(root) as reopened:
                self.assertEqual(reopened.get('p'), original)

    def test_quiet_compaction_reclaims_history(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            with Vault(root) as vault:
                for value in range(6):
                    raw = encode_samples([value, -value]) * 16384
                    vault.write({'k': raw})
                before = logical_bytes(path)
                vault.compact()
                after = logical_bytes(path)
                self.assertLess(after, before // 2)
                self.assertEqual(vault.get('k'), raw)
            with Vault(root) as reopened:
                self.assertEqual(reopened.get('k'), raw)

    def test_torn_terminal_record(self):
        with tempfile.TemporaryDirectory() as root:
            old = encode_samples([-1, 8])
            with Vault(root) as vault:
                serial = vault.write({'old': old})
            body = encode_batch([('damaged', encode_samples([4, 9]))])
            with open(Path(root) / 'journal.bin', 'ab') as stream:
                stream.write(encode(serial + 1, body)[:-3])
                stream.flush()
                os.fsync(stream.fileno())
            with Vault(root) as vault:
                self.assertEqual(vault.get('old'), old)
                self.assertIsNone(vault.get('damaged'))
                vault.write({'later': old})
            with Vault(root) as vault:
                self.assertEqual(vault.get('later'), old)
                self.assertIsNone(vault.get('damaged'))

    def test_reader_during_compaction(self):
        reached = threading.Event()
        proceed = threading.Event()
        finished = threading.Event()
        failures = []

        def hook(event, tag):
            if event == 'compact-partial':
                reached.set()
                if not proceed.wait(15):
                    raise RuntimeError('compaction gate timed out')

        with tempfile.TemporaryDirectory() as root, Vault(root, hook=hook) as vault:
            raw = encode_samples([-13, 2])
            vault.write({'k': raw})

            def compact():
                try:
                    vault.compact()
                except Exception as exc:
                    failures.append(exc)
                finally:
                    finished.set()

            thread = threading.Thread(target=compact, daemon=True)
            thread.start()
            try:
                self.assertTrue(reached.wait(15))
                with vault.snapshot() as reading:
                    self.assertEqual(reading.rows(), [('k', raw)])
            finally:
                proceed.set()
                self.assertTrue(finished.wait(15))
                thread.join()
            self.assertEqual(failures, [])
            self.assertEqual(vault.get('k'), raw)


if __name__ == '__main__':
    unittest.main()

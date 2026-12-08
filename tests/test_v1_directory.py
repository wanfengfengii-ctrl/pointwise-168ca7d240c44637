import json
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from wavevault import Vault


def v1_body(key, value):
    encoded = key.encode('utf-8')
    return struct.pack('<IHI', 1, len(encoded), len(value)) + encoded + value


class ExistingDirectoryTests(unittest.TestCase):
    def test_existing_table_and_journal(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)
            old = struct.pack('<hh', -2, 5)
            updated = struct.pack('<hh', 4, 11)
            body = v1_body('k', old)
            (path / 'run-1.bin').write_bytes(
                struct.pack('<4sII', b'WVT1', len(body), zlib.crc32(body)) + body)
            (path / 'CURRENT').write_text(json.dumps({'table': 'run-1.bin', 'through': 3}))
            body = v1_body('k', updated)
            (path / 'journal.bin').write_bytes(
                struct.pack('<4sQII', b'WVL1', 4, len(body), zlib.crc32(body)) + body)
            with Vault(root) as vault:
                self.assertEqual(vault.get('k'), updated)
                vault.write({'new': old})
                vault.compact()
            with Vault(root) as vault:
                with vault.snapshot() as reading:
                    self.assertEqual(reading.rows(), [('k', updated), ('new', old)])


if __name__ == '__main__':
    unittest.main()

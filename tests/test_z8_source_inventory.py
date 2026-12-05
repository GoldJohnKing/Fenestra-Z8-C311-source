"""Keep the public distribution verifiable without changing upstream snapshots."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify_z8_source as inventory


class SourceInventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.port = self.root / inventory.INVENTORY
        self.source = self.root / inventory.UPSTREAM
        self.source.write_bytes(b'{"files": []}\n')
        (self.root / 'sample.c').write_bytes(b'// sample\n')
        index = patch.object(inventory, 'tracked', side_effect=lambda root: {'sample.c', inventory.UPSTREAM})
        index.start()
        self.addCleanup(index.stop)

    def test_public_inventories_cover_each_file_without_a_cycle(self):
        self.port.write_text(json.dumps(dict(revision='public-source',
                                            files={inventory.UPSTREAM: 'old'})), encoding='utf-8')
        inventory.update(self.root)
        self.assertEqual(inventory.verify(self.root), 1)
        self.assertNotIn(inventory.UPSTREAM, inventory.load(self.root)['files'])
        self.assertFalse(any(inventory.update(self.root).values()))
        # An edit to port metadata should fail even if all the source hashes still match.
        self.port.write_bytes(self.port.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'distribution inventory differs'):
            inventory.verify(self.root)
        inventory.update(self.root)
        outer = json.loads(self.source.read_bytes())
        outer['files'].pop()
        self.source.write_text(json.dumps(outer), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'distribution inventory differs'):
            inventory.verify(self.root)

    def test_local_port_keeps_the_upstream_snapshot(self):
        self.port.write_bytes(b'{"files": {}}\n')
        old = self.source.read_bytes()
        inventory.update(self.root)
        self.assertEqual(inventory.verify(self.root), 2)
        self.assertEqual(self.source.read_bytes(), old)
        self.source.write_bytes(old + b'\n')
        with self.assertRaisesRegex(ValueError, 'source identity differs'):
            inventory.verify(self.root)

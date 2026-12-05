"""Verify the hash lock and the unpacked SP single-point detection snapshot."""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import prepare_sp_af_toolkit as vendor

DATA_FILES = (
    'data/af0447-spans-lite.json',
    'data/af0447-spans.json',
    'data/arena_v35.bin',
    'data/core-hooks.json',
    'data/core-lite-hooks.json',
    'data/core.bin',
    'data/core_lite.bin',
    'data/patches-lite.json',
    'data/patches.json',
)
DOCS_FILES = (
    'docs/01-mechanism.md',
    'docs/02-build.md',
    'docs/03-merge-with-NFP.md',
    'docs/04-test-record.md',
    'docs/05-known-issues.md',
)
COMMIT_PREFIX = 'f1f6ac97'


class SpAfVendorTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(vendor.LOCK.is_file(), 'run scripts/prepare_sp_af_toolkit.py --fetch first')
        self.lock = json.loads(vendor.LOCK.read_text(encoding='utf-8'))

    def test_lock_pins_the_upstream_source(self):
        self.assertEqual(self.lock['schema'], 'fenestra.sp-af-upstream/v1')
        self.assertEqual(self.lock['repository'], 'https://github.com/South-Bridge/z8-single-point-subject-detection')
        self.assertEqual(self.lock['release_tag'], 'v36-lite')
        self.assertTrue(self.lock['source_commit'].startswith(COMMIT_PREFIX), self.lock['source_commit'])

    def test_lock_covers_exactly_the_pinned_file_set(self):
        self.assertEqual(set(self.lock['files']), set(vendor.FILES))
        for name in DATA_FILES + DOCS_FILES + ('LICENSE', 'NOTICE'):
            self.assertIn(name, self.lock['files'])

    def test_lock_values_are_well_formed(self):
        for name, row in self.lock['files'].items():
            self.assertRegex(row['sha256'], r'^[0-9a-f]{64}$', name)
            self.assertIsInstance(row['bytes'], int)
            self.assertGreaterEqual(row['bytes'], 0, name)

    @unittest.skipUnless(vendor.OUTPUT.exists(), 'optional SP snapshot missing')
    def test_lock_matches_the_unpacked_files(self):
        for name, row in self.lock['files'].items():
            payload = (vendor.OUTPUT / name).read_bytes()
            self.assertEqual(len(payload), row['bytes'], name)
            self.assertEqual(hashlib.sha256(payload).hexdigest(), row['sha256'], name)

    @unittest.skipUnless(vendor.OUTPUT.exists(), 'optional SP snapshot missing')
    def test_unpacked_directory_carries_upstream_license_and_notice(self):
        self.assertTrue((vendor.OUTPUT / 'LICENSE').is_file())
        self.assertTrue((vendor.OUTPUT / 'NOTICE').is_file())

    def test_source_inventory_registers_the_vendor_directory(self):
        rows = json.loads((ROOT / 'SOURCE-INVENTORY.json').read_text(encoding='utf-8'))['files']
        registered = {row['path'] for row in rows}
        self.assertIn('vendor/SP-z8-spd-v36lite.lock.json', registered)

    def test_prepare_rejects_a_missing_file(self):
        with tempfile.TemporaryDirectory() as temp:
            empty = Path(temp) / 'SP-empty'
            empty.mkdir()
            lock_copy = Path(temp) / 'lock.json'
            lock_copy.write_bytes(vendor.LOCK.read_bytes())
            with self.assertRaises(ValueError):
                vendor.verify(lock_path=lock_copy, output=empty)

    @unittest.skipUnless(shutil.which('git'), 'git is required to fetch a snapshot')
    def test_fetch_verifies_raw_bytes_before_installing_and_keeps_the_lock(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            repo, output, lock = root / 'source', root / 'snapshot', root / 'lock.json'
            repo.mkdir()

            def git(*args):
                return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True).stdout

            git('init')
            # A checkout of this tag would produce CRLF, even on Linux.
            payload = b'one\ntwo\n'
            (repo / '.gitattributes').write_bytes(b'row.txt text eol=crlf\n')
            (repo / 'row.txt').write_bytes(payload)
            git('-c', 'core.safecrlf=false', 'add', '.gitattributes', 'row.txt')
            git('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                '-c', 'commit.gpgsign=false', 'commit', '-m', 'fixture')
            git('-c', 'tag.gpgsign=false', 'tag', vendor.TAG)
            commit = git('rev-parse', 'HEAD').decode().strip()
            row = {'bytes': len(payload), 'sha256': '0' * 64}
            metadata = dict(self.lock, source_commit=commit, files={'row.txt': row})
            with patch.multiple(vendor, OUTPUT=output, LOCK=lock, FILES=('row.txt',), EXPECTED_COMMIT=commit):
                invalid = json.dumps(metadata).encode()
                lock.write_bytes(invalid)
                with self.assertRaisesRegex(ValueError, 'snapshot file differs'):
                    vendor.fetch(repo.as_uri())
                self.assertFalse(output.exists())
                self.assertEqual(lock.read_bytes(), invalid)
                row['sha256'] = hashlib.sha256(payload).hexdigest()
                expected = json.dumps(metadata).encode()
                lock.write_bytes(expected)
                self.assertEqual(vendor.fetch(repo.as_uri()), 1)
                self.assertEqual((output / 'row.txt').read_bytes(), payload)
                self.assertEqual((output / 'FENESTRA-PROVENANCE.json').read_bytes(), expected)
                self.assertEqual(lock.read_bytes(), expected)


if __name__ == '__main__':
    unittest.main()

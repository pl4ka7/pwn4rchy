"""Portable integrity checks for the release manifest and archive snapshot."""

from hashlib import sha256
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'omarchy'))
from common import PwnError
from release_policy import manifest_bytes
from signed_archive import copy_limited


class ReleaseSnapshotTests(unittest.TestCase):
    def test_checkout_manifest_matches_strict_schema(self):
        manifest = manifest_bytes((ROOT / 'RELEASE.json').read_bytes())
        self.assertEqual(manifest['format'], 1)
        self.assertGreater(manifest['sequence'], 0)

    def test_copy_reports_digest_of_exact_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            source, snapshot = (Path(directory) / name for name in ('input', 'snapshot'))
            content = b'harmless archive snapshot fixture'
            source.write_bytes(content)
            self.assertEqual(copy_limited(source, snapshot, len(content)),
                             sha256(content).hexdigest())
            self.assertEqual(snapshot.read_bytes(), content)

    def test_copy_enforces_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            source, snapshot = (Path(directory) / name for name in ('input', 'snapshot'))
            source.write_bytes(b'12345')
            with self.assertRaises(PwnError):
                copy_limited(source, snapshot, 4)
            self.assertEqual(snapshot.stat().st_size, 0)

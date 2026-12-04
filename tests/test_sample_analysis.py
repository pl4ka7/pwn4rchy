import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
from common import PwnError
import sample_analysis


class SampleTests(unittest.TestCase):
    def test_inspection_hashes_without_executing_sample(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            marker = root / 'executed'
            sample = root / 'sample'
            data = f'#!/bin/sh\ntouch "{marker}"\n'.encode()
            sample.write_bytes(data)
            sample.chmod(0o755)
            report = sample_analysis.inspect_file(sample)
            self.assertEqual(report['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(report['size'], len(data))
            self.assertFalse(marker.exists())

    def test_bad_pe_and_file_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            sample = Path(directory) / 'truncated-pe'
            sample.write_bytes(b'MZ' + b'\0' * 64)
            report = sample_analysis.inspect_file(sample)
            self.assertIn(report['pe']['status'], {'invalid or unsupported PE', 'python-pefile unavailable'})
            with patch.object(sample_analysis, 'MAX_SIZE', 4):
                with self.assertRaises(PwnError):
                    sample_analysis.inspect_file(sample)


if __name__ == '__main__':
    unittest.main()

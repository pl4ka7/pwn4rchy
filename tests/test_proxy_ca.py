import argparse
from contextlib import redirect_stdout
from io import StringIO
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import pwn


@unittest.skipUnless(shutil.which('openssl'), 'openssl is required')
class ProxyCertificateTests(unittest.TestCase):
    def generate(self, root, cn, constraint):
        path, key = root / 'cert.pem', root / 'key.pem'
        subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'ec',
                        '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-days', '1',
                        '-subj', '/CN=' + cn, '-addext', 'basicConstraints=critical,' + constraint,
                        '-keyout', str(key), '-out', str(path)],
                       capture_output=True, check=True, timeout=15)
        return path

    def inspect(self, path):
        output = StringIO()
        with patch.object(pwn, 'run') as mutation, redirect_stdout(output):
            self.assertEqual(pwn.inspect_proxy_ca(argparse.Namespace(path=str(path))), 0)
            mutation.assert_not_called()
        return json.JSONDecoder().raw_decode(output.getvalue())[0]

    def test_pem_and_der_report_same_fingerprint_and_ca(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            pem = self.generate(root, 'Synthetic Proxy CA', 'CA:TRUE')
            der = subprocess.run(['/usr/bin/openssl', 'x509', '-in', str(pem), '-outform', 'DER'],
                                 capture_output=True, check=True).stdout
            binary = root / 'cert.der'
            binary.write_bytes(der)
            first, second = self.inspect(pem), self.inspect(binary)
            self.assertEqual(first, second)
            self.assertEqual(first['sha256'], hashlib.sha256(der).hexdigest())
            self.assertTrue(first['ca_marked'])
            self.assertIn('Synthetic Proxy CA', first['subject'])
            self.assertIn('proxy-ca', desktop.menu_rows({})['pwn4rchy.network.proxy-ca']['action'])

    def test_subject_cannot_mimic_ca_constraint_and_bundle_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            pem = self.generate(root, 'CA:TRUE', 'CA:FALSE')
            self.assertFalse(self.inspect(pem)['ca_marked'])
            pem.write_bytes(pem.read_bytes() * 2)
            with self.assertRaisesRegex(common.PwnError, 'single certificate'):
                self.inspect(pem)

    def test_invalid_or_oversized_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'invalid'
            for payload in (b'not a certificate', b'x' * (1024 * 1024 + 1)):
                path.write_bytes(payload)
                with self.subTest(size=len(payload)), self.assertRaises(common.PwnError):
                    self.inspect(path)


if __name__ == '__main__':
    unittest.main()

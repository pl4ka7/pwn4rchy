#!/usr/bin/env python3
"""Inspect an ephemeral synthetic CA without changing the VM trust store."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
anchors = Path('/etc/ca-certificates/trust-source/anchors')
bundle = Path('/etc/ca-certificates/extracted/tls-ca-bundle.pem')


def signature(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def trust_state():
    return sorted((path.name, signature(path)) for path in anchors.iterdir()), signature(bundle)


with tempfile.TemporaryDirectory(prefix='pwn-proxy-ca-') as name:
    root = Path(name)
    cert, key = root / 'fixture.pem', root / 'key.pem'
    subprocess.run(['/usr/bin/openssl', 'req', '-x509', '-newkey', 'ec',
                    '-pkeyopt', 'ec_paramgen_curve:prime256v1', '-nodes', '-days', '1',
                    '-subj', '/CN=Pwn4rchy VM Fixture', '-addext', 'basicConstraints=critical,CA:TRUE',
                    '-keyout', str(key), '-out', str(cert)], capture_output=True, check=True, timeout=15)
    before = trust_state()
    result = subprocess.run([pwn, 'proxy-ca', str(cert)], capture_output=True, text=True, timeout=15, check=True)
    data = json.JSONDecoder().raw_decode(result.stdout)[0]
    der = subprocess.run(['/usr/bin/openssl', 'x509', '-in', str(cert), '-outform', 'DER'],
                         capture_output=True, check=True).stdout
    assert data['ca_marked'] and data['sha256'] == hashlib.sha256(der).hexdigest(), data
    assert 'Pwn4rchy VM Fixture' in data['subject']
    assert trust_state() == before
    print('PROXY_CA_INSPECTION_TRUST_STORE_UNCHANGED_OK', flush=True)

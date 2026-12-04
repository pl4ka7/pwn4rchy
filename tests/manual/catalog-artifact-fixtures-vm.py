#!/usr/bin/env python3
"""Validate local artifact launchers with deterministic, non-sensitive fixtures."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

pwn = str(Path.home() / '.local/bin/pwn')
with tempfile.TemporaryDirectory(prefix='pwn-artifacts-') as tmp:
    root = Path(tmp)
    env = {**os.environ, 'LC_ALL':'C', 'HOME':tmp, 'XDG_CONFIG_HOME':str(root/'config'),
           'XDG_DATA_HOME':str(root/'data'), 'XDG_STATE_HOME':str(root/'state')}
    data = b'PWN_SYNTHETIC_MARKER\n'
    sample = root / 'sample.txt'
    sample.write_bytes(data)
    other = root / 'other.txt'
    other.write_text('Different harmless content\n')
    rules = root / 'rules.yar'
    rules.write_text('rule fixture_marker { strings: $marker = "PWN_SYNTHETIC_MARKER" condition: $marker }\n')
    source = root / 'fixture.py'
    source.write_text('assert True\n')
    report = root / 'report.sarif'
    report.write_text(json.dumps({'version':'2.1.0','runs':[{'tool':{'driver':{'name':'synthetic-scanner'}},
        'results':[{'ruleId':'SYN-001','level':'error','message':{'text':'synthetic\nmessage'},
                    'locations':[{'physicalLocation':{'artifactLocation':{'uri':'fixture.py'},'region':{'startLine':7}}}]},
                   {'ruleId':'SYN-002','message':{'text':'no location'}}]}]}))
    # Synthetic Ethernet / IPv4 / UDP frame saved to PCAP; never sent on a network.
    eth = bytes.fromhex('0200000000020200000000010800')
    ip = bytes.fromhex('450000210001000040110000c0000201c0000202')
    udp = struct.pack('!HHHH', 12345, 9999, 13, 0) + b'HELLO'
    frame = eth + ip + udp
    pcap = root / 'packet.pcap'
    pcap.write_bytes(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1) +
                     struct.pack('<IIII', 1, 0, len(frame), len(frame)) + frame)
    cases = [('sha256', [str(sample)], lambda p: p.returncode == 0 and hashlib.sha256(data).hexdigest() in p.stdout),
             ('yara-match', [str(rules), str(sample)], lambda p: p.returncode == 0 and 'fixture_marker' in p.stdout),
             ('yara-negative', [str(rules), str(other)], lambda p: p.returncode == 0 and not p.stdout.strip()),
             ('sarif', [str(report)], lambda p: p.returncode == 0 and 'synthetic-scanner — 2 risultati' in p.stdout and 'error  SYN-001  fixture.py:7  synthetic message' in p.stdout and 'non specificato  SYN-002' in p.stdout),
             ('bandit', [str(source)], lambda p: p.returncode == 1 and 'B101' in p.stdout),
             ('tcpdump', [str(pcap)], lambda p: p.returncode == 0 and '192.0.2.1.12345 > 192.0.2.2.9999' in p.stdout),
             ('tshark', [str(pcap)], lambda p: p.returncode == 0 and 'udp' in p.stdout.lower() and 'frames:1' in p.stdout)]
    results = []
    for name, args, check in cases:
        command = 'yara' if name.startswith('yara-') else name
        proc = subprocess.run([pwn, 'launch', command, *args], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=30)
        result = {'id':name, 'exit':proc.returncode, 'matched_expected':bool(check(proc)),
                  'stdout':proc.stdout[:4000], 'stderr':proc.stderr[:2000]}
        results.append(result)
    print(json.dumps(results, indent=2), flush=True)
    success = all(item['matched_expected'] for item in results)
    print('ARTIFACT_FIXTURES_OK', success, flush=True)
    raise SystemExit(0 if success else 1)

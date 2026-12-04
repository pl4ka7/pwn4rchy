#!/usr/bin/env python3
"""Run bounded local-only catalog launch checks in a disposable VM."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile

PWN = str(Path.home() / '.local/bin/pwn')
RUNTIME = Path.home() / '.local/share/pwn4rchy'

with tempfile.TemporaryDirectory(prefix='pwn-catalog-smoke-') as tmp:
    root = Path(tmp)
    (root / 'home').mkdir()
    (root / 'sample.py').write_text('answer = 42\n')
    (root / 'sample.txt').write_text('PWN4RCHY_SYNTHETIC_MARKER\n')
    (root / 'sample.pcap').write_bytes(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 1))
    (root / 'sample.sarif').write_text(json.dumps({'version': '2.1.0', 'runs': [{'tool': {'driver': {'name': 'fixture'}}, 'results': []}]}))
    env = {**os.environ, 'HOME': str(root / 'home'), 'LC_ALL': 'C', 'PATH': '/usr/bin:/bin',
           'XDG_CACHE_HOME': str(root / 'home/.cache'), 'XDG_CONFIG_HOME': str(root / 'home/.config'),
           'XDG_DATA_HOME': str(root / 'home/.local/share'), 'XDG_STATE_HOME': str(root / 'home/.local/state')}
    # Help/version checks do not scan hosts, require credentials or exercise hardware.
    help_tools = ['gcc', 'clang', 'nasm', 'afl', 'radare2', 'nmap', 'masscan', 'sqlmap',
                  'nikto', 'metasploit', 'pwndbg', 'pwntools', 'ropgadget', 'impacket',
                  'hashcat', 'john', 'hydra', 'aircrack', 'kismet', 'foremost', 'gnupg',
                  'torsocks', 'libfuzzer', 'gobuster', 'rustscan', 'exiftool', 'sleuthkit',
                  'scapy', 'strace', 'ltrace', 'hexyl', 'upx', 'tcpdump-live', 'tshark-live']
    cases = [(name, ['--', '--help']) for name in help_tools]
    cases += [
        ('interfaces', []), ('sockets', []), ('identity-local', []), ('mcp', []),
        ('file', [str(root / 'sample.txt')]), ('sha256', [str(root / 'sample.txt')]),
        ('bandit', [str(root / 'sample.py')]), ('elf', ['/usr/bin/true']),
        ('checksec', ['/usr/bin/true']), ('gdb', ['/usr/bin/true']),
        ('tcpdump', [str(root / 'sample.pcap')]), ('tshark', [str(root / 'sample.pcap')]),
        ('sarif', [str(root / 'sample.sarif')]),
        ('yara', [str(RUNTIME / 'fixtures/synthetic-marker.yar'), str(RUNTIME / 'fixtures/synthetic-marker.txt')]),
    ]
    results = []
    for name, args in cases:
        command = [PWN, 'launch', name, *args]
        try:
            run = subprocess.run(command, env=env, text=True, errors='replace',
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=30, check=False)
            results.append({'id': name, 'args': args, 'exit': run.returncode, 'output': run.stdout[:2500]})
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout or b''
            if isinstance(output, bytes):
                output = output.decode(errors='replace')
            results.append({'id': name, 'args': args, 'timeout': True, 'output': output[:2500]})
    print(json.dumps(results, indent=2))

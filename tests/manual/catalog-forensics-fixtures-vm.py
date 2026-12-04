#!/usr/bin/env python3
"""Exercise three catalog launchers on generated local fixtures only."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

PWN = str(Path.home() / '.local/bin/pwn')

def chunk(kind, data):
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))

with tempfile.TemporaryDirectory(prefix='pwn-forensics-') as tmp:
    root = Path(tmp)
    env = {**os.environ, 'HOME': tmp, 'LC_ALL': 'C', 'PATH': '/usr/bin:/bin',
           'XDG_CACHE_HOME': str(root / '.cache'), 'XDG_CONFIG_HOME': str(root / '.config'),
           'XDG_DATA_HOME': str(root / '.local/share'), 'XDG_STATE_HOME': str(root / '.local/state')}
    image = root / 'synthetic-mbr.img'
    with image.open('wb') as f:
        mbr = bytearray(512)
        mbr[446 + 4] = 0x83
        struct.pack_into('<II', mbr, 446 + 8, 2048, 2048)
        mbr[510:512] = b'\x55\xaa'
        f.write(mbr)
        f.truncate(4096 * 512)
    png = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00')) + chunk(b'IEND', b''))
    evidence = root / 'synthetic-blob.bin'
    evidence.write_bytes(bytes(1024) + png + bytes(1024))
    recovered = root / 'recovered'
    cases = [('radare2', ['-q', '-c', 'i', '/usr/bin/true']),
             ('sleuthkit', [str(image)]),
             ('foremost', ['-t', 'png', '-i', str(evidence), '-o', str(recovered)])]
    results = []
    for name, args in cases:
        try:
            proc = subprocess.run([PWN, 'launch', name, '--', *args], env=env, cwd=tmp, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
            item = {'id': name, 'exit': proc.returncode, 'output': proc.stdout[:3000]}
            if name == 'radare2':
                item['elf_seen'] = 'ELF64' in proc.stdout and 'x86' in proc.stdout
            if name == 'sleuthkit':
                item['synthetic_partition_seen'] = '2048' in proc.stdout and 'Linux' in proc.stdout
            if name == 'foremost':
                candidates = list(recovered.glob('png/*'))
                item['png_exactly_recovered'] = any(p.read_bytes() == png for p in candidates if p.is_file())
            results.append(item)
        except subprocess.TimeoutExpired as e:
            results.append({'id': name, 'timeout': True, 'output': str(e)})
    print(json.dumps(results, indent=2))
    ok = (all(x.get('exit') == 0 for x in results)
          and results[0].get('elf_seen') and results[1].get('synthetic_partition_seen')
          and results[2].get('png_exactly_recovered'))
    print('FIXTURES_ALL_OK=', bool(ok))
    raise SystemExit(0 if ok else 1)

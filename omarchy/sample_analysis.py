"""Static file triage. Never executes the inspected file."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

from common import PwnError

MAX_SIZE = 512 * 1024 * 1024
PE_MAX_SIZE = 64 * 1024 * 1024


def inspect_file(filename):
    path = Path(filename).expanduser().resolve(strict=True)
    if not path.is_file():
        raise PwnError('Choose a regular file for static analysis.')
    before = path.stat()
    if before.st_size > MAX_SIZE:
        raise PwnError('The file exceeds the 512 MiB static triage limit.')
    hashes = {'sha256': hashlib.sha256(), 'sha512': hashlib.sha512()}
    with path.open('rb') as source:
        header = source.read(64)
        source.seek(0)
        for block in iter(lambda: source.read(1024 * 1024), b''):
            for digest in hashes.values():
                digest.update(block)
    after = path.stat()
    if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns):
        raise PwnError('File changed during analysis; retry on a stable copy.')
    report = {'path': str(path), 'size': before.st_size,
              'sha256': hashes['sha256'].hexdigest(), 'sha512': hashes['sha512'].hexdigest(),
              'header_hex': header.hex(), 'format': None}
    if shutil.which('file'):
        try:
            result = subprocess.run(['file', '--brief', '--', str(path)], capture_output=True,
                                    text=True, errors='replace', timeout=12, check=False)
            report['format'] = result.stdout.strip()[:1024] if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            pass
    if header.startswith(b'MZ'):
        if before.st_size > PE_MAX_SIZE:
            report['pe'] = {'status': 'not parsed: file exceeds 64 MiB PE limit'}
        else:
            try:
                import pefile
                pe = pefile.PE(str(path), fast_load=True)
                try:
                    report['pe'] = {'status': 'parsed', 'machine': hex(pe.FILE_HEADER.Machine),
                                    'sections': [{'name': section.Name.rstrip(b'\x00').decode('ascii', 'replace'),
                                                  'raw_size': section.SizeOfRawData}
                                                 for section in pe.sections[:32]],
                                    'section_count': len(pe.sections)}
                finally:
                    pe.close()
            except ImportError:
                report['pe'] = {'status': 'python-pefile unavailable'}
            except Exception as exc:
                report['pe'] = {'status': 'invalid or unsupported PE', 'error': type(exc).__name__}
    return report

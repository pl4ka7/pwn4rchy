"""Verify a locally supplied archive and extract it into a private directory."""

from contextlib import contextmanager
import hashlib
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile

from common import PwnError

MAX_ARCHIVE = 512 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_FILE = 128 * 1024 * 1024
MAX_FILES = 10000


def copy_limited(source, target, limit):
    copied = 0
    digest = hashlib.sha256()
    with source.open('rb') as input_stream, target.open('xb') as output:
        while chunk := input_stream.read(1024 * 1024):
            copied += len(chunk)
            if copied > limit:
                raise PwnError('Archive or signature exceeds the size limit.')
            digest.update(chunk)
            output.write(chunk)
    return digest.hexdigest()


def extract_archive(archive_path, destination):
    seen = set()
    total = 0
    try:
        with tarfile.open(archive_path, 'r:gz') as archive:
            for member in archive:
                path = PurePosixPath(member.name)
                if (not member.name.startswith('pwn4rchy/') or '\\' in member.name
                        or any(part in ('', '.', '..') for part in member.name.split('/'))
                        or path.is_absolute() or member.name in seen):
                    raise PwnError('Archive contains an unsafe or duplicate path.')
                seen.add(member.name)
                if len(seen) > MAX_FILES or not (member.isfile() or member.isdir()):
                    raise PwnError('Archive contains too many entries or unsupported file types.')
                if member.size < 0 or member.size > MAX_FILE:
                    raise PwnError('Archive member exceeds the size limit.')
                total += member.size
                if total > MAX_TOTAL:
                    raise PwnError('Archive exceeds the extracted size limit.')
                target = destination.joinpath(*path.parts)
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True, mode=0o700)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                stream = archive.extractfile(member)
                if stream is None:
                    raise PwnError('Cannot read an archive member.')
                with stream, target.open('xb') as output:
                    shutil.copyfileobj(stream, output, length=1024 * 1024)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)
    except (OSError, tarfile.TarError, EOFError) as exc:
        raise PwnError(f'Cannot extract the verified archive: {exc}') from exc
    return destination / 'pwn4rchy'


@contextmanager
def verified_tree(archive_path, signature_path, keyring_path, fingerprint, information=None):
    fingerprint = fingerprint.replace(' ', '').upper()
    if not re.fullmatch(r'(?:[0-9A-F]{40}|[0-9A-F]{64})', fingerprint):
        raise PwnError('Provide the full trusted signing or primary key fingerprint.')
    archive_path, signature_path, keyring_path = (Path(p).expanduser().resolve(strict=True)
                                                  for p in (archive_path, signature_path, keyring_path))
    if not all(p.is_file() for p in (archive_path, signature_path, keyring_path)):
        raise PwnError('Archive, detached signature and trusted keyring must be regular files.')
    if archive_path.stat().st_size > MAX_ARCHIVE or signature_path.stat().st_size > 1024 * 1024:
        raise PwnError('Archive or signature exceeds the size limit.')
    with tempfile.TemporaryDirectory(prefix='pwn4rchy-verified-') as name:
        root = Path(name)
        snapshot, signature = root / 'archive.tar.gz', root / 'archive.sig'
        archive_sha256 = copy_limited(archive_path, snapshot, MAX_ARCHIVE)
        copy_limited(signature_path, signature, 1024 * 1024)
        try:
            result = subprocess.run(['gpgv', '--homedir', str(root), '--keyring', str(keyring_path),
                                     '--status-fd', '1', str(signature), str(snapshot)],
                                    capture_output=True, text=True, errors='replace', timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PwnError(f'Cannot verify the archive signature: {exc}') from exc
        valid = [line.split() for line in result.stdout.splitlines()
                 if line.startswith('[GNUPG:] VALIDSIG ')]
        invalid_statuses = {'REVKEYSIG', 'EXPKEYSIG', 'EXPSIG', 'KEYREVOKED', 'KEYEXPIRED', 'SIGEXPIRED'}
        invalid = any(len(fields) >= 2 and fields[0] == '[GNUPG:]' and fields[1] in invalid_statuses
                      for fields in (line.split() for line in result.stdout.splitlines()))
        if result.returncode or invalid or not any(fingerprint in {fields[2].upper(), fields[-1].upper()}
                                        for fields in valid if len(fields) >= 12):
            raise PwnError('Signature verification failed or signing fingerprint did not match; reject expired or revoked keys and signatures.')
        print(f'Verified signature for fingerprint: {fingerprint}', flush=True)
        print(f'Verified archive SHA-256: {archive_sha256}', flush=True)
        if information is not None:
            information['sha256'] = archive_sha256
        unpacked = root / 'unpacked'
        unpacked.mkdir(mode=0o700)
        yield extract_archive(snapshot, unpacked)

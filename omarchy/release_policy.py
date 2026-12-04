"""Local anti-rollback guard for explicitly verified release archives.

This records the highest signed release attempted, not necessarily installed.
It does not protect against local state deletion, older clients, or --source.
"""
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re

from common import PwnError, STATE, atomic_write, json_bytes

VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9.+_-]{0,63}\Z')
DIGEST = re.compile(r'[0-9a-f]{64}\Z')


def _read_json(path, *, optional):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise PwnError(f'Expected a regular release metadata file: {path}')
    if not path.exists():
        if optional:
            return None
        raise PwnError(f'Missing release metadata: {path}')
    if path.stat().st_size > 4096:
        raise PwnError(f'Release metadata exceeds 4 KiB: {path}')
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError, UnicodeError) as exc:
        raise PwnError(f'Cannot read release metadata: {exc}') from exc
    if value is None:
        raise PwnError(f'Invalid release metadata: {path}')
    return value


def _valid(value, state=False):
    fields = {'format', 'sequence', 'version'} | ({'sha256'} if state else set())
    return (isinstance(value, dict) and set(value) == fields and
            type(value['format']) is int and value['format'] == 1 and
            type(value['sequence']) is int and 1 <= value['sequence'] <= 2**53 - 1 and
            isinstance(value['version'], str) and VERSION.fullmatch(value['version']) is not None and
            (not state or isinstance(value['sha256'], str) and DIGEST.fullmatch(value['sha256']) is not None))


def manifest(source):
    path = Path(source) / 'RELEASE.json'
    value = _read_json(path, optional=True)
    if value is not None and not _valid(value):
        raise PwnError(f'Invalid signed release metadata: {path}')
    return value


def manifest_bytes(data):
    """Validate the actual bytes destined for an archive."""
    if len(data) > 4096:
        raise PwnError('Release metadata exceeds 4 KiB.')
    try:
        value = json.loads(data.decode('utf-8'))
    except (ValueError, UnicodeError) as exc:
        raise PwnError(f'Cannot read release metadata: {exc}') from exc
    if not _valid(value):
        raise PwnError('Invalid signed release metadata in archive.')
    return value


def current():
    path = STATE / 'signed-release-state.json'
    value = _read_json(path, optional=True)
    if value is not None and not _valid(value, state=True):
        raise PwnError(f'Invalid signed release state; preserved for review: {path}')
    return value


@contextmanager
def upgrade_lock():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(STATE / 'signed-upgrade.lock', os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as exc:
        raise PwnError(f'Cannot open signed update lock: {exc}') from exc
    with os.fdopen(fd, 'a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise PwnError('Another signed update is running.') from exc
        yield


def check(candidate, digest, *, allow_downgrade=False, reserve=False):
    """Check and optionally reserve a signed release before invoking its installer."""
    previous = current()
    if candidate is None:
        if previous is not None and not allow_downgrade:
            raise PwnError('Unversioned archive rejected after a versioned signed release; use --allow-downgrade explicitly to recover.')
        if previous is not None:
            print('Explicit recovery: unversioned archive; highest signed release record remains unchanged.', flush=True)
        return
    if not DIGEST.fullmatch(digest):
        raise PwnError('Invalid verified archive digest.')
    if previous is not None:
        older = candidate['sequence'] < previous['sequence']
        reused = candidate['sequence'] == previous['sequence'] and (digest != previous['sha256'] or candidate['version'] != previous['version'])
        if older or reused:
            if not allow_downgrade:
                raise PwnError('Signed release is older than or conflicts with the highest recorded release; use --allow-downgrade explicitly to recover.')
            print('Explicit recovery: highest signed release record remains unchanged.', flush=True)
            return
        if candidate['sequence'] == previous['sequence']:
            return
    if reserve:
        value = {**candidate, 'sha256': digest}
        atomic_write(STATE / 'signed-release-state.json', json_bytes(value), 0o600)
        print(f"Reserved signed release {candidate['version']} (sequence {candidate['sequence']}) before installation.", flush=True)
    else:
        print(f"Signed release {candidate['version']} (sequence {candidate['sequence']}) would be reserved on application.", flush=True)

"""Persist explicit tool and profile selections for later maintenance.

The cumulative selection approach is adapted from Oniomarchy's install.sh,
commit 2cb7d76e622de387cb622b6be9294caa940dd3ae (MIT; see licenses).
Callers must hold the Pwn4rchy operation lock for mutations.
"""
import json
from pathlib import Path
import re

from common import PwnError, STATE, atomic_write, json_bytes

FILE = STATE / 'selected-items.json'
IDENTIFIER = re.compile(r'[a-z0-9][a-z0-9-]{0,80}\Z')


def read_selection():
    if FILE.is_symlink() or (FILE.exists() and not FILE.is_file()):
        raise PwnError(f'Expected a regular selection record: {FILE}')
    if not FILE.exists():
        return None
    if FILE.stat().st_size > 65536:
        raise PwnError('Selection record exceeds 64 KiB.')
    try:
        value = json.loads(FILE.read_text())
    except (OSError, ValueError) as exc:
        raise PwnError(f'Cannot read selection record: {exc}') from exc
    if (not isinstance(value, dict) or set(value) != {'version', 'items'} or type(value['version']) is not int or value['version'] != 1
            or not isinstance(value['items'], list) or len(value['items']) > 1024
            or any(not isinstance(item, str) or not IDENTIFIER.fullmatch(item) for item in value['items'])
            or len(set(value['items'])) != len(value['items'])):
        raise PwnError(f'Invalid selection record; preserved for review: {FILE}')
    return value['items']


def planned_selection(items, previous):
    """Validate the cumulative record before performing installation work."""
    if any(not isinstance(item, str) or not IDENTIFIER.fullmatch(item) for item in items):
        raise PwnError('Invalid selection identifier; selection was not recorded.')
    combined = sorted(set(previous or []) | set(items))
    if len(combined) > 1024:
        raise PwnError('Too many recorded selections; selection was not changed.')
    data = json_bytes({'version': 1, 'items': combined})
    if len(data) > 65536:
        raise PwnError('Selection record would exceed 64 KiB.')
    return data


def record_selection(items):
    if not items:
        return
    previous = read_selection()
    data = planned_selection(items, previous)
    if previous is not None and set(items).issubset(previous):
        return  # Preserve an existing valid record byte-for-byte when unchanged.
    atomic_write(FILE, data, 0o600)

#!/usr/bin/env python3
"""Install or restore the optional Pwn4rchy SDDM theme without touching boot."""
import argparse
import configparser
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import uuid

SOURCE = Path(__file__).resolve().parent / 'pwn4rchy'
THEMES = Path('/usr/share/sddm/themes')
CONF_DIR = Path('/etc/sddm.conf.d')
VENDOR_DIR = Path('/usr/lib/sddm/sddm.conf.d')
MAIN_CONF = Path('/etc/sddm.conf')
STATE = Path('/var/lib/pwn4rchy-sddm')
NATIVE_MAIN = Path('/usr/share/omarchy/default/sddm/omarchy/Main.qml')
NATIVE_MAIN_SHA256 = 'aa578ec8a6269079e2141842073821fa24940fa4495a13815fa0754652e6027f'
DEST = THEMES / 'pwn4rchy'
OVERLAY = CONF_DIR / '99-pwn4rchy.conf'
OVERLAY_DATA = b'[Theme]\nCurrent=pwn4rchy\n'
OWNER_UID = 0
ASSETS = {
    'Main.qml': '74fc36f53714bd81d36041804617a8d8c86ca2d122133c48de23c494b14b616d',
    'bullet.png': '77a746a93a6f2499e8ee4baf00de1c724a9ff9b74532e699f02c1dd923a4028f',
    'entry-failed.png': 'e4ef1ae791ddc311dcd13f93843483fed85ab8b2b14e0bc7dc7674d37adb33ad',
    'entry.png': 'ea4a4990624ac9cf39ee5c6da275ef973c68938631c43bdc8aa419714377152d',
    'lock-failed.png': 'e73bef846d33e0aa6c3803c751bfe702aab0ed077834ee602c9769db9d291d18',
    'lock.png': '678b9b124c0d6b43a4145fe00e1d0c2099d2e6fdc179c719b2a8150381c75cf1',
    'logo.png': '20542018d578afc30a039d7721773e4899e4051b5df295699fcd501e35d22d6b',
    'metadata.desktop': '3a729136b42d14fc2279118c1931c0b2716b2b1160d5861e1f00c7b721f1d5c3',
    'theme.conf': 'a371ee2822ab833c1349cbe193bf4b9292d6ab6b49a22b525fc1dcd95aa933c1',
}


class LoginError(Exception):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def regular(path):
    if path.is_symlink() or not path.is_file():
        raise LoginError(f'Expected a regular file: {path}')
    data = path.read_bytes()
    if len(data) > 8 * 1024 * 1024:
        raise LoginError(f'File too large: {path}')
    return data


def trusted_directory(path):
    if path.is_symlink() or not path.is_dir():
        raise LoginError(f'Expected a non-symlink directory: {path}')
    info = path.stat()
    if info.st_uid != OWNER_UID or stat.S_IMODE(info.st_mode) & 0o022:
        raise LoginError(f'Directory must be owned by root and not group/world writable: {path}')


def source_assets():
    if SOURCE.is_symlink() or not SOURCE.is_dir() or {p.name for p in SOURCE.iterdir()} != set(ASSETS):
        raise LoginError('The SDDM asset set is missing or has unexpected files.')
    result = {name: regular(SOURCE / name) for name in ASSETS}
    if any(sha(result[name]) != ASSETS[name] for name in ASSETS):
        raise LoginError('SDDM assets differ from the pinned Pwn4rchy theme.')
    return result


def reference():
    if not shutil.which('sddm') or sha(regular(NATIVE_MAIN)) != NATIVE_MAIN_SHA256:
        raise LoginError('The verified Omarchy SDDM reference is unavailable or changed.')


def configuration():
    """Record other configs and refuse to override a personal SDDM theme."""
    paths = []
    for directory in (VENDOR_DIR, CONF_DIR):
        if directory.exists():
            trusted_directory(directory)
            paths.extend(sorted(directory.glob('*.conf')))
    if MAIN_CONF.exists() or MAIN_CONF.is_symlink():
        paths.append(MAIN_CONF)
    snapshot = {}
    for path in paths:
        if path == OVERLAY:
            continue
        data = regular(path)
        info = path.stat()
        if info.st_uid != OWNER_UID or stat.S_IMODE(info.st_mode) & 0o022:
            raise LoginError(f'Untrusted SDDM configuration permissions: {path}')
        snapshot[str(path)] = [sha(data), stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid]
        config = configparser.ConfigParser(interpolation=None, strict=True)
        try:
            config.read_string(data.decode('utf-8'))
        except (UnicodeError, configparser.Error) as exc:
            raise LoginError(f'Unable to inspect SDDM configuration {path}: {exc}') from exc
        for section in config.sections():
            if section.casefold() != 'theme':
                continue
            current = config.get(section, 'Current', fallback='').strip()
            theme_dir = config.get(section, 'ThemeDir', fallback='').strip()
            if current and current != 'omarchy':
                raise LoginError(f'Personal SDDM theme found in {path}; no changes made.')
            if theme_dir and theme_dir != str(THEMES):
                raise LoginError(f'Custom SDDM ThemeDir found in {path}; no changes made.')
            if (path == MAIN_CONF or (path.parent == CONF_DIR and path.name > OVERLAY.name)) and (current or theme_dir):
                raise LoginError(f'SDDM settings in {path} override the Pwn4rchy drop-in.')
    return snapshot


def atomic_json(path, value):
    fd, name = tempfile.mkstemp(prefix='.status-', dir=STATE)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, sort_keys=True)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, 0o600)
        os.replace(name, path)
        sync_directory(STATE)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def installed_assets(path, expected=None, partial=False):
    expected = ASSETS if expected is None else expected
    if path.is_symlink() or not path.is_dir():
        raise LoginError(f'Theme directory is missing or changed: {path}')
    info = path.stat()
    if info.st_uid != OWNER_UID or stat.S_IMODE(info.st_mode) & 0o022:
        raise LoginError(f'Theme directory permissions changed: {path}')
    names = {p.name for p in path.iterdir()}
    if not names.issubset(expected) or (not partial and names != set(expected)):
        raise LoginError(f'Theme assets changed: {path}')
    for name in names:
        asset = path / name
        data = regular(asset)
        info = asset.stat()
        if sha(data) != expected[name] or info.st_uid != OWNER_UID or stat.S_IMODE(info.st_mode) != 0o644:
            raise LoginError(f'Theme asset changed: {asset}')


def read_record():
    path = STATE / 'current.json'
    if path.is_symlink() or not path.is_file():
        raise LoginError('No Pwn4rchy SDDM transaction to restore.')
    try:
        record = json.loads(path.read_text())
    except (ValueError, OSError) as exc:
        raise LoginError('Invalid SDDM transaction metadata.') from exc
    if not isinstance(record, dict) or record.get('status') not in ('pending', 'applied') or \
       not isinstance(record.get('configuration'), dict):
        raise LoginError('Invalid or already restored SDDM transaction.')
    assets = record.get('assets')
    if not isinstance(assets, dict) or not 1 <= len(assets) <= 64 or any(
        not isinstance(name, str) or name in ('.', '..') or not re.fullmatch(r'[A-Za-z0-9._-]+', name)
        or not isinstance(value, str) or not re.fullmatch(r'[0-9a-f]{64}', value)
        for name, value in assets.items()
    ):
        raise LoginError('Invalid SDDM asset fingerprints in transaction.')
    stage = record.get('stage')
    if not isinstance(stage, str) or not re.fullmatch(r'\.pwn4rchy-[0-9a-f]{32}', stage):
        raise LoginError('Invalid SDDM staging path in transaction.')
    return record


def rollback():
    record = read_record()
    if configuration() != record['configuration']:
        raise LoginError('Other SDDM configuration changed; review before rollback.')
    if OVERLAY.exists() or OVERLAY.is_symlink():
        if regular(OVERLAY) != OVERLAY_DATA or OVERLAY.stat().st_uid != OWNER_UID or stat.S_IMODE(OVERLAY.stat().st_mode) != 0o644:
            raise LoginError('The Pwn4rchy SDDM drop-in changed; review before rollback.')
    if DEST.exists() or DEST.is_symlink():
        installed_assets(DEST, expected=record['assets'])
    stage = THEMES / record['stage']
    if stage.exists() or stage.is_symlink():
        installed_assets(stage, expected=record['assets'], partial=True)
    if OVERLAY.exists():
        OVERLAY.unlink()
        sync_directory(CONF_DIR)
    if DEST.exists():
        shutil.rmtree(DEST)
    if stage.exists():
        shutil.rmtree(stage)
    sync_directory(THEMES)
    record['status'] = 'restored'
    atomic_json(STATE / ('restored-' + record['stage'][1:] + '.json'), record)
    (STATE / 'current.json').unlink()
    sync_directory(STATE)
    print('Previous SDDM configuration restored; restart or log out only when appropriate.')


def apply():
    reference()
    assets = source_assets()
    trusted_directory(THEMES)
    trusted_directory(CONF_DIR)
    before = configuration()
    current = STATE / 'current.json'
    if current.exists() or current.is_symlink():
        record = read_record()
        if record['assets'] != ASSETS:
            raise LoginError('A previous Pwn4rchy SDDM version is installed; roll it back before applying this version.')
        if record['status'] == 'applied' and record['configuration'] == before and \
           regular(OVERLAY) == OVERLAY_DATA and OVERLAY.stat().st_uid == OWNER_UID and \
           stat.S_IMODE(OVERLAY.stat().st_mode) == 0o644:
            installed_assets(DEST)
            print('Pwn4rchy SDDM theme is already installed; no files were changed.')
            return
        raise LoginError('An SDDM transaction already exists; inspect or roll it back first.')
    if DEST.exists() or DEST.is_symlink() or OVERLAY.exists() or OVERLAY.is_symlink():
        raise LoginError('Pwn4rchy SDDM paths already exist; no files were changed.')
    stage = THEMES / ('.pwn4rchy-' + uuid.uuid4().hex)
    record = {'status': 'pending', 'configuration': before, 'stage': stage.name, 'assets': ASSETS.copy()}
    atomic_json(current, record)
    try:
        stage.mkdir(mode=0o755)
        stage.chmod(0o755)
        for name, data in assets.items():
            path = stage / name
            with path.open('xb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            path.chmod(0o644)
        installed_assets(stage)
        sync_directory(stage)
        if configuration() != before or DEST.exists() or DEST.is_symlink() or OVERLAY.exists() or OVERLAY.is_symlink():
            raise LoginError('SDDM configuration changed during preparation; no activation was made.')
        stage.rename(DEST)
        sync_directory(THEMES)
        fd, tmp = tempfile.mkstemp(prefix='.pwn4rchy-', dir=CONF_DIR)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(OVERLAY_DATA)
                stream.flush()
                os.fsync(stream.fileno())
            os.chmod(tmp, 0o644)
            os.link(tmp, OVERLAY, follow_symlinks=False)
            sync_directory(CONF_DIR)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
        record['status'] = 'applied'
        atomic_json(current, record)
    except BaseException:
        print(f'SDDM transaction is pending at {current}; use rollback after review.')
        raise
    print('Pwn4rchy SDDM theme installed; no service was restarted and boot was not changed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('check', 'apply', 'rollback'))
    args = parser.parse_args()
    try:
        if args.action == 'check':
            reference()
            source_assets()
            trusted_directory(THEMES)
            trusted_directory(CONF_DIR)
            configuration()
            print(f'Theme present: {DEST.exists()}; drop-in present: {OVERLAY.exists()}.')
            return 0
        if os.geteuid() != 0:
            raise LoginError('Apply and rollback require root through sudo.')
        STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
        trusted_directory(STATE)
        with (STATE / 'lock').open('a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            (apply if args.action == 'apply' else rollback)()
        return 0
    except (LoginError, OSError, ValueError) as exc:
        print(f'SDDM: {exc}', file=__import__('sys').stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

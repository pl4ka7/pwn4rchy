"""Optional BaaRai ARTEX installation, built only on explicit request."""
import argparse
import json
import os
import platform
from pathlib import Path, PurePosixPath
import secrets
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

import baarai
from common import DATA, PwnError, atomic_write, installed_packages, logged, probe, run

# The previous installation remains at ROOT/{source,artex.env,compose.yml};
# the BaaRai deployment lives separately and never migrates or deletes it.
ROOT = DATA / 'pwn4rchy/optional/artex'
BROOT = ROOT / 'baarai'
SOURCE = BROOT / 'source'
ENV = BROOT / 'artex.env'
COMPOSE = BROOT / 'compose.yml'
MARKER = BROOT / 'installed-revision'


def installed_revision():
    try:
        if (ROOT.is_symlink() or BROOT.is_symlink() or SOURCE.is_symlink() or
                MARKER.is_symlink() or ENV.is_symlink() or COMPOSE.is_symlink() or
                not SOURCE.is_dir() or not all(path.is_file() for path in (MARKER, ENV, COMPOSE))):
            return None
        revision = MARKER.read_text().strip()
        return revision if revision in baarai.KNOWN_REVISIONS else None
    except OSError:
        return None


def installed():
    return installed_revision() is not None


def install_summary():
    revision = installed_revision()
    if revision is None:
        return f'BaaRai {baarai.VERSION} pinned source build; no services started'
    if revision != baarai.REVISION:
        return (f'BaaRai revision {revision} remains installed; installer targets {baarai.REVISION}; '
                'no automatic migration is available')
    return f'BaaRai {baarai.VERSION} already installed; existing files and data preserved'


def docker_command():
    if not shutil.which('docker'):
        raise PwnError('Docker is not installed.')
    command = ['/usr/bin/docker', '--host', 'unix:///var/run/docker.sock']
    if probe(command + ['info', '--format', '{{.ServerVersion}}']).returncode == 0:
        return command
    if not sys.stdin.isatty():
        raise PwnError('Docker requires sudo or the daemon is unavailable; use an interactive terminal.')
    return ['/usr/bin/sudo', *command]


def compose(root, docker):
    # Ignore ambient ARTEX_* and DOCKER_* variables so they cannot silently
    # change sandbox, images, passwords, daemon, or published addresses.
    return ['/usr/bin/env', '-i', 'PATH=/usr/bin:/bin', f'HOME={Path.home()}', *docker,
            'compose', '-p', 'pwn4rchy-baarai', '--project-directory', str(root),
            '--env-file', str(root / 'artex.env'), '-f', str(root / 'compose.yml')]


def backup(destination):
    """Export a stopped deployment and its database without overwriting files."""
    target = Path(destination).expanduser().absolute()
    if not target.parent.is_dir() or target.parent.resolve().is_relative_to(ROOT.resolve()):
        raise PwnError('Choose an existing backup directory outside the ARTEX installation.')
    if os.path.lexists(target):
        raise PwnError(f'Backup destination already exists; preserved: {target}')
    revision = installed_revision()
    if revision is None:
        raise PwnError('ARTEX revision is not recognized; preserve the installation for review.')
    expected_compose = baarai.compose_from_upstream((SOURCE / 'docker-compose.yml').read_bytes(), revision=revision)
    if COMPOSE.read_text(encoding='utf-8') != expected_compose:
        raise PwnError('ARTEX Compose was modified; preserve it and review the database location before backup.')
    # Source is not inside the backup. Refuse to silently omit local edits or
    # record a revision that does not match the repository actually used.
    git_env = {'PATH': '/usr/bin:/bin', 'HOME': str(Path.home()), 'LC_ALL': 'C',
               'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_OPTIONAL_LOCKS': '0',
               'GIT_NO_LAZY_FETCH': '1', 'GIT_TERMINAL_PROMPT': '0'}
    git = ['/usr/bin/git', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null', '-C', str(SOURCE)]
    try:
        partial = subprocess.run(git + ['config', '--local', '--includes', '--get-regexp',
                                        r'^(remote\..*\.promisor|extensions\.partialclone)$'],
                                 env=git_env, capture_output=True, timeout=30, check=False)
        if partial.returncode == 0:
            raise PwnError('ARTEX source is a partial Git clone; preserve and inspect it before backup.')
        if partial.returncode != 1:
            raise PwnError('Cannot inspect ARTEX Git configuration; preserve and inspect it before backup.')
        head = subprocess.run(git + ['rev-parse', '--verify', 'HEAD'], env=git_env, capture_output=True,
                              text=True, timeout=30, check=False)
        changes = subprocess.run(git + ['status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignored=matching'],
                                 env=git_env, capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise PwnError('Cannot verify ARTEX source before backup; preserve and inspect it.') from exc
    if head.returncode or changes.returncode or head.stdout.strip() != revision or installed_revision() != revision or changes.stdout:
        raise PwnError('ARTEX source has local changes or an unexpected revision; preserve and review it before backup.')
    for name in ('data', 'keys', 'skills'):
        directory = BROOT / name
        if directory.is_symlink() or not directory.is_dir():
            raise PwnError(f'Expected a regular ARTEX directory: {directory}')
    docker = docker_command()
    command = compose(BROOT, docker)

    def checked(argv, **kwargs):
        try:
            result = subprocess.run(argv, check=False, **kwargs)
        except subprocess.TimeoutExpired as exc:
            raise PwnError('ARTEX backup command timed out; inspect the deployment before retrying.') from exc
        if result.returncode:
            raise PwnError(f'ARTEX backup command failed (exit {result.returncode}); no backup was published.')
        return result

    def running():
        result = checked(command + ['ps', '--services', '--filter', 'status=running'],
                         capture_output=True, text=True, timeout=30)
        return {line.strip() for line in result.stdout.splitlines() if line.strip()}

    def ensure_quiet():
        active = running() - {'postgres'}
        if active:
            raise PwnError('Stop ARTEX and its runner before backup: pwn artex stop. Active: ' + ', '.join(sorted(active)))
        result = checked(docker + ['ps', '-q', '--filter', 'label=artex.managed_by=artex-runner'],
                         capture_output=True, text=True, timeout=30)
        if result.stdout.strip():
            raise PwnError('An ARTEX task container is still running; stop tasks before backup.')

    # Container-owned data can be unreadable by the desktop user. The fixed
    # find/tar commands use sudo without a shell; outputs stay in a private
    # user-owned directory and linked/special files are refused.
    check_program = ['/usr/bin/sudo', '--', '/usr/bin/find', '-P']
    scan = checked(check_program + [str(BROOT / name) for name in ('data', 'keys', 'skills')] +
                   ['!', '(', '-type', 'f', '-o', '-type', 'd', ')', '-print', '-quit'],
                   capture_output=True, text=True, timeout=120)
    if scan.stdout.strip():
        raise PwnError('Backup requires regular files and directories; inspect linked or special files first.')
    # Do not let Compose create a fresh empty database and misrepresent it as
    # a backup of an existing deployment. This name follows the fixed project
    # and reviewed Compose configuration above.
    checked(docker + ['volume', 'inspect', 'pwn4rchy-baarai_pgdata'],
            capture_output=True, text=True, timeout=30)
    ensure_quiet()
    postgres_was_running = 'postgres' in running()
    started = False
    try:
        if not postgres_was_running:
            started = True
            checked(command + ['up', '-d', '--no-build', '--pull', 'never', 'postgres'], timeout=120)
        ready = False
        for _ in range(60):
            try:
                result = subprocess.run(command + ['exec', '-T', 'postgres', 'pg_isready'],
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
            except subprocess.TimeoutExpired as exc:
                raise PwnError('PostgreSQL readiness check timed out; inspect the deployment.') from exc
            if result.returncode == 0:
                ready = True
                break
            time.sleep(1)
        if not ready:
            raise PwnError('PostgreSQL did not become ready; no backup was published.')
        ensure_quiet()
        with tempfile.TemporaryDirectory(prefix='.pwn-artex-backup-', dir=target.parent) as name:
            stage = Path(name)
            dump = stage / 'database.dump'
            with dump.open('xb') as output:
                os.fchmod(output.fileno(), 0o600)
                checked(command + ['exec', '-T', 'postgres', 'sh', '-c',
                        'exec pg_dump -Fc --no-owner --no-acl -U "$POSTGRES_USER" "$POSTGRES_DB"'],
                        stdout=output, stderr=subprocess.PIPE, timeout=900)
                output.flush()
                os.fsync(output.fileno())
            with dump.open('rb') as input_stream:
                checked(command + ['exec', '-T', 'postgres', 'pg_restore', '--list'],
                        stdin=input_stream, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
            ensure_quiet()
            manifest = stage / 'manifest.json'
            if installed_revision() != revision:
                raise PwnError('ARTEX revision changed during backup; no backup was published.')
            manifest.write_text(json.dumps({'format': 1, 'revision': revision,
                                             'database': 'database.dump'}, indent=2) + '\n', encoding='utf-8')
            archive = stage / 'backup.tar.gz'
            with archive.open('xb') as output:
                os.fchmod(output.fileno(), 0o600)
                checked(['/usr/bin/sudo', '--', '/usr/bin/tar', '-czf', '-',
                         '-C', str(stage), 'database.dump', 'manifest.json',
                         '-C', str(BROOT), 'data', 'keys', 'skills', 'artex.env', 'compose.yml', 'installed-revision'],
                        stdout=output, stderr=subprocess.PIPE, timeout=900)
                output.flush()
                os.fsync(output.fileno())
            allowed = {'database.dump', 'manifest.json', 'data', 'keys', 'skills',
                       'artex.env', 'compose.yml', 'installed-revision'}
            directories = {'data', 'keys', 'skills'}
            seen = set()
            with tarfile.open(archive, 'r:gz') as tar:
                for member in tar:
                    path = PurePosixPath(member.name)
                    if (not path.parts or path.parts[0] not in allowed or path.is_absolute()
                            or any(part in ('', '.', '..') for part in member.name.split('/'))
                            or not (member.isfile() or member.isdir()) or member.name in seen
                            or (len(path.parts) == 1 and member.isdir() != (path.parts[0] in directories))
                            or (len(path.parts) > 1 and path.parts[0] not in directories)):
                        raise PwnError('Backup archive contains an unsafe, linked or duplicate entry; no backup was published.')
                    seen.add(member.name)
            if not allowed.issubset(seen):
                raise PwnError('Backup archive is incomplete; no backup was published.')
            ensure_quiet()
            try:
                os.link(archive, target)
            except FileExistsError as exc:
                raise PwnError(f'Backup destination appeared; preserved: {target}') from exc
    finally:
        if started:
            try:
                stopped = subprocess.run(command + ['stop', 'postgres'], check=False, timeout=120)
            except subprocess.TimeoutExpired as exc:
                raise PwnError('PostgreSQL stop timed out; inspect its state and the backup destination.') from exc
            if stopped.returncode:
                raise PwnError('Backup finished or failed, but the PostgreSQL service could not be stopped; inspect it.')
    print(f'ARTEX backup saved: {target} (contains private data and keys; protect it).')
    return 0


def preflight_install(*, interactive=False):
    """Reject predictable conflicts before any other selected tool is changed."""
    if ROOT.is_symlink() or BROOT.is_symlink():
        raise PwnError(f'Linked ARTEX destination requires review: {BROOT}')
    if installed():
        return
    if interactive and not sys.stdin.isatty():
        raise PwnError('ARTEX installation requires an interactive terminal.')
    if BROOT.exists():
        raise PwnError(f'Existing or incomplete BaaRai files at {BROOT}; inspect them before retrying.')
    if platform.machine() not in {'x86_64', 'aarch64'}:
        raise PwnError('This ARTEX build is supported only on x86_64 or aarch64.')
    disk_root = DATA if DATA.exists() else Path.home()
    # This is only an early floor, not a guarantee of build capacity: cached
    # images and the Docker data directory can be on a different filesystem.
    if shutil.disk_usage(disk_root).free < 8 * 1024 ** 3:
        raise PwnError('BaaRai ARTEX requires at least 8 GiB free in the data filesystem before starting the build.')
    absolute_root = BROOT.absolute()
    if any(c in str(absolute_root) for c in "'$\\\n\r:"):
        raise PwnError('ARTEX data path contains characters unsupported by the Compose environment file.')


def install():
    preflight_install(interactive=True)
    if installed():
        revision = installed_revision()
        if revision != baarai.REVISION:
            print(f'BaaRai ARTEX revision {revision} remains installed; no automatic migration was performed.')
        else:
            print('BaaRai ARTEX is already installed; existing files and data preserved.')
        return 0
    absolute_root = BROOT.absolute()
    present = installed_packages()
    missing = [f'extra/{name}' for name in ('git', 'docker', 'docker-compose', 'docker-buildx') if name not in present]
    if missing:
        if probe(['/usr/bin/pacman', '-Si', '--', *missing]).returncode:
            raise PwnError('ARTEX dependencies are unavailable in configured Arch repositories.')
        logged('artex-dependencies', ['/usr/bin/sudo', '/usr/bin/pacman', '-S', '--needed', '--', *missing])
    if not shutil.which('git') or not shutil.which('docker'):
        raise PwnError('Git or Docker is unavailable after dependency installation.')
    docker = docker_command()
    ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.TemporaryDirectory(prefix='.baarai-', dir=ROOT) as temp:
        stage = Path(temp) / 'deployment'
        stage.mkdir(mode=0o700)
        source = stage / 'source'
        logged('artex-clone', ['git', 'clone', '--no-checkout', baarai.REPOSITORY, str(source)])
        logged('artex-checkout', ['git', '-C', str(source), 'checkout', '--detach', baarai.REVISION])
        head = probe(['git', '-C', str(source), 'rev-parse', 'HEAD'])
        if head.returncode or head.stdout.strip() != baarai.REVISION:
            raise PwnError('BaaRai ARTEX checkout revision verification failed.')
        content = baarai.compose_from_upstream((source / 'docker-compose.yml').read_bytes())
        shutil.copytree(source / 'skills', stage / 'skills', symlinks=True)
        (stage / 'data').mkdir(mode=0o700)
        (stage / 'keys').mkdir(mode=0o700)
        env = (f'POSTGRES_PASSWORD={secrets.token_hex(24)}\n'
               f'ARTEX_RUNNER_TOKEN={secrets.token_hex(32)}\n'
               f'ARTEX_VERSION={baarai.VERSION}\nARTEX_REVISION={baarai.REVISION}\n'
               f"ARTEX_HOST_WORKSPACE_ROOT='{absolute_root}/data/tasks'\n"
               f"ARTEX_HOST_AUDIT_ROOT='{absolute_root}/data/egress-audit'\n")
        atomic_write(stage / 'artex.env', env.encode(), 0o600)
        atomic_write(stage / 'compose.yml', content.encode(), 0o600)
        command = compose(stage, docker)
        print('Building BaaRai ARTEX from pinned source; downloads may take substantial time and space. No service is started.')
        logged('artex-build', command + ['build', 'artex', 'artex-runner'])
        logged('artex-build-sandbox', command + ['--profile', 'build-only', 'build', 'artex-worker', 'artex-egress-proxy'])
        atomic_write(stage / 'installed-revision', (baarai.REVISION + '\n').encode(), 0o600)
        if BROOT.exists() or BROOT.is_symlink():
            raise PwnError(f'BaaRai destination appeared during installation: {BROOT}')
        stage.rename(BROOT)
    print('BaaRai ARTEX installed; start it explicitly with pwn artex start.')
    return 0


def manage(args):
    action = args.action
    destination = getattr(args, 'destination', None)
    if action != 'backup' and destination is not None:
        raise PwnError('A destination is accepted only for ARTEX backup.')
    if action == 'install':
        return install()
    if not installed():
        if action == 'status':
            if ROOT.is_symlink() or BROOT.is_symlink() or BROOT.exists():
                print(f'BaaRai ARTEX files exist at {BROOT}, but the installation is incomplete or unrecognized; inspect before retrying.')
                return 1
            print('BaaRai ARTEX: not installed. Use pwn install artex to install explicitly.')
            if (ROOT / 'installed-revision').is_file():
                print(f'Previous ARTEX files remain at {ROOT}; they have not been migrated or removed.')
            return 0
        raise PwnError('BaaRai ARTEX is not installed; run pwn install artex.')
    if action == 'backup':
        if not destination:
            raise PwnError('ARTEX backup requires a new output archive path.')
        return backup(destination)
    if action == 'open':
        return run(['omarchy', 'launch', 'browser', 'http://127.0.0.1:18788'])
    command = compose(BROOT, docker_command())
    if action == 'status':
        revision = installed_revision()
        if revision and revision != baarai.REVISION:
            print(f'Installed BaaRai revision: {revision}; the current installer targets {baarai.REVISION}. No automatic migration is available.')
        return run(command + ['ps', '-a'])
    if action == 'start':
        print('ARTEX runner has access to the Docker socket. Other ARTEX runners on this daemon may conflict.')
        return run(command + ['up', '-d', '--no-build'])
    if action == 'stop':
        return run(command + ['stop'])
    if action == 'logs':
        return run(command + ['logs', '--tail', '100', 'artex'])
    raise PwnError('Unknown ARTEX action.')

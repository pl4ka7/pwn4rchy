#!/usr/bin/env python3
"""Build a reproducible, explicitly pre-release source archive."""
import argparse
from io import BytesIO
import gzip
import hashlib
import os
from pathlib import Path
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'omarchy'))
from common import atomic_write
from release_policy import manifest, manifest_bytes
OUTPUT = ROOT / 'dist' / 'pwn4rchy-development.tar.gz'
# Release inputs are explicitly selected: workstation-specific notes, mockups,
# mobile experiments, caches and unrelated documentation are not shipped.
INCLUDE = ('docs/INSTALLER-README.md', 'LICENSE', 'RELEASE.json', 'install.sh', 'wordmark.svg', 'omarchy', 'desktop', 'boot',
           'completions', 'docs/ASSET-PROVENANCE.md', 'docs/BRAND-REVIEW.md', 'docs/RELEASE-SIGNING.md', 'docs/MCP.md', 'docs/HONEYPOT.md', 'docs/MALWARE-ANALYSIS.md',
           'docs/CATALOG-SNAPSHOT.md', 'docs/CATALOG-KALI-COMPARISON.md', 'docs/CATALOG-VALIDATION.md',
           'scripts/package.py', 'scripts/snapshot-catalog.py', 'scripts/build-wordmark.py', 'scripts/build-sddm-theme.py', 'assets/omarchy-font/specimen.svg', 'tests', '.agents/skills', 'licenses')



def files():
    # Validate optional signed-release metadata before writing any output.
    manifest(ROOT)
    for name in INCLUDE:
        path = ROOT / name
        if path.is_symlink():
            raise ValueError(f'Symlinks are not supported in release inputs: {path}')
        if not path.exists():
            if name == 'RELEASE.json':
                continue
            raise FileNotFoundError(f'Required release input is missing: {path}')
        for item in sorted(path.rglob('*')) if path.is_dir() else [path]:
            relative = item.relative_to(ROOT).as_posix()
            relative_parts = item.relative_to(ROOT).parts
            if any(part in ('.git', '.gradle', '.android-keystore', '.cxx', 'build', 'binaries', 'releases') for part in relative_parts):
                continue
            if item.is_symlink():
                raise ValueError(f'Symlinks are not supported in release inputs: {item}')
            if item.is_file() and '__pycache__' not in item.parts and item.suffix not in ('.pyc', '.jks', '.keystore') and item.name != 'local.properties':
                yield item


def write_new_file(path, data):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f'.{path.name}.', delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)
            os.fsync(stream.fileno())
        # Both paths share a filesystem; link fails rather than replacing an
        # existing file, including a symlink introduced concurrently.
        os.link(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main(*, require_release=False):
    metadata = manifest(ROOT)
    if require_release and metadata is None:
        raise ValueError('Release artifact requires a valid RELEASE.json; no version was assigned automatically.')
    inputs = list(files())
    if require_release and ROOT / 'RELEASE.json' not in inputs:
        raise ValueError('Release metadata must be included in the archive.')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    checksum = OUTPUT.with_suffix(OUTPUT.suffix + '.sha256')
    if require_release and (os.path.lexists(OUTPUT) or os.path.lexists(checksum)):
        raise FileExistsError('Release artifact or checksum already exists; choose a new output path.')
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=OUTPUT.parent, prefix=f'.{OUTPUT.name}.', delete=False) as destination:
            temporary = Path(destination.name)
            with gzip.GzipFile(filename='', mode='wb', fileobj=destination, mtime=0) as gz:
                with tarfile.open(fileobj=gz, mode='w', format=tarfile.PAX_FORMAT) as archive:
                    for path in inputs:
                        data = path.read_bytes()
                        relative = path.relative_to(ROOT).as_posix()
                        if relative == 'RELEASE.json' and manifest_bytes(data) != metadata:
                            raise ValueError('Release metadata changed during packaging; retry after reviewing inputs.')
                        # Give the standalone archive its own accurate entry document.
                        archive_name = 'README.md' if relative == 'docs/INSTALLER-README.md' else relative
                        info = tarfile.TarInfo('pwn4rchy/' + archive_name)
                        info.size = len(data)
                        info.mode = 0o755 if path.stat().st_mode & 0o111 else 0o644
                        info.mtime = 0
                        archive.addfile(info, BytesIO(data))
                        if relative == 'docs/INSTALLER-README.md':
                            original = tarfile.TarInfo('pwn4rchy/' + relative)
                            original.size = len(data)
                            original.mode = info.mode
                            original.mtime = 0
                            archive.addfile(original, BytesIO(data))
            destination.flush()
            os.fchmod(destination.fileno(), 0o644)
            os.fsync(destination.fileno())
        digest = hashlib.sha256(temporary.read_bytes()).hexdigest()
        if require_release:
            os.link(temporary, OUTPUT)
            write_new_file(checksum, f'{digest}  {OUTPUT.name}\n'.encode())
        else:
            temporary.replace(OUTPUT)
            atomic_write(checksum, f'{digest}  {OUTPUT.name}\n'.encode(), 0o644)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    label = 'Unsigned release candidate' if require_release else 'Development snapshot'
    print(f'{label}: {OUTPUT}\nSHA-256: {digest}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', action='store_true', help='require release metadata and refuse existing output files')
    parser.add_argument('--output', type=Path, help='output archive path')
    args = parser.parse_args()
    if args.release and args.output is None:
        parser.error('--release requires an explicit --output path')
    if args.output is not None:
        OUTPUT = args.output.expanduser()
    main(require_release=args.release)

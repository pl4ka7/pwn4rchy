#!/usr/bin/env python3
"""Build a Pwn4rchy SDDM theme from the observed native Omarchy theme."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path('/usr/share/omarchy/default/sddm/omarchy')
MAIN_SHA256 = 'aa578ec8a6269079e2141842073821fa24940fa4495a13815fa0754652e6027f'
COLORS = {'bullet.png': '#ff3b5c', 'entry.png': '#ff3b5c', 'lock.png': '#e8e3da',
          'entry-failed.png': '#ff7087', 'lock-failed.png': '#ff7087'}


def build(destination):
    main = (SOURCE / 'Main.qml').read_bytes()
    if hashlib.sha256(main).hexdigest() != MAIN_SHA256:
        raise ValueError('The Omarchy SDDM reference has changed; review it before generating a theme.')
    source = main.decode()
    if source.count('color: "#1a1b26"') != 1:
        raise ValueError('Expected native SDDM background not found exactly once.')
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(prefix='.pwn-sddm-', dir=destination.parent) as tmp:
        stage = Path(tmp) / 'pwn4rchy'
        stage.mkdir()
        (stage / 'Main.qml').write_text(source.replace('color: "#1a1b26"', 'color: "#101014"', 1))
        metadata = (SOURCE / 'metadata.desktop').read_text()
        if metadata.count('Name=Omarchy') != 1:
            raise ValueError('Expected native SDDM metadata not found.')
        (stage / 'metadata.desktop').write_text(metadata.replace('Name=Omarchy', 'Name=Pwn4rchy', 1))
        shutil.copyfile(SOURCE / 'theme.conf', stage / 'theme.conf')
        shutil.copyfile(ROOT / 'boot/pwn4rchy/logo.png', stage / 'logo.png')
        for name, color in COLORS.items():
            image_format = 'PNG64:' if name == 'entry.png' else 'PNG32:'
            subprocess.run(['magick', SOURCE / name, '-channel', 'RGB', '-fill', color,
                            '-colorize', '100', '+channel', image_format + str(stage / name)], check=True)
        stage.rename(destination)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='new output directory')
    args = parser.parse_args()
    build(args.destination.resolve())
    print(args.destination)

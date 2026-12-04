#!/usr/bin/env python3
"""Generate the Pwn4rchy wordmark from pinned Omarchy Font specimen paths."""
import argparse
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SPECIMEN = ROOT / 'assets/omarchy-font/specimen.svg'
SPECIMEN_SHA256 = '8b0d9a894f332af57605e7bc1db5fb1fefed399aefc2aaf133c6a0cac78cdf33'
# Indices refer to the alphabet and digits in the upstream specimen, and
# advances come from positions of the following glyphs in the same specimen.
GLYPHS = (('P', 22, 0), ('W', 29, 550), ('N', 20, 1150), ('4', 37, 1700),
          ('R', 24, 2300), ('C', 9, 2850), ('H', 14, 3400), ('Y', 31, 3950))


def build():
    data = SPECIMEN.read_bytes()
    if hashlib.sha256(data).hexdigest() != SPECIMEN_SHA256:
        raise ValueError('The pinned Omarchy Font specimen hash does not match.')
    paths = list(ET.fromstring(data).iter('{http://www.w3.org/2000/svg}path'))
    output = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="188" viewBox="-250 -900 5000 1175">',
              '<title>PWN4RCHY</title>',
              '<!-- Glyph outlines: Omarchy Font, Mark Cuda, MIT; see licenses/OMARCHY-FONT-MIT.txt -->']
    for char, index, position in GLYPHS:
        color = '#ff3b5c' if char == '4' else '#e8e3da'
        output.append(f'<path fill="{color}" transform="translate({position} 0) scale(1 -1)" d="{paths[index].attrib["d"]}"/>')
    return '\n'.join(output + ['</svg>', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path, help='SVG destination')
    args = parser.parse_args()
    args.output.write_text(build())


if __name__ == '__main__':
    main()

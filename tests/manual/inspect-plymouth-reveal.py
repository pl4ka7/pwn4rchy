#!/usr/bin/env python3
"""Compare sampled QEMU frames with this repository's Plymouth assets."""
import argparse
from pathlib import Path
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / 'boot/pwn4rchy'
BACKGROUND = (16, 16, 19, 255)  # 0.063, 0.063, 0.078 in the Plymouth script


def composite(path):
    image = Image.open(path).convert('RGBA')
    background = Image.new('RGBA', image.size, BACKGROUND)
    background.alpha_composite(image)
    return background.convert('RGB')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frame_directory', type=Path, help='directory containing 00.ppm through 39.ppm')
    args = parser.parse_args()
    logo = Image.open(ASSETS / 'logo.png')
    expected = [composite(ASSETS / f'reveal-{index}.png') for index in range(1, 20)]
    expected.append(composite(ASSETS / 'logo.png'))
    matched = set()
    sequence = []
    initial_blank = False
    for path in sorted(args.frame_directory.glob('*.ppm')):
        image = Image.open(path).convert('RGB')
        x = (image.width - logo.width) // 2
        y = (image.height - logo.height) // 2
        if x < 0 or y < 0:
            raise SystemExit('Screen too small for the uncropped logo comparison')
        crop = image.crop((x, y, x + logo.width, y + logo.height))
        if path.name == '01.ppm':
            initial_blank = not ImageChops.difference(crop, Image.new('RGB', logo.size, BACKGROUND[:3])).getbbox()
        hits = [index for index, target in enumerate(expected, 1)
                if max(channel[1] for channel in ImageChops.difference(crop, target).getextrema()) <= 1]
        matched.update(hits)
        if path.name > '01.ppm' and len(hits) == 1 and (not sequence or hits[0] != sequence[-1]):
            sequence.append(hits[0])
        print(f'{path.name}: {",".join(map(str, hits)) or "no asset match"}')
    missing = set(range(1, 21)) - matched
    print(f'initial blank: {initial_blank}; missing asset frames: {sorted(missing)}; sequence: {sequence}')
    if not initial_blank or missing or sequence != list(range(1, 21)):
        raise SystemExit('Sampled sequence does not establish a blank start and all asset frames in order')
    print('All 19 reveal assets and the final logo are present in the sampled images.')


if __name__ == '__main__':
    main()

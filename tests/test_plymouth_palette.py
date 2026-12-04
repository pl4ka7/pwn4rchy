"""Check the colors shipped for the native-shaped Plymouth controls."""
from pathlib import Path
import unittest

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipIf(Image is None, 'Pillow is required to inspect PNG pixels')
class PlymouthPaletteTests(unittest.TestCase):
    def test_visible_pixels_use_brand_colors(self):
        expected = {
            'bullet.png': (255, 59, 92), 'entry.png': (255, 59, 92),
            'lock.png': (232, 227, 218), 'progress_bar.png': (255, 59, 92),
            'progress_box.png': (58, 32, 40),
        }
        for name, color in expected.items():
            with self.subTest(asset=name), Image.open(ROOT / 'boot/pwn4rchy' / name) as asset:
                image = asset.convert('RGBA')
                visible = {rgba[:3] for _, rgba in image.getcolors(image.width * image.height) if rgba[3]}
                self.assertEqual(visible, {color})


if __name__ == '__main__':
    unittest.main()

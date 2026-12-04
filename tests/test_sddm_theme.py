"""Validate the Pwn4rchy variant against the observed native SDDM theme."""
import hashlib
from pathlib import Path
import unittest

try:
    from PIL import Image, ImageChops
except ImportError:
    Image = ImageChops = None

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / 'desktop/sddm/pwn4rchy'
REFERENCE = Path('/usr/share/omarchy/default/sddm/omarchy')
MAIN_HASH = 'aa578ec8a6269079e2141842073821fa24940fa4495a13815fa0754652e6027f'
COLORS = {'bullet.png': (255, 59, 92), 'entry.png': (255, 59, 92),
          'lock.png': (232, 227, 218), 'entry-failed.png': (255, 112, 135),
          'lock-failed.png': (255, 112, 135)}


class SddmThemeTests(unittest.TestCase):
    def test_logo_is_the_current_wordmark(self):
        self.assertEqual((THEME / 'logo.png').read_bytes(), (ROOT / 'boot/pwn4rchy/logo.png').read_bytes())

    @unittest.skipUnless((REFERENCE / 'Main.qml').is_file(), 'Omarchy SDDM reference is unavailable')
    def test_qml_preserves_native_layout(self):
        native = (REFERENCE / 'Main.qml').read_bytes()
        if hashlib.sha256(native).hexdigest() != MAIN_HASH:
            self.skipTest('installed Omarchy SDDM reference differs from 4.5.0-3')
        self.assertEqual((THEME / 'Main.qml').read_bytes(),
                         native.replace(b'color: "#1a1b26"', b'color: "#101014"', 1))

    @unittest.skipIf(Image is None, 'Pillow is required to inspect PNGs')
    def test_visible_controls_use_brand_colors_and_native_masks(self):
        for name, color in COLORS.items():
            with self.subTest(asset=name), Image.open(THEME / name) as asset:
                image = asset.convert('RGBA')
                visible = {rgba[:3] for _, rgba in image.getcolors(image.width * image.height) if rgba[3]}
                self.assertEqual(visible, {color})
                if (REFERENCE / name).is_file() and (REFERENCE / 'Main.qml').is_file() and \
                   hashlib.sha256((REFERENCE / 'Main.qml').read_bytes()).hexdigest() == MAIN_HASH:
                    native = Image.open(REFERENCE / name).convert('RGBA')
                    self.assertEqual(image.size, native.size)
                    self.assertIsNone(ImageChops.difference(image.getchannel('A'), native.getchannel('A')).getbbox())


if __name__ == '__main__':
    unittest.main()

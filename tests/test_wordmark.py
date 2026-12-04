import importlib.util
from pathlib import Path
import struct
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('build_wordmark', ROOT / 'scripts/build-wordmark.py')
build_wordmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_wordmark)


class WordmarkTests(unittest.TestCase):
    def test_vector_matches_pinned_source_and_uses_paths(self):
        svg = (ROOT / 'wordmark.svg').read_text()
        self.assertEqual(svg, build_wordmark.build())
        root = ET.fromstring(svg)
        paths = root.findall('{http://www.w3.org/2000/svg}path')
        self.assertEqual(len(paths), 8)
        self.assertEqual([path.attrib['fill'] for path in paths].count('#ff3b5c'), 1)
        self.assertFalse(root.findall('{http://www.w3.org/2000/svg}text'))

    def test_wallpaper_unlock_and_text_assets_exist_and_fit(self):
        for path, expected in ((ROOT / 'desktop/theme/unlock.png', (800, 188)),
                               (ROOT / 'desktop/theme/backgrounds/pwn4rchy.png', (2560, 1440))):
            header = path.read_bytes()[:24]
            self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack('>II', header[16:24]), expected)
        for name, limit in (('about.txt', 54), ('screensaver.txt', 54)):
            art = (ROOT / 'desktop/branding' / name).read_text()
            self.assertTrue(any(char in art for char in '█▀▄'))
            self.assertLessEqual(max(map(len, art.splitlines())), limit)


if __name__ == '__main__':
    unittest.main()

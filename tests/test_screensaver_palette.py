"""Check that the theme adapter only changes the native screensaver call."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ADAPTER = Path(__file__).resolve().parents[1] / 'desktop/screensaver/ttfx'


class ScreensaverPaletteTests(unittest.TestCase):
    def test_scoped_palette_and_passthrough(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            fake = home / 'bin/ttfx'
            fake.parent.mkdir()
            fake.write_text('#!/bin/bash\nprintf "<%s>" "$@"\n')
            fake.chmod(0o755)
            theme = home / '.local/state/omarchy/current/theme.name'
            theme.parent.mkdir(parents=True)
            theme.write_text('pwn4rchy\n')
            env = dict(os.environ, HOME=tmp, PATH=f'{ADAPTER.parent}:{fake.parent}:/usr/bin')
            logo = str(home / '.config/omarchy/branding/screensaver.txt')

            def invoke(*args):
                return subprocess.check_output(['/bin/bash', str(ADAPTER), *args], env=env)

            output = invoke('-i', logo, '--random-effect', '--no-eol')
            self.assertIn(b'\x1b]11;rgb:10/10/14\x07', output)
            self.assertIn(b'<--final-gradient-stops><FF3B5C><E8E3DA>', output)
            self.assertNotIn(b'<--random-effect>', output)
            self.assertEqual(invoke('--help'), b'<--help>')
            theme.write_text('tokyo-night\n')
            self.assertEqual(invoke('-i', logo, '--random-effect'),
                             f'<-i><{logo}><--random-effect>'.encode())


if __name__ == '__main__':
    unittest.main()

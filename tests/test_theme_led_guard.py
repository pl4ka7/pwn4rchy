"""Keep the Pwn4rchy theme's explicit no-keyboard-color marker intact."""
import argparse
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import pwn


class ThemeLedGuardTests(unittest.TestCase):
    def test_pwn_theme_requires_empty_regular_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory)
            theme = config / 'themes/pwn4rchy'
            theme.mkdir(parents=True)
            marker = theme / 'keyboard.rgb'
            args = argparse.Namespace(action='set', name='Pwn4rchy')
            with patch.object(pwn, 'OMARCHY_CONFIG', config), patch.object(pwn, 'run', return_value=0) as run:
                with self.assertRaises(common.PwnError):
                    pwn.theme(args)
                marker.write_text('#123456\n')
                with self.assertRaises(common.PwnError):
                    pwn.theme(args)
                self.assertEqual(marker.read_text(), '#123456\n')
                marker.unlink()
                other = config / 'other'
                other.write_text('\n')
                marker.symlink_to(other)
                with self.assertRaises(common.PwnError):
                    pwn.theme(args)
                marker.unlink()
                marker.write_text('\n')
                self.assertEqual(pwn.theme(args), 0)
                run.assert_called_once_with(['omarchy', 'theme', 'set', 'Pwn4rchy'])

    def test_other_native_theme_commands_remain_available(self):
        args = argparse.Namespace(action='set', name='Tokyo Night')
        with patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.theme(args), 0)
            run.assert_called_once_with(['omarchy', 'theme', 'set', 'Tokyo Night'])


if __name__ == '__main__':
    unittest.main()

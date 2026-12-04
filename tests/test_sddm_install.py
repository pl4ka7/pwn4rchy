"""Exercise SDDM transactions in a temporary filesystem, never the host."""
from contextlib import contextmanager
import importlib.util
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('sddm_install', ROOT / 'desktop/sddm/install-theme.py')
sddm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sddm)
sys.path.insert(0, str(ROOT / 'omarchy'))
import pwn


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        themes, conf, vendor, state = (root / name for name in ('themes', 'conf', 'vendor', 'state'))
        for path in (themes, conf, vendor, state):
            path.mkdir(mode=0o700 if path == state else 0o755)
        (vendor / 'defaults.conf').write_text('[Theme]\nCurrent=\n')
        (conf / '10-theme.conf').write_text('[Theme]\nCurrent=omarchy\n')
        (conf / 'autologin.conf').write_text('[Autologin]\nUser=example\n')
        native = root / 'native.qml'
        native.write_bytes(b'native reference')
        locations = {'THEMES': themes, 'CONF_DIR': conf, 'VENDOR_DIR': vendor,
                     'MAIN_CONF': root / 'sddm.conf', 'STATE': state,
                     'DEST': themes / 'pwn4rchy', 'OVERLAY': conf / '99-pwn4rchy.conf',
                     'OWNER_UID': os.getuid(), 'NATIVE_MAIN': native,
                     'NATIVE_MAIN_SHA256': sddm.sha(native.read_bytes())}
        with patch.multiple(sddm, **locations), patch.object(sddm.shutil, 'which', return_value='/usr/bin/sddm'):
            yield root, themes, conf, state


class SddmInstallTests(unittest.TestCase):
    def test_cli_check_is_read_only_and_changes_require_a_terminal(self):
        with patch.object(pwn, 'run', return_value=0) as run, \
             patch.object(pwn, 'logged') as logged, \
             patch.object(pwn.sys.stdin, 'isatty', return_value=False):
            self.assertEqual(pwn.login(SimpleNamespace(action='check')), 0)
            self.assertEqual(run.call_args.args[0][-2:], [str(pwn.HERE / 'sddm/install-theme.py'), 'check'])
            for action in ('apply', 'rollback'):
                with self.assertRaises(pwn.PwnError):
                    pwn.login(SimpleNamespace(action=action))
            logged.assert_not_called()

    def test_apply_repeat_and_rollback_preserve_other_configuration(self):
        with fixture() as (_, themes, conf, state):
            before = (conf / 'autologin.conf').read_bytes()
            sddm.apply()
            self.assertEqual((conf / '99-pwn4rchy.conf').read_bytes(), sddm.OVERLAY_DATA)
            self.assertEqual((conf / 'autologin.conf').read_bytes(), before)
            self.assertEqual(set(p.name for p in (themes / 'pwn4rchy').iterdir()), set(sddm.ASSETS))
            self.assertEqual((themes / 'pwn4rchy').stat().st_mode & 0o777, 0o755)
            sddm.apply()
            sddm.rollback()
            self.assertFalse((themes / 'pwn4rchy').exists())
            self.assertFalse((conf / '99-pwn4rchy.conf').exists())
            self.assertEqual((conf / 'autologin.conf').read_bytes(), before)
            self.assertEqual(len(list(state.glob('restored-*.json'))), 1)

    def test_personal_theme_or_later_override_is_not_replaced(self):
        for name, contents in (('50-personal.conf', '[Theme]\nCurrent=custom\n'),
                               ('zz-later.conf', '[Theme]\nCurrent=omarchy\n')):
            with self.subTest(name=name), fixture() as (_, themes, conf, state):
                path = conf / name
                path.write_text(contents)
                with self.assertRaises(sddm.LoginError):
                    sddm.apply()
                self.assertEqual(path.read_text(), contents)
                self.assertFalse((themes / 'pwn4rchy').exists())
                self.assertFalse((state / 'current.json').exists())

    def test_changed_native_reference_is_refused_before_any_changes(self):
        with fixture() as (_, themes, conf, state):
            sddm.NATIVE_MAIN.write_bytes(b'different native reference')
            with self.assertRaisesRegex(sddm.LoginError, 'reference'):
                sddm.apply()
            self.assertFalse((themes / 'pwn4rchy').exists())
            self.assertFalse((conf / '99-pwn4rchy.conf').exists())
            self.assertFalse((state / 'current.json').exists())

    def test_rollback_refuses_later_user_changes(self):
        for target in ('overlay', 'other', 'asset'):
            with self.subTest(target=target), fixture() as (_, themes, conf, _):
                sddm.apply()
                paths = {'overlay': conf / '99-pwn4rchy.conf', 'other': conf / 'autologin.conf',
                         'asset': themes / 'pwn4rchy/Main.qml'}
                paths[target].write_bytes(paths[target].read_bytes() + b'\n# personal change\n')
                with self.assertRaises(sddm.LoginError):
                    sddm.rollback()
                self.assertTrue((themes / 'pwn4rchy').exists())
                self.assertTrue((conf / '99-pwn4rchy.conf').exists())

    def test_interrupted_publication_can_be_rolled_back(self):
        with fixture() as (_, themes, conf, state):
            with patch.object(sddm.os, 'link', side_effect=OSError('simulated interruption')):
                with self.assertRaises(OSError):
                    sddm.apply()
            self.assertTrue((state / 'current.json').exists())
            self.assertTrue((themes / 'pwn4rchy').exists())
            self.assertFalse((conf / '99-pwn4rchy.conf').exists())
            sddm.rollback()
            self.assertFalse((themes / 'pwn4rchy').exists())
            self.assertFalse((state / 'current.json').exists())

    def test_rollback_uses_recorded_assets_after_a_package_update(self):
        with fixture() as (_, themes, conf, _):
            sddm.apply()
            replacement = dict(sddm.ASSETS)
            replacement['Main.qml'] = '0' * 64
            replacement['new-asset.png'] = '1' * 64
            with patch.object(sddm, 'ASSETS', replacement):
                sddm.rollback()
            self.assertFalse((themes / 'pwn4rchy').exists())
            self.assertFalse((conf / '99-pwn4rchy.conf').exists())


if __name__ == '__main__':
    unittest.main()

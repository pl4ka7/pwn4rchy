import argparse
from contextlib import redirect_stderr
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'omarchy'))
import install
import desktop
import common

spec = importlib.util.spec_from_file_location('pwn_package', ROOT / 'scripts/package.py')
package = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package)


class DistributionTests(unittest.TestCase):
    def test_release_builder_rejects_metadata_changed_after_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'candidate.tar.gz'
            release = root / 'RELEASE.json'
            release.write_text(json.dumps({'format': 1, 'sequence': 1, 'version': 'fixture'}))
            (root / 'payload').write_text('fixture')
            original_read = Path.read_bytes

            def changed_read(path):
                if path == release:
                    return b'{"format":true,"sequence":1,"version":"fixture"}'
                return original_read(path)

            with patch.object(package, 'ROOT', root), patch.object(package, 'OUTPUT', output), \
                 patch.object(package, 'INCLUDE', ('payload', 'RELEASE.json')), \
                 patch.object(Path, 'read_bytes', changed_read):
                with self.assertRaises(common.PwnError):
                    package.main(require_release=True)
                self.assertFalse(output.exists())
                self.assertFalse(output.with_suffix('.gz.sha256').exists())

    def test_release_builder_requires_metadata_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'candidate.tar.gz'
            checksum = root / 'candidate.tar.gz.sha256'
            (root / 'payload').write_text('fixture')
            with patch.object(package, 'ROOT', root), patch.object(package, 'OUTPUT', output), \
                 patch.object(package, 'INCLUDE', ('payload', 'RELEASE.json')):
                with self.assertRaisesRegex(ValueError, 'requires a valid RELEASE.json'):
                    package.main(require_release=True)
                self.assertFalse(output.exists())
                (root / 'RELEASE.json').write_text(json.dumps({'format': 1, 'sequence': 1, 'version': 'fixture'}))
                checksum.write_text('existing checksum')
                with self.assertRaises(FileExistsError):
                    package.main(require_release=True)
                self.assertFalse(output.exists())
                self.assertEqual(checksum.read_text(), 'existing checksum')
                checksum.unlink()
                with patch('sys.stdout', new=io.StringIO()):
                    package.main(require_release=True)
                original = output.read_bytes()
                original_checksum = checksum.read_text()
                with self.assertRaises(FileExistsError):
                    package.main(require_release=True)
                self.assertEqual(output.read_bytes(), original)
                self.assertEqual(checksum.read_text(), original_checksum)
                with tarfile.open(output, 'r:gz') as archive:
                    self.assertEqual(json.load(archive.extractfile('pwn4rchy/RELEASE.json'))['version'], 'fixture')

    def test_package_validates_release_and_preserves_previous_output_on_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / 'candidate.tar.gz'
            output.write_bytes(b'previous artifact')
            (root / 'payload').write_text('fixture')
            (root / 'RELEASE.json').write_text('{"format":1,"sequence":0,"version":"v1"}')
            with patch.object(package, 'ROOT', root), patch.object(package, 'OUTPUT', output), \
                 patch.object(package, 'INCLUDE', ('payload', 'RELEASE.json')):
                with self.assertRaises(common.PwnError):
                    package.main()
                self.assertEqual(output.read_bytes(), b'previous artifact')
                (root / 'RELEASE.json').write_text(json.dumps({'format': 1, 'sequence': 1, 'version': 'v1-fixture'}))
                with patch.object(package.tarfile, 'open', side_effect=OSError('fixture write failure')):
                    with self.assertRaisesRegex(OSError, 'fixture write failure'):
                        package.main()
                self.assertEqual(output.read_bytes(), b'previous artifact')
                self.assertEqual(list(root.glob('.candidate.tar.gz.*')), [])
                with redirect_stderr(io.StringIO()), patch('sys.stdout', new=io.StringIO()):
                    package.main()
            with tarfile.open(output, 'r:gz') as archive:
                self.assertEqual(json.load(archive.extractfile('pwn4rchy/RELEASE.json'))['sequence'], 1)
                self.assertEqual(archive.extractfile('pwn4rchy/payload').read(), b'fixture')

    def test_package_rejects_missing_required_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(package, 'ROOT', root), patch.object(package, 'INCLUDE', ('missing',)):
                with self.assertRaisesRegex(FileNotFoundError, 'Required release input is missing'):
                    list(package.files())

    def test_installer_dry_run_checks_cuda_before_desktop_planning(self):
        with patch.object(sys, 'argv', ['install.py', '--custom', 'ollama-cuda', '--dry-run']), \
             patch.object(install, 'reject_root'), patch.object(install, 'omarchy_check'), \
             patch.object(install, 'package_plan', return_value=['extra/ollama-cuda']), \
             patch.object(install, 'build_plan') as build_plan, \
             patch('common.nvidia', return_value=(None, 'no test GPU')), \
             redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(install.main(), 1)
            self.assertIn('CUDA driver capability could not be verified', errors.getvalue())
            build_plan.assert_not_called()

    def test_core_archive_excludes_device_specific_and_android_sources(self):
        paths = [p.relative_to(ROOT).as_posix() for p in package.files()]
        self.assertIn('install.sh', paths)
        self.assertIn('LICENSE', paths)
        self.assertIn('licenses/OMARCHY-MIT.txt', paths)
        self.assertIn('licenses/ONIOMARCHY-MIT.txt', paths)
        self.assertIn('licenses/AGPL-3.0.txt', paths)
        self.assertIn('omarchy/selection.py', paths)
        self.assertIn('omarchy/signed_archive.py', paths)
        self.assertIn('omarchy/release_policy.py', paths)
        self.assertIn('omarchy/file-server.sh', paths)
        self.assertIn('omarchy/listener.sh', paths)
        self.assertIn('omarchy/tool-help.sh', paths)
        self.assertIn('licenses/OMARCHY-FONT-MIT.txt', paths)
        self.assertIn('assets/omarchy-font/specimen.svg', paths)
        self.assertIn('scripts/build-wordmark.py', paths)
        self.assertIn('scripts/build-sddm-theme.py', paths)
        self.assertIn('desktop/sddm/pwn4rchy/Main.qml', paths)
        self.assertIn('docs/INSTALLER-README.md', paths)
        self.assertIn('docs/MCP.md', paths)
        self.assertIn('docs/ASSET-PROVENANCE.md', paths)
        self.assertIn('docs/BRAND-REVIEW.md', paths)
        self.assertIn('docs/CATALOG-SNAPSHOT.md', paths)
        self.assertIn('docs/CATALOG-KALI-COMPARISON.md', paths)
        self.assertIn('docs/CATALOG-VALIDATION.md', paths)
        self.assertIn('scripts/snapshot-catalog.py', paths)
        self.assertIn('licenses/THIRD-PARTY.md', paths)
        self.assertIn('licenses/CC-BY-SA-4.0.txt', paths)
        self.assertIn('.agents/skills/supply-chain-risk-auditor/scripts/collect.py', paths)
        self.assertFalse(any(p.startswith(('android/', 'android-next/', 'docs/mockups/')) for p in paths))
        self.assertNotIn('docs/ANDROID-REMOTE.md', paths)
        self.assertNotIn('docs/security/artex-go-supply-chain-2026-11-30.md', paths)
        self.assertNotIn('docs/security/artex-web-supply-chain-2026-11-30.md', paths)

    def test_installer_includes_skill_resources_without_touching_real_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.object(install, 'HOME', root), patch.object(install, 'RUNTIME', root / 'runtime'), \
                 patch.object(install, 'BIN', root / 'bin/pwn'), patch.object(install, 'CONFIG', root / 'config'), \
                 patch.object(install, 'DATA', root / 'data'), patch.object(install, 'HONEYPOT_CONFIG', root / 'honeypot.json'), \
                 patch.object(install, 'desktop_plan'):
                plan = install.build_plan(argparse.Namespace(no_keybinding=True, no_bar=True))
            paths = set(plan.changes)
            self.assertIn(root / 'runtime/LICENSE', paths)
            self.assertIn(root / 'runtime/selection.py', paths)
            self.assertIn(root / 'runtime/release_policy.py', paths)
            self.assertIn(root / 'runtime/baarai.py', paths)
            self.assertIn(root / 'runtime/boot/legacy-pwn4rchy-v1.json', paths)
            self.assertIn(root / 'runtime/boot/legacy-pwn4rchy-v2.json', paths)
            self.assertIn(root / 'runtime/boot/legacy-pwn4rchy-v3.json', paths)
            self.assertIn(root / 'runtime/sddm/install-theme.py', paths)
            self.assertIn(root / 'runtime/sddm/pwn4rchy/Main.qml', paths)
            self.assertIn(root / 'runtime/docs/ASSET-PROVENANCE.md', paths)
            self.assertIn(root / 'runtime/licenses/THIRD-PARTY.md', paths)
            self.assertIn(root / 'runtime/licenses/CC-BY-SA-4.0.txt', paths)
            self.assertIn(root / 'runtime/skills/supply-chain-risk-auditor/SKILL.md', paths)
            self.assertIn(root / 'runtime/skills/supply-chain-risk-auditor/scripts/collect.py', paths)
            self.assertIn(root / 'runtime/skills/sarif-parsing/resources/sarif_helpers.py', paths)
            for name in ('sarif-parsing', 'supply-chain-risk-auditor'):
                for filename in ('ATTRIBUTION.md', 'LICENSE-CC-BY-SA-4.0.txt'):
                    self.assertIn(root / 'runtime/skills' / name / filename, paths)
                    self.assertIn(root / '.agents/skills' / name / filename, paths)
            for name in ('code-security-review', 'evidence-triage', 'ai-defense-evaluation',
                         'sarif-parsing', 'supply-chain-risk-auditor'):
                self.assertIn(root / '.agents/skills' / name / 'SKILL.md', paths)
            self.assertIn(root / '.agents/skills/sarif-parsing/resources/sarif_helpers.py', paths)
            self.assertIn(root / '.agents/skills/supply-chain-risk-auditor/scripts/collect.py', paths)
            self.assertIn(root / '.agents/skills/privacy-stealth/SKILL.md', paths)
            self.assertFalse((root / 'runtime').exists(), 'planning must not write files')

    def test_existing_skill_directories_and_symlinks_are_not_merged(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            custom = root / '.agents/skills/sarif-parsing'
            custom.mkdir(parents=True)
            (custom / 'SKILL.md').write_text('user skill')
            target = root / 'linked-skill'
            target.mkdir()
            (target / 'SKILL.md').write_text('linked user skill')
            link = root / '.agents/skills/supply-chain-risk-auditor'
            link.symlink_to(target, target_is_directory=True)
            with patch.object(install, 'HOME', root), patch.object(install, 'RUNTIME', root / 'runtime'), \
                 patch.object(install, 'BIN', root / 'bin/pwn'), patch.object(install, 'CONFIG', root / 'config'), \
                 patch.object(install, 'DATA', root / 'data'), patch.object(install, 'HONEYPOT_CONFIG', root / 'honeypot.json'), \
                 patch.object(install, 'desktop_plan'):
                plan = install.build_plan(argparse.Namespace(no_keybinding=True, no_bar=True))
            self.assertFalse(any(path.is_relative_to(custom) or path.is_relative_to(link) for path in plan.changes))
            self.assertEqual((custom / 'SKILL.md').read_text(), 'user skill')
            self.assertEqual((target / 'SKILL.md').read_text(), 'linked user skill')
            self.assertTrue(link.is_symlink())

    def test_empty_skill_tree_is_reusable_but_nested_links_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / 'skill'
            (target / 'resources/fixtures').mkdir(parents=True)
            self.assertTrue(install.empty_skill_destination(target))
            (target / 'resources/fixtures/user-link').symlink_to(root / 'missing')
            self.assertFalse(install.empty_skill_destination(target))

    def test_menu_targets_complete_skill_directory(self):
        rows = desktop.menu_rows({})
        action = rows['pwn4rchy.skills.supply-chain-risk-auditor']['action']
        self.assertIn('/skills/supply-chain-risk-auditor/SKILL.md', action)

class EndToEndDesktopTransactionTests(unittest.TestCase):
    def test_personalized_desktop_apply_rerun_and_rollback(self):
        import json
        import transaction

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config = root / '.config'
            data = root / '.local/share'
            runtime = data / 'pwn4rchy'
            omarchy_config = config / 'omarchy'
            menu = omarchy_config / 'extensions/omarchy-menu.jsonc'
            shell = omarchy_config / 'shell.json'
            custom_theme = omarchy_config / 'themes/pwn4rchy/colors.toml'
            for path in (menu, shell, custom_theme):
                path.parent.mkdir(parents=True, exist_ok=True)
            original_menu = b'{"personal": {"label": "Personal"}}\n'
            original_shell = b'{"bar": {"layout": {"left": ["omarchy.menu"], "right": []}}}\n'
            original_theme = b'# Personal custom theme\n'
            original_bash = b'# User configuration\nalias hi=hello\n'
            menu.write_bytes(original_menu)
            shell.write_bytes(original_shell)
            custom_theme.write_bytes(original_theme)
            (root / '.bashrc').write_bytes(original_bash)
            install_locations = {
                'HOME': root, 'BIN': root / '.local/bin/pwn', 'RUNTIME': runtime,
                'DATA': data, 'CONFIG': config, 'HONEYPOT_CONFIG': config / 'pwn4rchy/honeypot.json',
            }
            desktop_locations = {
                'HOME': root, 'BIN': root / '.local/bin/pwn', 'RUNTIME': runtime,
                'OMARCHY_CONFIG': omarchy_config, 'MENU': menu, 'SHELL': shell,
                'BINDINGS': config / 'hypr/bindings.lua',
            }
            options = argparse.Namespace(no_keybinding=True, no_bar=False)
            with patch.multiple(install, **install_locations), patch.multiple(desktop, **desktop_locations), \
                 patch.object(transaction, 'STATE', root / 'state'):
                plan = install.build_plan(options)
                plan.apply()
                self.assertEqual(custom_theme.read_bytes(), original_theme)
                self.assertEqual(desktop.parse_menu(menu.read_text())['personal']['label'], 'Personal')
                self.assertTrue((runtime / 'skills/sarif-parsing/resources/sarif_helpers.py').is_file())
                self.assertIn('pwn4rchy.menu', json.dumps(json.loads(shell.read_text())))
                self.assertEqual(len(install.build_plan(options).changes), 0, 'rerun must be idempotent')
                transaction.rollback()
                self.assertEqual(menu.read_bytes(), original_menu)
                self.assertEqual(shell.read_bytes(), original_shell)
                self.assertEqual(custom_theme.read_bytes(), original_theme)
                self.assertEqual((root / '.bashrc').read_bytes(), original_bash)
                self.assertFalse((root / '.local/bin/pwn').exists())


if __name__ == '__main__':
    unittest.main()

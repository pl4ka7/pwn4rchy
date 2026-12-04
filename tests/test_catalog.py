import argparse
from contextlib import nullcontext, redirect_stdout
import io
import hashlib
import json
import signal
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import common
import desktop
import pwn


class CatalogTests(unittest.TestCase):
    def test_web_resource_menu_uses_native_browser_and_no_automatic_network(self):
        with patch.object(desktop, 'probe') as probe:
            rows = desktop.menu_rows({})
        probe.assert_not_called()
        self.assertIn('pwn4rchy.web-resources', rows)
        self.assertEqual(len(desktop.WEB_RESOURCES), 18)
        for key, (label, url) in desktop.WEB_RESOURCES.items():
            item = rows['pwn4rchy.web-resources.' + key]
            self.assertEqual(item['label'], label)
            self.assertEqual(item['action'], 'omarchy-launch-browser ' + url)
            self.assertTrue(url.startswith(('https://', 'http://')))
        self.assertIn('HTTP', rows['pwn4rchy.web-resources.kiwisdr']['label'])

    def test_graphical_desktop_classification_uses_main_entry_and_safe_command(self):
        content = '[Desktop Entry]\nType=Application\nTerminal=false\nExec=env VAR=value /usr/bin/fixture %F\n'
        with patch.object(desktop.Path, 'is_file', return_value=True), \
             patch.object(desktop.Path, 'stat', return_value=SimpleNamespace(st_size=len(content))), \
             patch.object(desktop.Path, 'read_text', return_value=content):
            self.assertEqual(desktop.graphical_desktop_entry('/usr/share/applications/fixture.desktop'),
                             ('fixture', 'fixture'))
            self.assertIsNone(desktop.graphical_desktop_entry('/tmp/fixture.desktop'))
        for extra in ('Terminal=true', 'NoDisplay=true', 'Hidden=true'):
            body = '[Desktop Entry]\nType=Application\nExec=fixture\n' + extra + '\n'
            with self.subTest(extra=extra), patch.object(desktop.Path, 'is_file', return_value=True), \
                 patch.object(desktop.Path, 'stat', return_value=SimpleNamespace(st_size=len(body))), \
                 patch.object(desktop.Path, 'read_text', return_value=body):
                self.assertIsNone(desktop.graphical_desktop_entry('/usr/share/applications/fixture.desktop'))

    def test_discovered_gui_menu_uses_desktop_id_and_rechecks_at_launch(self):
        rows = desktop.menu_rows({}, [('ghidra', 'other-gui', 'org.example.Gui')])
        key = 'pwn4rchy.reverse.extra-ghidra.b' + 'other-gui'.encode().hex()
        self.assertIn('launch-extra-gui ghidra other-gui org.example.Gui', rows[key]['action'])
        self.assertNotIn('omarchy-launch-tui', rows[key]['action'])
        with self.assertRaisesRegex(common.PwnError, 'Invalid discovered desktop ID'):
            desktop.menu_rows({}, [('ghidra', 'other-gui', '-invalid')])
        args = argparse.Namespace(tool='ghidra', binary='other-gui', desktop_id='org.example.Gui')
        with patch.object(pwn, 'discovered_binaries', return_value=[]), \
             self.assertRaisesRegex(common.PwnError, 'no longer available'):
            pwn.launch_extra_gui(args)
        with patch.object(pwn, 'discovered_binaries', return_value=[('ghidra', 'other-gui', 'org.example.Gui')]), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch_extra_gui(args), 0)
            run.assert_called_once_with(['gtk-launch', 'org.example.Gui'])

    def test_gui_only_package_fallback_and_revalidation(self):
        from subprocess import CompletedProcess
        responses = [CompletedProcess([], 0, stdout='ghidra\n'),
                     CompletedProcess([], 0, stdout='/usr/share/applications/example.desktop\n')]
        with patch.object(desktop, 'probe', side_effect=responses), \
             patch.object(desktop, 'graphical_desktop_entry', return_value=('example', 'example')):
            entries = desktop.discovered_binaries(('ghidra',))
        self.assertEqual(entries, [('ghidra', 'example', 'example', 'desktop-only')])
        rows = desktop.menu_rows({}, entries)
        ident = 'pwn4rchy.reverse.extra-ghidra.b' + 'example'.encode().hex()
        self.assertIn('launch-extra-gui ghidra example example', rows[ident]['action'])
        self.assertIn('/usr/share/applications/example.desktop', rows[ident]['when'])
        args = argparse.Namespace(tool='ghidra', binary='example', desktop_id='example')
        with patch.object(pwn, 'discovered_binaries', return_value=entries), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch_extra_gui(args), 0)
            run.assert_called_once_with(['gtk-launch', 'example'])

    def test_gui_only_fallback_keeps_matching_curated_entry_when_command_absent(self):
        rows = desktop.menu_rows({}, [('ghidra', 'ghidra', 'example', 'desktop-only')])
        key = 'pwn4rchy.reverse.extra-ghidra.b' + 'ghidra'.encode().hex()
        self.assertIn('launch-extra-gui ghidra ghidra example', rows[key]['action'])
        self.assertIn('! command -v ghidra', rows[key]['when'])

    def test_opt_graphical_entry_accepts_package_desktop_without_running_it(self):
        content = '[Desktop Entry]\nType=Application\nExec=/opt/example/example --open %U\n'
        with patch.object(desktop.Path, 'is_file', return_value=True), \
             patch.object(desktop.Path, 'stat', return_value=SimpleNamespace(st_size=len(content))), \
             patch.object(desktop.Path, 'read_text', return_value=content):
            self.assertEqual(desktop.graphical_desktop_entry('/usr/share/applications/example.desktop', allow_opt=True),
                             ('example', 'example'))
            self.assertIsNone(desktop.graphical_desktop_entry('/usr/share/applications/example.desktop'))

    def test_upstream_auto_terminal_packages_include_metasploit_impacket_and_volatility(self):
        rows = desktop.menu_rows({}, [('impacket', 'secretsdump.py'), ('metasploit', 'msfvenom'),
                                      ('volatility', 'volshell')])
        for key, name in [('impacket', 'secretsdump.py'), ('metasploit', 'msfvenom'),
                          ('volatility', 'volshell')]:
            category = common.TOOLS[key]['category']
            ident = f'pwn4rchy.{category}.extra-{key}.b' + name.encode().hex()
            self.assertIn(f'launch-extra {key} {name}', rows[ident]['action'])
        for key in ('john', 'hashcat', 'artex'):
            self.assertNotIn(key, desktop.DISCOVERY_TOOLS)

    def test_graphical_catalog_actions_remain_when_companion_binaries_are_discovered(self):
        rows = desktop.menu_rows({}, [('ghidra', 'ghidra'), ('ghidra', 'ghidra-analyzeHeadless'),
                                      ('ghidra', 'pyghidra'), ('wireshark', 'wireshark')])
        self.assertIn('uwsm-app -- ghidra', rows['pwn4rchy.reverse.ghidra']['action'])
        self.assertIn('uwsm-app -- wireshark', rows['pwn4rchy.network.wireshark']['action'])
        key = 'pwn4rchy.reverse.extra-ghidra.b' + 'ghidra-analyzeHeadless'.encode().hex()
        self.assertIn('launch-extra ghidra ghidra-analyzeHeadless', rows[key]['action'])
        self.assertNotIn('pwn4rchy.network.extra-wireshark', rows)

    def test_install_syncs_menu_after_successful_package_selection(self):
        args = argparse.Namespace(items=['nmap'], dry_run=False)
        with patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'read_selection'), \
             patch.object(pwn, 'locked', return_value=nullcontext()), \
             patch.object(pwn, 'package_plan', return_value=[]), \
             patch.object(pwn, 'install_packages') as install, \
             patch.object(pwn, 'record_selection') as record, \
             patch.object(pwn, 'sync_menu', return_value=0) as sync:
            self.assertEqual(pwn.install(args), 0)
            install.assert_called_once()
            record.assert_called_once_with(['nmap'])
            sync.assert_called_once()
            self.assertFalse(sync.call_args.args[0].dry_run)

    def test_discovered_menu_deduplicates_curated_and_keeps_stable_ids(self):
        rows = desktop.menu_rows({}, [('nmap', 'nmap'), ('nmap', 'ncat'), ('nmap', 'nping'),
                                      ('aircrack', 'airdecap-ng'), ('aircrack', 'airdecap-ng')])
        parent = 'pwn4rchy.wireless.extra-aircrack'
        ident = parent + '.b' + 'airdecap-ng'.encode().hex()
        self.assertIn(ident, rows)
        self.assertIn('launch-extra aircrack airdecap-ng', rows[ident]['action'])
        self.assertIn('omarchy-pkg-present aircrack-ng', rows[ident]['when'])
        self.assertNotIn('pwn4rchy.network.extra-nmap', rows)
        with self.assertRaises(common.PwnError):
            desktop.menu_rows({}, [('artex', 'docker')])
        with self.assertRaises(common.PwnError):
            desktop.menu_rows({}, [('nmap', '../nmap')])

    def test_discovered_executable_must_still_belong_to_allowed_package(self):
        args = argparse.Namespace(tool='aircrack', binary='airdecap-ng', input=['--version'])
        with patch.object(pwn, 'discovered_binaries', return_value=[]), \
             self.assertRaisesRegex(common.PwnError, 'no longer available'):
            pwn.launch_extra(args)
        with patch.object(pwn, 'discovered_binaries', return_value=[('aircrack', 'airdecap-ng')]), \
             patch.object(pwn, 'installed_packages', return_value={'aircrack-ng'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch_extra(args), 0)
            run.assert_called_once_with(['/usr/bin/airdecap-ng', '--version'])

    def test_discovery_uses_package_inventory_and_ignores_invalid_paths(self):
        from subprocess import CompletedProcess
        results = [CompletedProcess([], 0, 'aircrack-ng\n', ''),
                   CompletedProcess([], 0, '/usr/bin/airdecap-ng\n/usr/bin/\n/tmp/evil\n/usr/bin/bad name\n', '')]
        with patch.object(desktop, 'probe', side_effect=results) as query, \
             patch.object(desktop.os.path, 'isfile', return_value=True), \
             patch.object(desktop.os, 'access', return_value=True):
            self.assertEqual(desktop.discovered_binaries(), [('aircrack', 'airdecap-ng')])
            self.assertEqual(query.call_args_list[1].args[0], ['pacman', '-Qlq', '--', 'aircrack-ng'])

    def test_menu_sync_preserves_personal_rows_and_is_idempotent(self):
        from subprocess import CompletedProcess
        import transaction
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'menu.jsonc'
            path.write_text('{\n  "personal": {"label": "Mine"}\n}\n')
            with patch.object(pwn, 'MENU', path), patch.object(transaction, 'STATE', Path(temp) / 'state'), \
                 patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'locked', return_value=nullcontext()), \
                 patch.object(pwn, 'probe', return_value=CompletedProcess([], 1)), \
                 redirect_stdout(io.StringIO()):
                before = path.read_bytes()
                self.assertEqual(pwn.sync_menu(argparse.Namespace(dry_run=True)), 0)
                self.assertEqual(path.read_bytes(), before)
                self.assertEqual(pwn.sync_menu(argparse.Namespace(dry_run=False)), 0)
                after = path.read_bytes()
                self.assertEqual(desktop.parse_menu(after.decode())['personal']['label'], 'Mine')
                self.assertEqual(pwn.sync_menu(argparse.Namespace(dry_run=False)), 0)
                self.assertEqual(path.read_bytes(), after)
                journals = list((Path(temp) / 'state/transactions').glob('desktop-*'))
                self.assertEqual(len(journals), 1)

    def test_menu_sync_refuses_conflicting_personal_id(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'menu.jsonc'
            original = b'{"pwn4rchy.network.ncat":{"label":"Personal"}}'
            path.write_bytes(original)
            with patch.object(pwn, 'MENU', path), patch.object(pwn, 'omarchy_check'), \
                 patch.object(pwn, 'locked', return_value=nullcontext()):
                with self.assertRaisesRegex(common.PwnError, 'already use'):
                    pwn.sync_menu(argparse.Namespace(dry_run=False))
            self.assertEqual(path.read_bytes(), original)

    def test_nmap_package_companion_binaries_have_independent_guarded_launchers(self):
        rows = desktop.menu_rows({})
        for name in ('ncat', 'nping'):
            with self.subTest(name=name):
                tool = common.TOOLS[name]
                self.assertEqual(tool['package'], 'extra/nmap')
                self.assertEqual(tool['command'], name)
                self.assertTrue(tool['interactive_args'])
                row = rows['pwn4rchy.network.' + name]
                self.assertIn('launch ' + name, row['action'])
                self.assertIn('omarchy-pkg-present nmap', row['when'])
                self.assertIn('command -v ' + name, row['when'])
        self.assertIn('pwn4rchy.network.nmap', rows)

    def test_binary_inventory_detects_path_shadow_without_executing_tool(self):
        from subprocess import CompletedProcess
        output = io.StringIO()
        files = '/usr/bin/nmap\n/usr/bin/ncat\n/usr/share/applications/nmap.desktop\n'
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn.shutil, 'which', return_value='/tmp/custom/nmap'), \
             patch.object(pwn, 'probe', return_value=CompletedProcess([], 0, files, '')) as pacman, \
             patch.object(pwn.os.path, 'isfile', return_value=True), \
             patch.object(pwn.os, 'access', return_value=True), \
             patch.object(pwn, 'run') as run, redirect_stdout(output):
            self.assertEqual(pwn.show_binaries(argparse.Namespace(tool='nmap', json=True)), 0)
        row = json.loads(output.getvalue())
        self.assertFalse(row['command_in_package'])
        self.assertEqual(row['executables'], ['/usr/bin/ncat', '/usr/bin/nmap'])
        self.assertEqual(row['desktop_files'], ['/usr/share/applications/nmap.desktop'])
        pacman.assert_called_once_with(['pacman', '-Qlq', '--', 'nmap'])
        run.assert_not_called()

    def test_binary_inventory_handles_uninstalled_external_and_pacman_failure(self):
        from subprocess import CompletedProcess
        for tool, installed, status in [('nmap', set(), 'not installed'), ('vibe', set(), 'not applicable')]:
            output = io.StringIO()
            with self.subTest(tool=tool), patch.object(pwn, 'installed_packages', return_value=installed), \
                 patch.object(pwn.shutil, 'which', return_value=None), patch.object(pwn, 'probe') as pacman, \
                 redirect_stdout(output):
                pwn.show_binaries(argparse.Namespace(tool=tool, json=True))
                self.assertEqual(json.loads(output.getvalue())['package_files_status'], status)
                pacman.assert_not_called()
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn, 'probe', return_value=CompletedProcess([], 1, '', 'database error')):
            with self.assertRaisesRegex(common.PwnError, 'database error'):
                pwn.show_binaries(argparse.Namespace(tool='nmap', json=True))

    def test_binary_inventory_marks_artex_as_unblocked(self):
        output = io.StringIO()
        with patch.object(pwn.shutil, 'which', return_value='/usr/bin/docker'), redirect_stdout(output):
            pwn.show_binaries(argparse.Namespace(tool='artex', json=True))
        self.assertFalse(json.loads(output.getvalue())['blocked'])

    def test_catalog_distinguishes_standard_optional_and_install_only_entries(self):
        fixtures = {'nmap': common.TOOLS['nmap'], 'wayvnc': common.TOOLS['wayvnc'],
                    'openrgb': common.TOOLS['openrgb']}
        output = io.StringIO()
        with patch.object(pwn, 'TOOLS', fixtures), \
             patch.object(pwn, 'installed_packages', return_value={'openrgb'}), \
             patch.object(pwn.shutil, 'which', side_effect=lambda command: '/test/openrgb' if command == 'openrgb' else None), \
             redirect_stdout(output):
            pwn.show_tools(argparse.Namespace(catalog=True, json=True))
        statuses = {row['id']: row['status'] for row in json.loads(output.getvalue())}
        self.assertEqual(statuses, {'nmap': 'not installed', 'wayvnc': 'optional', 'openrgb': 'installed'})
        self.assertFalse(pwn.tool_ready(common.TOOLS['openrgb'], {'openrgb'}))

    def test_catalog_preserves_missing_dependency_and_external_ready(self):
        with patch.object(pwn.shutil, 'which', return_value='/test/command'):
            self.assertEqual(pwn.tool_status(common.TOOLS['nikto'], {'nikto'}), 'dependency missing')
            self.assertEqual(pwn.tool_status(common.TOOLS['vibe'], set()), 'ready')
            self.assertEqual(pwn.tool_status(common.TOOLS['nmap'], {'nmap'}), 'ready')

    def test_artex_catalog_reflects_existing_installation(self):
        artex_tool = common.TOOLS['artex']
        for present in (False, True):
            output = io.StringIO()
            with self.subTest(legacy=present), patch.object(pwn, 'TOOLS', {'artex': artex_tool}), \
                 patch.object(pwn, 'installed_packages', return_value={'docker'}), \
                 patch.object(pwn, 'artex_installed', return_value=present), \
                 patch.object(pwn.shutil, 'which', return_value='/usr/bin/docker'), \
                 redirect_stdout(output):
                self.assertEqual(pwn.show_tools(argparse.Namespace(catalog=True, json=True)), 0)
                self.assertEqual(json.loads(output.getvalue())[0]['status'], 'ready' if present else 'optional')
                self.assertEqual(pwn.tool_ready(artex_tool, {'docker'}), present)

    def test_legacy_artex_is_visible_without_catalog_or_docker(self):
        output = io.StringIO()
        with patch.object(pwn, 'TOOLS', {'artex': common.TOOLS['artex']}), \
             patch.object(pwn, 'installed_packages', return_value=set()), \
             patch.object(pwn, 'artex_installed', return_value=True), redirect_stdout(output):
            pwn.show_tools(argparse.Namespace(catalog=False, json=True))
        self.assertEqual(json.loads(output.getvalue())[0]['status'], 'ready')

    def test_update_availability_preserves_native_up_to_date_status(self):
        native_results = [
            common.subprocess.CompletedProcess([], 0, 'omarchy 4.5 -> 4.6\n', ''),
            common.subprocess.CompletedProcess([], 1, 'Omarchy is up to date\n', ''),
        ]
        for result in native_results:
            with self.subTest(result=result), patch.object(pwn, 'omarchy_check'), \
                 patch.object(pwn, 'probe', return_value=result) as probe, \
                 redirect_stdout(io.StringIO()) as output:
                self.assertEqual(pwn.update(argparse.Namespace(apply=False)), 0)
                self.assertIn(result.stdout.strip(), output.getvalue())
                self.assertIn('does not verify all system packages', output.getvalue())
                probe.assert_called_once_with(['omarchy', 'update', 'available'])

    def test_update_availability_reports_errors_instead_of_success(self):
        failures = [
            common.subprocess.CompletedProcess([], 1, '', 'command timed out'),
            common.subprocess.CompletedProcess([], 1, 'unexpected failure', ''),
            common.subprocess.CompletedProcess([], 0, '', ''),
            common.subprocess.CompletedProcess([], 2, '', 'bad invocation'),
        ]
        for result in failures:
            with self.subTest(result=result), patch.object(pwn, 'omarchy_check'), \
                 patch.object(pwn, 'probe', return_value=result), \
                 self.assertRaisesRegex(common.PwnError, 'could not be checked'):
                pwn.update(argparse.Namespace(apply=False))

    def test_missing_package_databases_report_safe_recovery(self):
        result = common.subprocess.CompletedProcess([], 1, '', "warning: database file for 'extra' does not exist")
        with patch.object(common, 'installed_packages', return_value=set()), patch.object(common, 'probe', return_value=result):
            with self.assertRaises(common.PwnError) as error:
                common.package_plan({'nmap': common.TOOLS['nmap']})
        self.assertIn('omarchy update', str(error.exception))
        self.assertIn('partial upgrade', str(error.exception))

    def test_pwn_dry_run_checks_external_architecture_without_installing(self):
        args = argparse.Namespace(items=['vibe'], dry_run=True)
        with patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'package_plan', return_value=[]), \
             patch.object(common.shutil, 'which', return_value=None), \
             patch.object(common.platform, 'machine', return_value='unsupported-test-cpu'), \
             patch.object(pwn, 'install_packages') as install_packages:
            with self.assertRaisesRegex(common.PwnError, 'no selected wheel'):
                pwn.install(args)
            install_packages.assert_not_called()

    def test_nikto_requires_xml_writer_in_plan_menu_and_launch(self):
        ok = common.subprocess.CompletedProcess([], 0, '', '')
        with patch.object(common, 'installed_packages', return_value={'nikto'}), \
             patch.object(common, 'probe', return_value=ok):
            self.assertEqual(common.package_plan({'nikto': common.TOOLS['nikto']}), ['extra/perl-xml-writer'])
        self.assertIn('nikto perl-xml-writer', desktop.menu_rows({})['pwn4rchy.web.nikto']['when'])
        with patch.object(pwn, 'installed_packages', return_value={'nikto'}):
            with self.assertRaisesRegex(common.PwnError, 'perl-xml-writer'):
                pwn.launch(argparse.Namespace(tool='nikto', input=[]))

    def test_podman_launcher_lists_local_images_with_supported_arguments(self):
        with patch.object(pwn, 'installed_packages', return_value={'podman'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(argparse.Namespace(tool='podman', input=[])), 0)
            run.assert_called_once_with(['podman', 'images'])

    def test_wavemon_uses_separate_pseudoterminal(self):
        with patch.object(pwn, 'installed_packages', return_value={'wavemon'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=1) as run:
            self.assertEqual(pwn.launch(argparse.Namespace(tool='wavemon', input=[])), 1)
            run.assert_called_once_with(['/usr/bin/script', '-qefc', 'wavemon', '/dev/null'])

    def test_script_pty_survives_child_process_group_termination(self):
        command = "import os,signal;os.killpg(os.getpgrp(), signal.SIGTERM)"
        result = common.subprocess.run(['/usr/bin/script', '-qefc',
                                        common.shlex.join([sys.executable, '-c', command]), '/dev/null'],
                                       stdin=common.subprocess.DEVNULL, stdout=common.subprocess.PIPE,
                                       stderr=common.subprocess.STDOUT, timeout=8, check=False)
        self.assertEqual(result.returncode, 128 + signal.SIGTERM)

    def test_profiles_expand_exact_tools_without_optional_or_blocked_components(self):
        for key, profile in common.PROFILES.items():
            selected = common.select([key])
            self.assertEqual(list(selected), profile['tools'])
            self.assertTrue(all(not tool.get('manual') and not tool.get('external') for tool in selected.values()))
        combined = common.select(['profile-web', 'profile-defensive'])
        self.assertEqual(len(combined), len(set(combined)))
        self.assertNotIn('artex', combined)
        self.assertNotIn('openrgb', combined)
        with patch.dict(common.PROFILES, {'profile-invalid': {'tools': ['artex']}}):
            with self.assertRaises(common.PwnError):
                common.select(['profile-invalid'])

    def test_new_profiles_cover_development_fuzzing_and_crypto(self):
        expected = {'profile-exploit': {'gcc', 'gdb', 'pwntools'},
                    'profile-fuzzing': {'afl', 'libfuzzer'},
                    'profile-crypto': {'keepassxc', 'gnupg', 'hashcat'}}
        rows = desktop.menu_rows({})
        for profile, subset in expected.items():
            with self.subTest(profile=profile):
                self.assertTrue(subset <= set(common.select([profile])))
                self.assertIn(f'pwn4rchy.profiles.{profile}', rows)
                self.assertLessEqual(len(rows[f'pwn4rchy.profiles.{profile}']['label']), 20)

    def test_profile_listing_and_menu_include_nikto_dependency(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(pwn.show_profiles(argparse.Namespace(json=True)), 0)
        web = next(p for p in json.loads(output.getvalue()) if p['id'] == 'profile-web')
        self.assertIn('nikto', web['tools'])
        self.assertIn('extra/perl-xml-writer', web['packages'])
        rows = desktop.menu_rows({})
        self.assertIn('profiles', rows['pwn4rchy.profiles.list']['action'])
        web_row = rows['pwn4rchy.profiles.profile-web']
        self.assertIn('profile-web', web_row['action'])
        self.assertIn('perl-xml-writer', web_row['when'])

    def test_profile_listing_fits_a_narrow_terminal(self):
        output = io.StringIO()
        with redirect_stdout(output), patch.object(pwn.shutil, 'get_terminal_size', return_value=pwn.os.terminal_size((60, 24))):
            pwn.show_profiles(argparse.Namespace(json=False))
        self.assertTrue(all(len(line) <= 60 for line in output.getvalue().splitlines()))

    def test_categories_and_menu_are_complete(self):
        self.assertEqual(len(common.CATEGORIES), 16)
        self.assertIn('fuzzing', common.CATEGORIES)
        self.assertIn('stealth', common.CATEGORIES)
        self.assertNotIn('monitoring', common.CATEGORIES)
        self.assertEqual(common.TOOLS['afl']['category'], 'fuzzing')
        rows = desktop.menu_rows({})
        for category in common.CATEGORIES:
            self.assertIn('pwn4rchy.' + category, rows)
        for name, tool in common.TOOLS.items():
            self.assertIn('pwn4rchy.' + tool['category'] + '.' + name, rows)

    def test_main_menu_labels_fit_observed_compact_menu(self):
        rows = desktop.menu_rows({})
        for key in ("pwn4rchy.doctor", "pwn4rchy.services"):
            self.assertLessEqual(len(rows[key]["label"]), 20)

    def test_category_install_labels_fit_observed_native_menu(self):
        rows = desktop.menu_rows({})
        for category in common.CATEGORIES:
            item = rows.get(f'pwn4rchy.{category}.install')
            if item:
                self.assertEqual(item['label'], 'Install tools')
                self.assertLessEqual(len(item['label']), 16)

    def test_compact_menu_labels_keep_full_text_searchable(self):
        rows = desktop.menu_rows({})
        long_rows = {key: item['label'] for key, item in rows.items()
                     if key.startswith('pwn4rchy.') and len(item.get('label', '')) > 20}
        self.assertEqual(long_rows, {})
        kerberos = rows['pwn4rchy.identity.kerberos']
        self.assertEqual(kerberos['label'], 'Kerberos tickets')
        self.assertIn('Show current Kerberos tickets', kerberos['searchTerms'])
        self.assertNotIn('description', kerberos)

    def test_security_menu_labels_fit_compact_native_menu(self):
        rows = desktop.menu_rows({})
        too_long = {key: value['label'] for key, value in rows.items()
                    if key.startswith('pwn4rchy.') and len(value.get('label', '')) > 29}
        self.assertEqual(too_long, {})

    def test_native_about_and_manual_actions_are_not_shadowed(self):
        rows = desktop.menu_rows({})
        self.assertNotIn('about', rows)
        self.assertNotIn('learn.omarchy', rows)
        self.assertEqual(rows['pwn4rchy.about']['action'], 'omarchy-launch-about')
        generated = desktop.parse_menu(desktop.merge_menu('{\n}\n'))
        self.assertNotIn('about', generated)
        self.assertNotIn('learn.omarchy', generated)

    def test_menu_merge_preserves_unmanaged_entries_and_is_idempotent(self):
        original = '{\n  "about": {"label": "Mine"},\n  "personal": {"label": "Personal"}\n}\n'
        once = desktop.merge_menu(original)
        self.assertEqual(once, desktop.merge_menu(once))
        parsed = desktop.parse_menu(once)
        self.assertEqual(parsed['about']['label'], 'Mine')
        self.assertEqual(parsed['personal']['label'], 'Personal')

    def test_shell_command_is_idempotent_and_preserves_existing_content(self):
        original = b'# user config\nalias hi=hello\n'
        configured = desktop.add_shell_command(original)
        self.assertTrue(configured.startswith(original))
        self.assertEqual(configured, desktop.add_shell_command(configured))
        self.assertIn(b'pwn() { "$HOME/.local/bin/pwn" "$@"; }', configured)

    def test_existing_shell_command_is_not_overwritten(self):
        with self.assertRaises(common.PwnError):
            desktop.add_shell_command(b'alias pwn=other\n')

    def test_pwntools_uses_absolute_command(self):
        self.assertEqual(common.TOOLS['pwntools']['command'], '/usr/bin/pwn')

    def test_strix_is_optional_and_has_install_and_launch_rows(self):
        self.assertNotIn("strix", common.select(["ai"]))
        self.assertIn("strix", common.select(["strix"]))
        rows = desktop.menu_rows({})
        self.assertIn("pwn4rchy.ai.strix", rows)
        self.assertIn("pwn4rchy.ai.strix.install", rows)

    def test_strix_installer_rejects_unknown_arch_before_install(self):
        with patch.object(common.shutil, "which", return_value=None), \
             patch.object(common.platform, "machine", return_value="unknown-cpu"):
            with self.assertRaises(common.PwnError):
                common.external_preflight(common.TOOLS["strix"])

    def test_strix_installer_preserves_existing_executable(self):
        with patch.object(common.shutil, "which", return_value="/existing/strix"), \
             patch.object(common, "logged") as logged:
            common.install_external(common.TOOLS["strix"])
            logged.assert_not_called()

    def test_existing_strix_does_not_install_or_require_pipx(self):
        with patch.object(common.shutil, 'which', return_value='/existing/strix'), \
             patch.object(common, 'installed_packages', return_value=set()), \
             patch.object(common, 'logged') as logged:
            self.assertEqual(common.package_plan({'strix': common.TOOLS['strix']}), [])
            common.install_packages({'strix': common.TOOLS['strix']}, [])
            logged.assert_not_called()

    def test_existing_external_does_not_hide_another_tools_package(self):
        ordinary = {'package': 'extra/python-pipx', 'command': 'pipx'}
        available = common.subprocess.CompletedProcess([], 0, '', '')
        with patch.object(common.shutil, 'which', return_value='/existing/strix'), \
             patch.object(common, 'installed_packages', return_value=set()), \
             patch.object(common, 'probe', return_value=available):
            self.assertEqual(common.package_plan({'strix': common.TOOLS['strix'], 'other': ordinary}),
                             ['extra/python-pipx'])

    def test_new_external_still_requires_support_package(self):
        for key in ('vibe', 'strix'):
            with self.subTest(key=key), \
                 patch.object(common.shutil, 'which', side_effect=[None, '/new/tool']), \
                 patch.object(common, 'external_preflight'), \
                 patch.object(common, 'install_external'), \
                 patch.object(common, 'installed_packages', return_value=set()):
                with self.assertRaisesRegex(common.PwnError, 'missing packages'):
                    common.install_packages({key: common.TOOLS[key]}, [])

    def test_vibe_is_explicit_and_uses_native_menu_launcher(self):
        self.assertNotIn('vibe', common.select(['all']))
        self.assertIn('vibe', common.select(['vibe']))
        rows = desktop.menu_rows({})
        self.assertIn('pwn4rchy.ai.vibe.install', rows)
        self.assertIn('pwn4rchy.ai.vibe', rows)
        self.assertIn('omarchy-launch-tui', rows['pwn4rchy.ai.vibe']['action'])
        with patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(argparse.Namespace(tool='vibe', input=[])), 0)
            run.assert_called_once_with(['vibe'])

    def test_existing_vibe_does_not_install_or_require_uv(self):
        with patch.object(common.shutil, 'which', return_value='/existing/vibe'), \
             patch.object(common, 'installed_packages', return_value=set()), \
             patch.object(common, 'logged') as logged:
            self.assertEqual(common.package_plan({'vibe': common.TOOLS['vibe']}), [])
            common.install_packages({'vibe': common.TOOLS['vibe']}, [])
            logged.assert_not_called()

    def test_vibe_rejects_bad_wheel_before_running_uv(self):
        with tempfile.TemporaryDirectory() as state, \
             patch.object(common, 'STATE', Path(state)), \
             patch.object(common.shutil, 'which', return_value=None), \
             patch.object(common.platform, 'machine', return_value='x86_64'), \
             patch.object(common.sys.stdin, 'isatty', return_value=True), \
             patch.object(common.Path, 'is_file', return_value=True), \
             patch.object(common, 'urlopen', return_value=io.BytesIO(b'invalid wheel')), \
             patch.object(common, 'logged') as logged:
            with self.assertRaisesRegex(common.PwnError, 'checksum mismatch'):
                common.install_external(common.TOOLS['vibe'])
            logged.assert_not_called()

    def test_vibe_keeps_verified_wheel_and_preserves_modified_cache(self):
        content = b'wheel fixture'
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as state, patch.object(common, 'STATE', Path(state)), \
             patch.object(common, 'urlopen', return_value=io.BytesIO(content)) as download:
            path = common.verified_vibe_wheel('https://example.invalid/vibe.whl', digest)
            self.assertEqual(path.read_bytes(), content)
            self.assertEqual(common.verified_vibe_wheel('https://example.invalid/vibe.whl', digest), path)
            download.assert_called_once()
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(common.PwnError, 'preserved for review'):
                common.verified_vibe_wheel('https://example.invalid/vibe.whl', digest)
            self.assertEqual(path.read_bytes(), b'changed')

    def test_vibe_limits_download_and_preserves_oversized_cache(self):
        content = b'12345'
        digest = hashlib.sha256(content).hexdigest()
        with tempfile.TemporaryDirectory() as state, patch.object(common, 'STATE', Path(state)), \
             patch.object(common, 'MAX_VIBE_WHEEL', 4), \
             patch.object(common, 'urlopen', return_value=io.BytesIO(content)):
            with self.assertRaisesRegex(common.PwnError, 'exceeds the size limit'):
                common.verified_vibe_wheel('https://example.invalid/vibe.whl', digest)
            directory = Path(state) / 'downloads' / ('vibe-' + digest)
            self.assertEqual(list(directory.iterdir()), [])
            cache = directory / 'vibe.whl'
            cache.write_bytes(content)
            with self.assertRaisesRegex(common.PwnError, 'exceeds the size limit'):
                common.verified_vibe_wheel('https://example.invalid/vibe.whl', digest)
            self.assertEqual(cache.read_bytes(), content)

    def test_vibe_rejects_unselected_architecture(self):
        with patch.object(common.shutil, 'which', return_value=None), \
             patch.object(common.platform, 'machine', return_value='unknown-cpu'):
            with self.assertRaises(common.PwnError):
                common.external_preflight(common.TOOLS['vibe'])

    def test_empty_input_does_not_close_the_interactive_launcher(self):
        args = argparse.Namespace(tool='nmap', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help'), \
             patch('builtins.input', side_effect=['', ':q']) as prompt, patch.object(pwn, 'run') as run:
            self.assertEqual(pwn.launch(args), 0)
            self.assertEqual(prompt.call_count, 2)
            run.assert_not_called()

    def test_interactive_launcher_supports_sudo_and_reuses_window(self):
        args = argparse.Namespace(tool='nmap', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help'), \
             patch('builtins.input', side_effect=['sudo nmap --version', '--help', ':q']), \
             patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(args), 0)
            self.assertEqual(run.call_args_list[0].args[0], ['sudo', '--', 'nmap', '--version'])
            self.assertEqual(run.call_args_list[1].args[0], ['nmap', '--help'])

    def test_nvidia_reports_new_cuda_umd_version(self):
        from subprocess import CompletedProcess
        results = [CompletedProcess([], 0, 'RTX 3070, 8192, 615.78.08, 8.6\n', ''),
                   CompletedProcess([], 0, 'CUDA UMD Version: 13.4', '')]
        with patch.object(common.shutil, 'which', return_value='/usr/bin/nvidia-smi'), \
             patch.object(common, 'probe', side_effect=results):
            self.assertEqual(common.nvidia()[0], (13, 4))

    def test_scapy_can_launch_with_explicit_sudo(self):
        args = argparse.Namespace(tool='scapy', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'python-scapy'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help'), \
             patch('builtins.input', side_effect=['sudo scapy', ':q']), \
             patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(args), 0)
            run.assert_called_once_with(['sudo', '--', 'python3', '-m', 'scapy'])

    def test_interactive_manual_is_shown_on_open_and_on_request_without_running_tool(self):
        args = argparse.Namespace(tool='nmap', input=[])
        with patch.object(pwn, 'installed_packages', return_value={'nmap'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn.sys.stdin, 'isatty', return_value=True), \
             patch.object(pwn, 'show_tool_help') as help_view, \
             patch('builtins.input', side_effect=[':help', ':q']), patch.object(pwn, 'run') as run:
            self.assertEqual(pwn.launch(args), 0)
            self.assertEqual(help_view.call_count, 2)
            run.assert_not_called()

    def test_manual_uses_selected_page_and_handles_missing_manual(self):
        from subprocess import CompletedProcess
        output = io.StringIO()
        with patch.object(pwn.shutil, 'which', return_value='/usr/bin/man'), \
             patch.object(pwn.subprocess, 'run', return_value=CompletedProcess([], 1)) as process, \
             redirect_stdout(output):
            pwn.show_tool_help(common.TOOLS['scapy'])
        self.assertEqual(process.call_args.args[0], ['man', '--', 'scapy'])
        self.assertIn('No local manual for scapy', output.getvalue())

    def test_manual_success_and_timeout_do_not_probe_tool(self):
        from subprocess import CompletedProcess, TimeoutExpired
        def display(argv, **kwargs):
            kwargs['stdout'].write(b'NAME\n  nmap - network scanner\n')
            return CompletedProcess(argv, 0)
        output = io.StringIO()
        with patch.object(pwn.shutil, 'which', return_value='/usr/bin/man'), \
             patch.object(pwn.subprocess, 'run', side_effect=display) as process, redirect_stdout(output):
            pwn.show_tool_help(common.TOOLS['nmap'])
        self.assertEqual(process.call_args.args[0], ['man', '--', 'nmap'])
        self.assertIn('network scanner', output.getvalue())
        output = io.StringIO()
        with patch.object(pwn.shutil, 'which', return_value='/usr/bin/man'), \
             patch.object(pwn.subprocess, 'run', side_effect=TimeoutExpired('man', 5)), redirect_stdout(output):
            pwn.show_tool_help(common.TOOLS['nmap'])
        self.assertIn('Could not read the local manual', output.getvalue())

    def test_libfuzzer_launcher_passes_sanitizer_prefix(self):
        args = argparse.Namespace(tool='libfuzzer', input=['sample.cc', '-o', 'sample'])
        with patch.object(pwn, 'installed_packages', return_value={'clang'}), \
             patch.object(pwn, 'check_program'), patch.object(pwn, 'run', return_value=0) as run:
            self.assertEqual(pwn.launch(args), 0)
            run.assert_called_once_with(['clang++', '-fsanitize=fuzzer', 'sample.cc', '-o', 'sample'])

    def test_ollama_model_storage_writes_only_managed_environment(self):
        args = argparse.Namespace(action='models-dir', model='/tmp')
        with patch.object(pwn.Path, 'home', return_value=Path('/nonexistent-pwn4rchy-test')), \
             patch.object(pwn, 'locked', return_value=nullcontext()), \
             patch.object(pwn, 'atomic_write') as write:
            self.assertEqual(pwn.ai(args), 0)
            path, data, mode = write.call_args.args
            self.assertEqual(path, Path('/nonexistent-pwn4rchy-test/.config/pwn4rchy/ollama.env'))
            self.assertEqual(data, b'# Managed by Pwn4rchy\nOLLAMA_MODELS="/tmp"\n')
            self.assertEqual(mode, 0o600)

    def test_cuda_accepts_matching_opencl_but_rejects_driver_changes(self):
        from subprocess import CompletedProcess
        with patch.object(common, 'nvidia', return_value=((13, 4), 'GPU, 8192, 615.78.08, 8.6')), \
             patch.object(common, 'installed_packages', return_value={'nvidia-utils'}), \
             patch.object(common, 'probe', side_effect=[
                 CompletedProcess([], 0, 'opencl-nvidia 615.78.08-1\ncuda 13.4.3-1\n', ''),
                 CompletedProcess([], 0, 'nvidia-utils 615.78.08-1\n', '')]):
            common.verify_cuda_plan(['extra/ollama-cuda'])
        with patch.object(common, 'nvidia', return_value=((13, 4), 'GPU, 8192, 615.78.08, 8.6')), \
             patch.object(common, 'installed_packages', return_value={'nvidia-utils'}), \
             patch.object(common, 'probe', return_value=CompletedProcess([], 0, 'nvidia-utils 999-1\n', '')):
            with self.assertRaises(common.PwnError):
                common.verify_cuda_plan(['extra/ollama-cuda'])

    def test_cuda_rejects_opencl_version_mismatch(self):
        from subprocess import CompletedProcess
        with patch.object(common, 'nvidia', return_value=((13, 4), 'GPU, 8192, 615.78.08, 8.6')), \
             patch.object(common, 'installed_packages', return_value={'nvidia-utils'}), \
             patch.object(common, 'probe', side_effect=[
                 CompletedProcess([], 0, 'opencl-nvidia 999-1\ncuda 13.4.3-1\n', ''),
                 CompletedProcess([], 0, 'nvidia-utils 615.78.08-1\n', '')]):
            with self.assertRaises(common.PwnError):
                common.verify_cuda_plan(['extra/ollama-cuda'])

    def test_invalid_tool_does_not_select_packages(self):
        with self.assertRaises(common.PwnError):
            common.select(['does-not-exist'])


if __name__ == '__main__':
    unittest.main()

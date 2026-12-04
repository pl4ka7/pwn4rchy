import argparse
import hashlib
from io import BytesIO
from pathlib import Path
import sys
import tarfile
import tempfile
from contextlib import redirect_stderr
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import artex
import baarai
import common
import desktop
import install
import pwn


class ArtexTests(unittest.TestCase):
    def test_backup_copies_database_and_files_and_restores_postgres_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_revision = 'a' * 40
            root = Path(tmp) / 'artex'
            deployment = root / 'baarai'
            for name in ('data', 'keys', 'skills'):
                (deployment / name).mkdir(parents=True)
                (deployment / name / 'fixture').write_text('synthetic ' + name)
            for name in ('artex.env', 'compose.yml', 'installed-revision'):
                (deployment / name).write_text('synthetic ' + name)
            source = deployment / 'source'
            source.mkdir()
            (source / 'docker-compose.yml').write_text('synthetic upstream')
            target = Path(tmp) / 'backup.tar.gz'
            commands = []
            running = set()
            fail_dump = [False]
            malformed = [False]

            def fake_run(argv, **kwargs):
                commands.append(argv)
                if argv[0] == '/usr/bin/git':
                    self.assertEqual(kwargs['env']['GIT_NO_LAZY_FETCH'], '1')
                    self.assertEqual(kwargs['env']['GIT_TERMINAL_PROMPT'], '0')
                    if '--get-regexp' in argv:
                        return SimpleNamespace(returncode=1, stdout=b'')
                    return SimpleNamespace(returncode=0, stdout=(old_revision + '\n') if 'rev-parse' in argv else b'')
                if argv[:2] == ['compose', 'ps']:
                    return SimpleNamespace(returncode=0, stdout='\n'.join(sorted(running)) + '\n')
                if argv[:2] == ['docker', 'ps']:
                    return SimpleNamespace(returncode=0, stdout='')
                if argv[:3] == ['/usr/bin/sudo', '--', '/usr/bin/tar']:
                    stage = Path(argv[argv.index('-C') + 1])
                    with tarfile.open(fileobj=kwargs['stdout'], mode='w:gz') as archive:
                        archive.add(stage / 'database.dump', arcname='database.dump')
                        archive.add(stage / 'manifest.json', arcname='manifest.json')
                        for item in ('data', 'keys', 'skills', 'artex.env', 'compose.yml', 'installed-revision'):
                            if item == 'keys' and malformed[0]:
                                info = tarfile.TarInfo('keys')
                                info.size = 1
                                archive.addfile(info, BytesIO(b'x'))
                            else:
                                archive.add(deployment / item, arcname=item)
                    return SimpleNamespace(returncode=0, stdout='')
                if argv[:2] == ['compose', 'up']:
                    running.add('postgres')
                if argv[:2] == ['compose', 'stop']:
                    running.remove('postgres')
                if 'pg_dump -Fc' in ' '.join(argv):
                    if fail_dump[0]:
                        return SimpleNamespace(returncode=1, stdout='')
                    kwargs['stdout'].write(b'PGDMP synthetic')
                return SimpleNamespace(returncode=0, stdout='')

            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', deployment), \
                 patch.object(artex, 'SOURCE', source), patch.object(artex, 'COMPOSE', deployment / 'compose.yml'), \
                 patch.object(baarai, 'compose_from_upstream', return_value='synthetic compose.yml') as compose_adapter, \
                 patch.object(artex, 'installed_revision', return_value=old_revision), \
                 patch.object(artex, 'docker_command', return_value=['docker']), \
                 patch.object(artex, 'compose', return_value=['compose']), \
                 patch.object(artex.subprocess, 'run', side_effect=fake_run), redirect_stdout(StringIO()):
                self.assertEqual(artex.backup(target), 0)
                compose_adapter.assert_called_with(b'synthetic upstream', revision=old_revision)
                self.assertEqual(running, set())
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                with tarfile.open(target, 'r:gz') as archive:
                    self.assertEqual(archive.extractfile('database.dump').read(), b'PGDMP synthetic')
                    self.assertEqual(archive.extractfile('keys/fixture').read(), b'synthetic keys')
                previous = target.read_bytes()
                with self.assertRaisesRegex(common.PwnError, 'already exists'):
                    artex.backup(target)
                self.assertEqual(target.read_bytes(), previous)
                commands.clear()
                running.add('postgres')
                self.assertEqual(artex.backup(Path(tmp) / 'already-running.tar.gz'), 0)
                self.assertEqual(running, {'postgres'})
                self.assertFalse(any(command[:2] in (['compose', 'up'], ['compose', 'stop']) for command in commands))
                running.clear()
                commands.clear()
                fail_dump[0] = True
                failed_target = Path(tmp) / 'failed.tar.gz'
                with self.assertRaisesRegex(common.PwnError, 'no backup was published'):
                    artex.backup(failed_target)
                self.assertFalse(failed_target.exists())
                self.assertEqual(running, set())
                self.assertTrue(any(command[:2] == ['compose', 'stop'] for command in commands))
                fail_dump[0] = False
                malformed[0] = True
                malformed_target = Path(tmp) / 'malformed.tar.gz'
                with self.assertRaisesRegex(common.PwnError, 'unsafe'):
                    artex.backup(malformed_target)
                self.assertFalse(malformed_target.exists())
                self.assertEqual(running, set())
                malformed[0] = False
                changed_target = Path(tmp) / 'changed-revision.tar.gz'
                with patch.object(artex, 'installed_revision', side_effect=[old_revision, old_revision, 'b' * 40]):
                    with self.assertRaisesRegex(common.PwnError, 'revision changed during backup'):
                        artex.backup(changed_target)
                self.assertFalse(changed_target.exists())
                self.assertEqual(running, set())
            self.assertTrue(any(command[:2] == ['compose', 'stop'] for command in commands))

    def test_backup_rejects_running_service_and_linked_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            deployment = root / 'baarai'
            for name in ('data', 'keys', 'skills'):
                (deployment / name).mkdir(parents=True)
            source = deployment / 'source'
            source.mkdir()
            (source / 'docker-compose.yml').write_text('synthetic upstream')
            (deployment / 'compose.yml').write_text('synthetic compose.yml')
            target = Path(tmp) / 'backup.tar.gz'
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', deployment), \
                 patch.object(artex, 'SOURCE', source), patch.object(artex, 'COMPOSE', deployment / 'compose.yml'), \
                 patch.object(baarai, 'compose_from_upstream', return_value='synthetic compose.yml'), \
                 patch.object(artex, 'installed_revision', return_value=baarai.REVISION), \
                 patch.object(artex, 'docker_command', return_value=['docker']), \
                 patch.object(artex, 'compose', return_value=['compose']), \
                 patch.object(artex.subprocess, 'run') as run:
                run.side_effect = [SimpleNamespace(returncode=1, stdout=b''), SimpleNamespace(returncode=0, stdout=baarai.REVISION + '\n'), SimpleNamespace(returncode=0, stdout=b''),
                                   SimpleNamespace(returncode=0, stdout=''), SimpleNamespace(returncode=0, stdout=''),
                                   SimpleNamespace(returncode=0, stdout='artex\n')]
                with self.assertRaisesRegex(common.PwnError, 'Stop ARTEX'):
                    artex.backup(target)
                self.assertFalse(target.exists())
                run.reset_mock()
                (deployment / 'data' / 'link').symlink_to('/tmp')
                run.side_effect = [SimpleNamespace(returncode=1, stdout=b''), SimpleNamespace(returncode=0, stdout=baarai.REVISION + '\n'), SimpleNamespace(returncode=0, stdout=b''),
                                   SimpleNamespace(returncode=0, stdout=str(deployment / 'data' / 'link'))]
                with self.assertRaisesRegex(common.PwnError, 'regular files and directories'):
                    artex.backup(target)
                self.assertEqual(run.call_count, 4)
                (deployment / 'data' / 'link').unlink()
                run.reset_mock()
                run.side_effect = [SimpleNamespace(returncode=1, stdout=b''), SimpleNamespace(returncode=0, stdout=baarai.REVISION + '\n'), SimpleNamespace(returncode=0, stdout=b''),
                                   SimpleNamespace(returncode=0, stdout=''), SimpleNamespace(returncode=1, stdout='')]
                with self.assertRaisesRegex(common.PwnError, 'no backup was published'):
                    artex.backup(target)
                self.assertFalse(target.exists())
                self.assertFalse(any('up' in call.args[0] for call in run.call_args_list))
                (deployment / 'compose.yml').write_text('personal configuration')
                run.reset_mock()
                with self.assertRaisesRegex(common.PwnError, 'Compose was modified'):
                    artex.backup(target)
                run.assert_not_called()
                (deployment / 'compose.yml').write_text('synthetic compose.yml')
                run.side_effect = [SimpleNamespace(returncode=1, stdout=b''), SimpleNamespace(returncode=0, stdout=baarai.REVISION + '\n'),
                                   SimpleNamespace(returncode=0, stdout=b'?? personal-file\x00')]
                with self.assertRaisesRegex(common.PwnError, 'source has local changes'):
                    artex.backup(target)
                self.assertFalse(target.exists())
                run.reset_mock()
                run.side_effect = [SimpleNamespace(returncode=0, stdout=b'remote.origin.promisor true\n')]
                with self.assertRaisesRegex(common.PwnError, 'partial Git clone'):
                    artex.backup(target)
                self.assertEqual(run.call_count, 1)

    def test_compose_adapter_rejects_unreviewed_content(self):
        with self.assertRaisesRegex(common.PwnError, 'differs from the reviewed revision'):
            baarai.compose_from_upstream(b'unexpected compose')

    def test_status_uninstalled_never_starts_process(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(artex, 'ROOT', Path(tmp)), \
             patch.object(artex, 'BROOT', Path(tmp) / 'baarai'), \
             patch.object(artex, 'installed', return_value=False), patch.object(artex, 'run') as run:
            self.assertEqual(artex.manage(argparse.Namespace(action='status')), 0)
            run.assert_not_called()

    def test_install_is_only_invoked_by_explicit_action(self):
        with patch.object(artex, 'install', return_value=0) as install:
            self.assertEqual(artex.manage(argparse.Namespace(action='install')), 0)
            install.assert_called_once()

    def test_start_requires_installed_revision_and_opens_no_browser(self):
        with patch.object(artex, 'installed', return_value=False), patch.object(artex, 'run') as run:
            with self.assertRaises(common.PwnError):
                artex.manage(argparse.Namespace(action='start'))
            run.assert_not_called()
        with patch.object(artex, 'installed', return_value=True), \
             patch.object(artex, 'docker_command', return_value=['docker']), \
             patch.object(artex, 'run', return_value=0) as run:
            self.assertEqual(artex.manage(argparse.Namespace(action='start')), 0)
            self.assertEqual(run.call_args.args[0][-3:], ['up', '-d', '--no-build'])
            self.assertIn('-i', run.call_args.args[0])

    def test_install_builds_baarai_and_preserves_old_installation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            root.mkdir()
            old = root / 'installed-revision'
            old.write_text('old-failsafe')
            target = root / 'baarai'
            recorded = []
            def fake_logged(name, argv):
                recorded.append((name, argv))
                if name == 'artex-clone':
                    source = Path(argv[-1])
                    (source / 'skills').mkdir(parents=True)
                    (source / 'skills/example').write_text('upstream')
                    (source / 'docker-compose.yml').write_text('fixture')
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'SOURCE', target / 'source'), patch.object(artex, 'ENV', target / 'artex.env'), \
                 patch.object(artex, 'COMPOSE', target / 'compose.yml'), patch.object(artex, 'MARKER', target / 'installed-revision'), \
                 patch.object(artex.sys.stdin, 'isatty', return_value=True), \
                 patch.object(artex.platform, 'machine', return_value='x86_64'), \
                 patch.object(artex.shutil, 'disk_usage', return_value=SimpleNamespace(free=20 * 1024**3)), \
                 patch.object(artex.shutil, 'which', return_value='/usr/bin/fixture'), \
                 patch.object(artex, 'installed_packages', return_value={'git', 'docker', 'docker-compose', 'docker-buildx'}), \
                 patch.object(artex, 'probe', return_value=SimpleNamespace(returncode=0, stdout=baarai.REVISION)), \
                 patch.object(artex, 'docker_command', return_value=['docker']), \
                 patch.object(baarai, 'compose_from_upstream', return_value='fixture compose'), \
                 patch.object(artex, 'logged', side_effect=fake_logged), patch.object(artex, 'run') as run:
                self.assertEqual(artex.install(), 0)
                self.assertTrue(artex.installed())
                self.assertEqual(old.read_text(), 'old-failsafe')
                self.assertEqual((target / 'artex.env').stat().st_mode & 0o777, 0o600)
                self.assertEqual((target / 'installed-revision').read_text().strip(), baarai.REVISION)
                self.assertEqual([name for name, _ in recorded], ['artex-clone', 'artex-checkout', 'artex-build', 'artex-build-sandbox'])
                self.assertIn(baarai.REPOSITORY, recorded[0][1])
                self.assertFalse(any('up' in argv for _, argv in recorded))
                run.assert_not_called()
                self.assertEqual(artex.install(), 0)

    def test_failed_build_preserves_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'; root.mkdir()
            old = root / 'artex.env'; old.write_text('old file')
            target = root / 'baarai'
            def fail_clone(name, argv):
                raise common.PwnError('simulated clone failure')
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'installed', return_value=False), patch.object(artex.sys.stdin, 'isatty', return_value=True), \
                 patch.object(artex.platform, 'machine', return_value='x86_64'), \
                 patch.object(artex.shutil, 'disk_usage', return_value=SimpleNamespace(free=20 * 1024**3)), \
                 patch.object(artex.shutil, 'which', return_value='/usr/bin/fixture'), \
                 patch.object(artex, 'installed_packages', return_value={'git', 'docker', 'docker-compose', 'docker-buildx'}), \
                 patch.object(artex, 'docker_command', return_value=['docker']), patch.object(artex, 'logged', side_effect=fail_clone):
                with self.assertRaisesRegex(common.PwnError, 'simulated'):
                    artex.install()
            self.assertEqual(old.read_text(), 'old file')
            self.assertFalse(target.exists())
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['artex.env'])

    def test_compose_uses_adapter_for_the_installed_revision(self):
        old_revision = 'a' * 40
        new_revision = 'b' * 40
        adapters = {old_revision: lambda content: 'old:' + content.decode(),
                    new_revision: lambda content: 'new:' + content.decode()}
        with patch.object(baarai, 'COMPOSE_ADAPTERS', adapters), patch.object(baarai, 'REVISION', new_revision):
            self.assertEqual(baarai.compose_from_upstream(b'fixture', revision=old_revision), 'old:fixture')
            self.assertEqual(baarai.compose_from_upstream(b'fixture'), 'new:fixture')
            with self.assertRaisesRegex(common.PwnError, 'No reviewed Compose adapter'):
                baarai.compose_from_upstream(b'fixture', revision='c' * 40)

    def test_recognized_previous_baarai_revision_remains_manageable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            target = root / 'baarai'
            (target / 'source').mkdir(parents=True)
            old_revision = 'a' * 40
            (target / 'installed-revision').write_text(old_revision)
            (target / 'artex.env').write_text('personal configuration')
            (target / 'compose.yml').write_text('previous composition')
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'SOURCE', target / 'source'), patch.object(artex, 'ENV', target / 'artex.env'), \
                 patch.object(artex, 'COMPOSE', target / 'compose.yml'), patch.object(artex, 'MARKER', target / 'installed-revision'), \
                 patch.object(baarai, 'KNOWN_REVISIONS', frozenset({old_revision, baarai.REVISION})), \
                 patch.object(artex, 'docker_command', return_value=['docker']), \
                 patch.object(artex, 'run', return_value=0) as run, redirect_stdout(StringIO()) as output:
                self.assertTrue(artex.installed())
                summary = artex.install_summary()
                self.assertIn(old_revision, summary)
                self.assertIn(baarai.REVISION, summary)
                self.assertIn('no automatic migration', summary)
                self.assertEqual(artex.install(), 0)
                self.assertEqual(artex.manage(argparse.Namespace(action='status')), 0)
                self.assertIn('No automatic migration is available', output.getvalue())
                self.assertEqual(run.call_args.args[0][-2:], ['ps', '-a'])
            self.assertEqual((target / 'installed-revision').read_text(), old_revision)
            self.assertEqual((target / 'artex.env').read_text(), 'personal configuration')

    def test_unknown_revision_or_linked_metadata_is_not_recognized(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            target = root / 'baarai'
            (target / 'source').mkdir(parents=True)
            marker, env, compose = (target / name for name in ('installed-revision', 'artex.env', 'compose.yml'))
            marker.write_text('unknown')
            env.touch(); compose.touch()
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'SOURCE', target / 'source'), patch.object(artex, 'ENV', env), \
                 patch.object(artex, 'COMPOSE', compose), patch.object(artex, 'MARKER', marker):
                self.assertFalse(artex.installed())
                with patch.object(artex, 'run') as run, redirect_stdout(StringIO()) as output:
                    self.assertEqual(artex.manage(argparse.Namespace(action='status')), 1)
                    self.assertIn('incomplete or unrecognized', output.getvalue())
                    run.assert_not_called()
                self.assertEqual(marker.read_text(), 'unknown')
                marker.write_text(baarai.REVISION)
                marker.unlink()
                external = Path(tmp) / 'external-marker'
                external.write_text(baarai.REVISION)
                marker.symlink_to(external)
                self.assertFalse(artex.installed())
                self.assertEqual(external.read_text(), baarai.REVISION)

    def test_existing_unmanaged_destination_stops_mixed_install_before_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            target = root / 'baarai'
            target.mkdir(parents=True)
            personal = target / 'personal'
            personal.write_text('leave intact')
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'installed', return_value=False), patch.object(artex.sys.stdin, 'isatty', return_value=True), \
                 patch.object(pwn, 'omarchy_check'), patch.object(pwn, 'read_selection'), \
                 patch.object(pwn, 'install_packages') as packages, patch.object(pwn, 'record_selection') as record:
                for dry_run in (False, True):
                    with self.subTest(dry_run=dry_run), self.assertRaisesRegex(common.PwnError, 'Existing or incomplete'):
                        pwn.install(argparse.Namespace(items=['nmap', 'artex'], dry_run=dry_run))
                packages.assert_not_called()
                record.assert_not_called()
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', target), \
                 patch.object(artex, 'installed', return_value=False), patch.object(artex.sys.stdin, 'isatty', return_value=True), \
                 patch.object(sys, 'argv', ['install.py', '--custom', 'nmap', 'artex']), \
                 patch.object(install, 'reject_root'), patch.object(install, 'omarchy_check'), \
                 patch.object(install, 'read_selection'), patch.object(install, 'install_packages') as packages, \
                 patch.object(install, 'build_plan') as build_plan, redirect_stderr(StringIO()) as errors:
                self.assertEqual(install.main(), 1)
                self.assertIn('Existing or incomplete', errors.getvalue())
                packages.assert_not_called()
                build_plan.assert_not_called()
            self.assertEqual(personal.read_text(), 'leave intact')

    def test_linked_destination_is_rejected_even_if_marker_appears_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'artex'
            root.mkdir()
            target = Path(tmp) / 'personal'
            target.mkdir()
            linked = root / 'baarai'
            linked.symlink_to(target, target_is_directory=True)
            with patch.object(artex, 'ROOT', root), patch.object(artex, 'BROOT', linked), \
                 patch.object(artex, 'installed', return_value=True):
                with self.assertRaisesRegex(common.PwnError, 'Linked ARTEX destination'):
                    artex.preflight_install()
            self.assertTrue(linked.is_symlink())
            self.assertEqual(list(target.iterdir()), [])

    def test_stop_preserves_volumes(self):
        with patch.object(artex, 'installed', return_value=True), \
             patch.object(artex, 'docker_command', return_value=['docker']), \
             patch.object(artex, 'run', return_value=0) as run:
            self.assertEqual(artex.manage(argparse.Namespace(action='stop')), 0)
            self.assertEqual(run.call_args.args[0][-1], 'stop')
            self.assertNotIn('-v', run.call_args.args[0])

    def test_menu_exposes_baarai_management_actions(self):
        rows = desktop.menu_rows({})
        for action in ('install', 'start', 'open', 'status', 'stop', 'logs'):
            self.assertIn('pwn4rchy.ai.artex.' + action, rows)
        self.assertIn('optional/artex/baarai/installed-revision', rows['pwn4rchy.ai.artex.install']['when'])

    def test_menu_update_preserves_personal_rows(self):
        source = ('{\n  // BEGIN Pwn4rchy\n'
                  '  "pwn4rchy.ai.artex.install": {"label":"Install"},\n'
                  '  // END Pwn4rchy\n'
                  '  "personal": {"label":"Personal"}\n}\n')
        updated = desktop.merge_menu(source)
        rows = desktop.parse_menu(updated)
        self.assertIn('pwn4rchy.ai.artex.install', rows)
        self.assertEqual(rows['personal']['label'], 'Personal')
        self.assertEqual(desktop.merge_menu(updated), updated)

if __name__ == '__main__':
    unittest.main()

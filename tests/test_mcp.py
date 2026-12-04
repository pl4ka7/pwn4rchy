import argparse
import json
from contextlib import nullcontext
from pathlib import Path
from subprocess import CompletedProcess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'omarchy'))
import mcp_manager
from common import PwnError


class MCPTests(unittest.TestCase):
    def test_insecure_existing_registry_is_preserved_and_cannot_execute(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(mcp_manager, 'REGISTRY', Path(directory) / 'servers.json'), \
             patch.object(mcp_manager.subprocess, 'run') as run:
            registry = mcp_manager.REGISTRY
            data = json.dumps({'local': ['/usr/bin/printf', 'fixture']})
            registry.write_text(data)
            registry.chmod(0o644)
            with self.assertRaisesRegex(PwnError, 'inaccessible to group and others'):
                mcp_manager.manage(argparse.Namespace(action='run', name='local', server_command=[]))
            run.assert_not_called()
            self.assertEqual(registry.read_text(), data)
            self.assertEqual(registry.stat().st_mode & 0o777, 0o644)

    def test_lifecycle_without_shell_or_auto_start(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(mcp_manager, 'REGISTRY', Path(directory) / 'servers.json'), \
             patch.object(mcp_manager, 'locked', side_effect=lambda: nullcontext()), \
             patch.object(mcp_manager.subprocess, 'run', return_value=CompletedProcess([], 0)) as run:
            add = argparse.Namespace(action='add', name='local', server_command=['--', '/usr/bin/printf', '%s', 'hello world'])
            self.assertEqual(mcp_manager.manage(add), 0)
            run.assert_not_called()
            self.assertEqual(mcp_manager.REGISTRY.stat().st_mode & 0o777, 0o600)
            self.assertEqual(mcp_manager.manage(argparse.Namespace(action='run', name='local', server_command=[])), 0)
            run.assert_called_once_with(['/usr/bin/printf', '%s', 'hello world'], check=False)
            self.assertEqual(mcp_manager.manage(argparse.Namespace(action='remove', name='local', server_command=[])), 0)
            self.assertEqual(mcp_manager.read_registry(), {})

    def test_registry_rejects_invalid_or_relative_commands(self):
        with tempfile.TemporaryDirectory() as directory, \
             patch.object(mcp_manager, 'REGISTRY', Path(directory) / 'servers.json'), \
             patch.object(mcp_manager, 'locked', side_effect=lambda: nullcontext()):
            with self.assertRaises(PwnError):
                mcp_manager.manage(argparse.Namespace(action='add', name='local', server_command=['relative']))
            mcp_manager.REGISTRY.write_text(json.dumps({'local': ['/usr/bin/printf', chr(0)]}))
            mcp_manager.REGISTRY.chmod(0o600)
            with self.assertRaises(PwnError):
                mcp_manager.read_registry()


if __name__ == '__main__':
    unittest.main()

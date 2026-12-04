#!/usr/bin/env python3
"""Check real MCP SDK initialize/discovery/call via Pwn4rchy's stdio runner."""
import asyncio
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

pwn = str(Path.home() / '.local/bin/pwn')
server = str(Path(__file__).with_name('mcp-synthetic-server.py').resolve())

async def protocol(env):
    params = StdioServerParameters(command=pwn, args=['mcp', 'run', 'fixture'], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            info = await session.initialize()
            tools = await session.list_tools()
            names = [tool.name for tool in tools.tools]
            assert names == ['echo_fixture'], names
            value = 'synthetic;$(not-a-command)'
            result = await session.call_tool('echo_fixture', {'text': value})
            assert not result.isError and any(getattr(part, 'text', None) == value for part in result.content)
            print('MCP_PROTOCOL', info.protocolVersion, 'SERVER', info.serverInfo.name, flush=True)
            print('MCP_TOOLS', names, 'SYNTHETIC_ECHO_OK', flush=True)

with tempfile.TemporaryDirectory(prefix='pwn-mcp-fixture-') as tmp:
    root = Path(tmp)
    env = {**os.environ, 'HOME':tmp, 'XDG_CONFIG_HOME':str(root/'config'),
           'XDG_STATE_HOME':str(root/'state'), 'XDG_DATA_HOME':str(root/'data')}
    def run(*args):
        proc = subprocess.run([pwn, *args], env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=30)
        print('COMMAND', ' '.join(args[:3]), 'EXIT', proc.returncode, flush=True)
        print(proc.stdout, proc.stderr, sep='', flush=True)
        return proc
    added = run('mcp', 'add', 'fixture', '--', '/usr/bin/python3', '-u', server)
    assert added.returncode == 0
    registry = root/'config/pwn4rchy/mcp-servers.json'
    assert registry.stat().st_mode & 0o777 == 0o600
    original = hashlib.sha256(registry.read_bytes()).digest()
    duplicate = run('mcp', 'add', 'fixture', '--', '/usr/bin/true')
    assert duplicate.returncode == 1 and hashlib.sha256(registry.read_bytes()).digest() == original
    registry.chmod(0o644)
    rejected = run('mcp', 'run', 'fixture')
    assert rejected.returncode == 1 and 'inaccessible to group and others' in rejected.stderr
    assert registry.stat().st_mode & 0o777 == 0o644 and hashlib.sha256(registry.read_bytes()).digest() == original
    registry.chmod(0o600)
    listed = run('mcp', 'list')
    assert listed.returncode == 0 and 'fixture: /usr/bin/python3 (2 arguments)' in listed.stdout
    asyncio.run(asyncio.wait_for(protocol(env), timeout=30))
    assert hashlib.sha256(registry.read_bytes()).digest() == original
    removed = run('mcp', 'remove', 'fixture')
    assert removed.returncode == 0 and registry.read_text().strip() == '{}'
    missing = run('mcp', 'run', 'fixture')
    assert missing.returncode == 1 and 'Unknown MCP server' in missing.stderr
    print('MCP_SYNTHETIC_LIFECYCLE_OK', flush=True)

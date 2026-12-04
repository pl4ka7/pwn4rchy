"""Manage explicitly trusted local MCP stdio server commands."""
import json
import os
from pathlib import Path
import re
import subprocess

from common import CONFIG, PwnError, atomic_write, json_bytes, locked

REGISTRY = CONFIG / 'pwn4rchy' / 'mcp-servers.json'
NAME = re.compile(r'[a-z][a-z0-9_-]{0,63}\Z')


def read_registry():
    if REGISTRY.is_symlink() or (REGISTRY.exists() and not REGISTRY.is_file()):
        raise PwnError(f'Expected a regular MCP registry: {REGISTRY}')
    if not REGISTRY.exists():
        return {}
    info = REGISTRY.stat()
    if info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise PwnError(f'MCP registry must be owned by this user and inaccessible to group and others: {REGISTRY}')
    if info.st_size > 65536:
        raise PwnError('MCP registry exceeds 64 KiB.')
    try:
        value = json.loads(REGISTRY.read_text())
    except (ValueError, OSError) as exc:
        raise PwnError(f'Cannot read MCP registry: {exc}') from exc
    if not isinstance(value, dict) or any(not isinstance(k, str) or not NAME.fullmatch(k)
       or not isinstance(v, list) or not v or len(v) > 64
       or any(not isinstance(arg, str) or not arg or '\x00' in arg or len(arg) > 4096 for arg in v)
       or not os.path.isabs(v[0]) for k, v in value.items()):
        raise PwnError('MCP registry has an invalid format.')
    return value


def manage(args):
    if args.action == 'list':
        if args.name or args.server_command:
            raise PwnError('MCP list takes no arguments.')
        registry = read_registry()
        for name, command in sorted(registry.items()):
            print(f'{name}: {command[0]} ({len(command) - 1} arguments)')
        if not registry:
            print('No trusted MCP servers registered.')
        return 0
    if not args.name or not NAME.fullmatch(args.name):
        raise PwnError('MCP server name must start with a lowercase letter and contain only lowercase letters, digits, _ or -.')
    if args.action in {'run', 'remove'} and args.server_command:
        raise PwnError(f'MCP {args.action} takes only a server name.')
    if args.action == 'run':
        command = read_registry().get(args.name)
        if not command:
            raise PwnError(f'Unknown MCP server: {args.name}')
        if not os.path.isfile(command[0]) or not os.access(command[0], os.X_OK):
            raise PwnError(f'MCP executable is unavailable: {command[0]}')
        return subprocess.run(command, check=False).returncode
    with locked():
        registry = read_registry()
        if args.action == 'remove':
            if args.name not in registry:
                raise PwnError(f'Unknown MCP server: {args.name}')
            del registry[args.name]
        elif args.action == 'add':
            command = args.server_command or []
            if command and command[0] == '--':
                command = command[1:]
            if not command or not os.path.isabs(command[0]) or len(command) > 64:
                raise PwnError('Pass an absolute executable path and up to 63 arguments after --.')
            if any(not item or '\x00' in item or len(item) > 4096 for item in command):
                raise PwnError('Invalid MCP executable or argument.')
            if not os.path.isfile(command[0]) or not os.access(command[0], os.X_OK):
                raise PwnError(f'MCP executable is unavailable: {command[0]}')
            if args.name in registry:
                raise PwnError('MCP server already exists; remove it before replacing it.')
            registry[args.name] = command
        else:
            raise PwnError('Unknown MCP action.')
        data = json_bytes(registry)
        if len(data) > 65536:
            raise PwnError('MCP registry would exceed 64 KiB.')
        atomic_write(REGISTRY, data, 0o600)
    print(f'MCP server {args.name}: {args.action} complete.')
    return 0

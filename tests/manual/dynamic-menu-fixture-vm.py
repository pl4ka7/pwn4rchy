#!/usr/bin/env python3
"""Check discovery, menu generation and stale-entry rejection in the VM."""
import os
from pathlib import Path
import subprocess
import sys

home = Path.home()
pwn = str(home / '.local/bin/pwn')
env = {**os.environ, 'OMARCHY_PATH': '/usr/share/omarchy'}
sys.path.insert(0, str(home / '.local/share/pwn4rchy'))
from desktop import discovered_binaries, parse_menu


def call(*args, expected=0):
    result = subprocess.run([pwn, *args], env=env, text=True, capture_output=True, timeout=30)
    print('$ pwn', *args, 'exit', result.returncode)
    assert result.returncode == expected, result.stdout + result.stderr
    return result


assert subprocess.run(['pacman', '-Qq', 'aircrack-ng'], capture_output=True).returncode == 0
key = 'pwn4rchy.wireless.extra-aircrack.b' + 'airdecap-ng'.encode().hex()
menu_path = home / '.config/omarchy/extensions/omarchy-menu.jsonc'
initial = parse_menu(menu_path.read_text())
assert 'launch-extra aircrack airdecap-ng' in initial[key]['action']
print('INSTALLER_DISCOVERED_EXISTING_PACKAGE_OK')
call('menu-sync', '--dry-run')
call('menu-sync')
menu = parse_menu(menu_path.read_text())
assert 'launch-extra aircrack airdecap-ng' in menu[key]['action'], menu.get(key)
assert 'pwn4rchy.network.nmap' in menu and 'pwn4rchy.network.ncat' in menu
assert 'pwn4rchy.network.extra-nmap' not in menu
for category, tool, binary in [('identity', 'impacket', 'secretsdump.py'),
                               ('vulnerability', 'metasploit', 'msfvenom'),
                               ('forensics', 'volatility', 'volshell'),
                               ('reverse', 'ghidra', 'ghidra-analyzeHeadless')]:
    extra_key = f'pwn4rchy.{category}.extra-{tool}.b' + binary.encode().hex()
    assert f'launch-extra {tool} {binary}' in menu[extra_key]['action'], menu.get(extra_key)
print('ADDITIONAL_PACKAGE_MENU_ENTRIES_OK')
assert 'uwsm-app -- ghidra' in menu['pwn4rchy.reverse.ghidra']['action']
assert 'uwsm-app -- wireshark' in menu['pwn4rchy.network.wireshark']['action']
assert 'pwn4rchy.network.extra-wireshark' not in menu
assert ('ghidra', 'ghidra', 'ghidra') in discovered_binaries(('ghidra',))
assert ('wireshark', 'wireshark', 'org.wireshark.Wireshark') in discovered_binaries(('wireshark',))
print('CURATED_GUI_ACTIONS_PRESERVED_OK')
assert 'Menu changes: 0' in call('menu-sync', '--dry-run').stdout
text = menu_path.read_text()
assert '"label": "airdecap-ng"' in text
menu_path.write_text(text.replace('"label": "airdecap-ng"', '"label": "obsolete airdecap-ng"', 1))
call('install', 'aircrack')  # Package already present: no package download is required.
assert parse_menu(menu_path.read_text())[key]['label'] == 'airdecap-ng'
result = call('launch-extra', 'aircrack', 'not-an-installed-binary', '--', '--version', expected=1)
assert 'no longer available' in result.stderr
print('DYNAMIC_MENU_DISCOVERY_AND_STALE_REJECTION_OK')

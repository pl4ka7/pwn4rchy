#!/usr/bin/env python3
"""Exercise skill provisioning and preservation in isolated VM home directories."""
import os
from pathlib import Path
import subprocess
import tempfile

project = Path.cwd()
names = ('code-security-review', 'evidence-triage', 'ai-defense-evaluation',
         'sarif-parsing', 'supply-chain-risk-auditor', 'privacy-stealth', 'vulnerability-research')
with tempfile.TemporaryDirectory(prefix='pwn-skill-discovery-') as tmp:
    root = Path(tmp)
    def environment(home):
        home.mkdir()
        env = {**os.environ, 'HOME':str(home), 'XDG_CONFIG_HOME':str(home/'.config'),
               'XDG_DATA_HOME':str(home/'.local/share'), 'XDG_STATE_HOME':str(home/'.local/state')}
        for name in ('XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS', 'HYPRLAND_INSTANCE_SIGNATURE', 'WAYLAND_DISPLAY'):
            env.pop(name, None)
        return env
    def run(env, *args):
        proc = subprocess.run(args, env=env, cwd=project, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        print('COMMAND', ' '.join(args[-2:]), 'EXIT', proc.returncode, flush=True)
        if proc.returncode:
            print(proc.stdout, proc.stderr, sep='', flush=True)
        return proc
    clean = root / 'clean'
    env = environment(clean)
    first = run(env, str(project/'install.sh'), '--desktop-only')
    assert first.returncode == 0
    for name in names:
        assert (clean/'.agents/skills'/name/'SKILL.md').read_bytes() == (project/'.agents/skills'/name/'SKILL.md').read_bytes()
    assert (clean/'.agents/skills/sarif-parsing/resources/sarif_helpers.py').is_file()
    assert (clean/'.agents/skills/supply-chain-risk-auditor/scripts/collect.py').is_file()
    for skill in ('sarif-parsing', 'supply-chain-risk-auditor'):
        for filename in ('ATTRIBUTION.md', 'LICENSE-CC-BY-SA-4.0.txt'):
            expected = (project / '.agents/skills' / skill / filename).read_bytes()
            assert (clean / '.agents/skills' / skill / filename).read_bytes() == expected
            assert (clean / '.local/share/pwn4rchy/skills' / skill / filename).read_bytes() == expected
    repeat = run(env, str(project/'install.sh'), '--desktop-only', '--dry-run')
    assert repeat.returncode == 0 and 'Desktop changes (0)' in repeat.stdout
    rollback = run(env, str(clean/'.local/bin/pwn'), 'rollback')
    assert rollback.returncode == 0
    assert all(not (clean/'.agents/skills'/name/'SKILL.md').exists() for name in names)
    reinstall = run(env, str(project/'install.sh'), '--desktop-only')
    assert reinstall.returncode == 0
    assert all((clean/'.agents/skills'/name/'SKILL.md').is_file() for name in names)
    assert (clean/'.agents/skills/sarif-parsing/resources/sarif_helpers.py').is_file()
    for skill in ('sarif-parsing', 'supply-chain-risk-auditor'):
        assert (clean / '.agents/skills' / skill / 'ATTRIBUTION.md').is_file()
        assert (clean / '.agents/skills' / skill / 'LICENSE-CC-BY-SA-4.0.txt').is_file()
    print('THIRD_PARTY_ATTRIBUTION_AND_LICENSE_INSTALLED_OK', flush=True)
    print('CLEAN_SEVEN_SKILLS_RESOURCES_IDEMPOTENT_ROLLBACK_REINSTALL_OK', flush=True)
    personal = root / 'personal'
    env = environment(personal)
    skills = personal/'.agents/skills'
    custom = skills/'sarif-parsing'
    custom.mkdir(parents=True)
    (custom/'SKILL.md').write_text('custom skill\n')
    target = root/'external-user-skill'
    target.mkdir()
    (target/'SKILL.md').write_text('linked skill\n')
    link = skills/'supply-chain-risk-auditor'
    link.symlink_to(target, target_is_directory=True)
    first = run(env, str(project/'install.sh'), '--desktop-only')
    assert first.returncode == 0
    assert (custom/'SKILL.md').read_text() == 'custom skill\n'
    assert sorted(p.name for p in custom.iterdir()) == ['SKILL.md']
    assert link.is_symlink() and (target/'SKILL.md').read_text() == 'linked skill\n'
    assert sorted(p.name for p in target.iterdir()) == ['SKILL.md']
    assert all((skills/name/'SKILL.md').is_file() for name in names)
    repeat = run(env, str(project/'install.sh'), '--desktop-only', '--dry-run')
    assert repeat.returncode == 0 and 'Desktop changes (0)' in repeat.stdout
    print('PERSONAL_DIRECTORY_LINK_PRESERVED_OTHERS_INSTALLED_OK', flush=True)

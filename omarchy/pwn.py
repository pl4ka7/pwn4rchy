#!/usr/bin/env python3
"""Manage the Pwn4rchy workstation."""

import argparse
from contextlib import nullcontext
from getpass import getpass
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import textwrap
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from common import (AI_HOST, BIN, CATEGORIES, HERE, LAB_URL, PROFILES, PwnError, RUNTIME, SERVICES, SYSTEM_SERVICES,
                    STATE, TOOLS, atomic_write, install_packages, installed_packages, locked, logged, nvidia,
                    omarchy_check, package_plan, preflight_packages, probe, reject_root, run, select, tool_packages)
from desktop import BINDINGS, DISCOVERY_TOOLS, KEY, KEY_LINE, MENU, OMARCHY_CONFIG, SHELL, SKILLS, WIDGET, discovered_binaries, merge_menu, parse_menu
from transaction import FilePlan, read_file, rollback
from mcp_manager import manage as manage_mcp
from sample_analysis import inspect_file
from artex import manage as manage_artex, installed as artex_installed
from artex import preflight_install as preflight_artex_install
from artex import install_summary as artex_install_summary
from honeypot import CONFIG_FILE as HONEYPOT_CONFIG, init_config as honeypot_init, load_config as honeypot_config, serve as honeypot_serve
from selection import planned_selection, read_selection, record_selection
from signed_archive import verified_tree
import release_policy

DIRECT = build_opener(ProxyHandler({}))


def afl_check(_args):
    """Compile an isolated sample with default and native AFL++ instrumentation."""
    compiler = shutil.which('afl-cc', path='/usr/bin:/bin')
    if not compiler:
        raise PwnError('afl-cc is unavailable; install the AFL++ package first.')
    outcomes = []
    with tempfile.TemporaryDirectory(prefix='pwn-afl-check-') as name:
        root = Path(name)
        source = root / 'sample.c'
        source.write_text('int main(void) { return 0; }\n')
        for label, instrument in (('Default', None), ('Native', 'NATIVE')):
            output = root / label.lower()
            env = {'PATH': '/usr/bin:/bin', 'HOME': name, 'LC_ALL': 'C'}
            if instrument:
                env['AFL_LLVM_INSTRUMENT'] = instrument
            try:
                result = subprocess.run([compiler, str(source), '-o', str(output)], cwd=root, env=env,
                                        capture_output=True, text=True, errors='replace', timeout=30, check=False)
                ok = result.returncode == 0 and output.is_file()
                detail = (result.stderr or result.stdout)[-2000:].strip()
            except (OSError, subprocess.TimeoutExpired) as exc:
                ok, detail = False, str(exc)
            print(f'{label} instrumentation: {"compiled" if ok else "failed"}')
            if not ok and detail:
                print(detail)
            outcomes.append(ok)
    if not outcomes[0] and outcomes[1]:
        print('Native instrumentation compiled the sample; use AFL_LLVM_INSTRUMENT=NATIVE explicitly if appropriate.')
    print('Compilation only: target behavior and crash collection were not tested.')
    return 0 if outcomes[0] else 1


def skill_files_status(bundled, discovered):
    """Compare bundled regular files, never modifying a user's discovered skill."""
    if not (bundled / 'SKILL.md').is_file():
        return 'bundled missing'
    if not (discovered / 'SKILL.md').is_file():
        return 'not found'
    try:
        for source in sorted(bundled.rglob('*')):
            if '__pycache__' in source.parts or not source.is_file():
                continue
            relative = source.relative_to(bundled)
            target = discovered / relative
            # The skill root may itself be a user-owned link. Do not follow
            # links nested within it when comparing bundled resource files.
            if any((discovered / part).is_symlink() for part in
                   [*reversed(relative.parents[:-1]), relative]):
                return 'unverified link'
            if not target.is_file():
                return 'incomplete'
            if source.stat().st_size != target.stat().st_size or source.read_bytes() != target.read_bytes():
                return 'different'
    except OSError:
        return 'unreadable'
    return 'bundled files match'


def show_skills(args):
    rows = []
    for name in SKILLS:
        target = Path.home() / '.agents/skills' / name
        rows.append({'id': name, 'status': skill_files_status(RUNTIME / 'skills' / name, target),
                     'path': str(target)})
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['id']:27} {row['status']}")
        print('Compares bundled files only; extra files and agent discovery are not verified.')
    return 0


def show_profiles(args):
    profiles = []
    for key, profile in PROFILES.items():
        tools = select([key])
        packages = sorted({package for tool in tools.values() for package in tool_packages(tool)})
        profiles.append({'id': key, 'label': profile['label'], 'description': profile['description'],
                         'tools': list(tools), 'packages': packages})
    if args.json:
        print(json.dumps(profiles, indent=2))
    else:
        width = max(20, min(78, shutil.get_terminal_size((78, 24)).columns))
        for profile in profiles:
            print(textwrap.fill(f"{profile['id']} — {profile['description']}", width=width,
                                subsequent_indent='  ', break_long_words=False, break_on_hyphens=False))
            for label, values in (('Tools', profile['tools']), ('Arch packages', profile['packages'])):
                print(textwrap.fill(f"  {label}: " + ', '.join(values), width=width,
                                    subsequent_indent='    ', break_long_words=False, break_on_hyphens=False))
    return 0


def check_program(command):
    if not shutil.which(command):
        raise PwnError(f"Required command unavailable: {command}")


def tool_status(tool, installed):
    if tool.get("external") == "artex-managed":
        return "ready" if artex_installed() else "optional"
    present = tool["package"].split('/')[1] in installed
    dependencies = all(name.split('/')[1] in installed for name in tool_packages(tool))
    if (dependencies or tool.get("external")) and shutil.which(tool["command"]):
        return "installed" if tool.get("manual") and not tool.get("external") else "ready"
    if tool.get("external"):
        return "optional"
    if present:
        return "dependency missing" if not dependencies else "command missing"
    return "optional" if tool.get("manual") else "not installed"


def tool_ready(tool, installed):
    return tool_status(tool, installed) == "ready"


def show_tools(args):
    installed = installed_packages()
    rows = []
    for key, tool in TOOLS.items():
        package = tool["package"].split("/")[1]
        present = package in installed
        status = tool_status(tool, installed)
        legacy = tool.get("external") == "artex-managed" and artex_installed()
        if status in {"ready", "installed"} or args.catalog or present or legacy:
            rows.append({"id": key, "category": tool["category"], "label": tool["label"],
                         "package": tool["package"], "executable": tool["command"],
                         "status": status})
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['id']:19} {row['status']:16} {row['package']:26} {row['label']}")
    return 0


def show_binaries(args):
    """Inventory one catalog package without running its executables."""
    tool = TOOLS[args.tool]
    command = tool["command"]
    resolved = shutil.which(command)
    row = {"id": args.tool, "blocked": False,
           "command": command, "resolved": resolved,
           "package": None, "package_files_status": "not applicable",
           "command_in_package": None, "executables": [], "desktop_files": []}
    if not tool.get("external"):
        package = tool["package"].split("/", 1)[1]
        row["package"] = package
        if package not in installed_packages():
            row["package_files_status"] = "not installed"
        else:
            result = probe(["pacman", "-Qlq", "--", package])
            if result.returncode:
                raise PwnError(f"Cannot list files for {package}: {result.stderr.strip()}")
            paths = set(result.stdout.splitlines())
            row["package_files_status"] = "listed"
            row["command_in_package"] = bool(resolved and os.path.abspath(resolved) in paths)
            row["executables"] = sorted(path for path in paths if Path(path).parent == Path('/usr/bin')
                                        and os.path.isfile(path) and os.access(path, os.X_OK))
            row["desktop_files"] = sorted(path for path in paths if path.endswith('.desktop') and os.path.isfile(path))
    if args.json:
        print(json.dumps(row, indent=2))
    else:
        print(f"Tool: {args.tool}\nCommand: {command}\nResolved: {resolved or 'not found'}")
        if row['blocked']:
            print("Blocked: ARTEX is not approved.")
        print(f"Package: {row['package'] or 'external / not applicable'} ({row['package_files_status']})")
        if row['command_in_package'] is not None:
            print(f"Resolved path listed in package: {'yes' if row['command_in_package'] else 'no'}")
        for label, key in (("Executable files", "executables"), ("Desktop files", "desktop_files")):
            print(f"{label}: " + (', '.join(row[key]) or 'none found'))
        print("Inventory only: wrappers, interpreters, alternate paths and file integrity require separate review.")
    return 0


def sync_menu(args):
    """Regenerate the managed native menu without changing other desktop files."""
    omarchy_check()
    with nullcontext() if args.dry_run else locked():
        previous = read_file(MENU)
        source = previous[0].decode('utf-8') if previous[0] is not None else '{\n}\n'
        rendered = merge_menu(source, discovered_binaries()).encode('utf-8')
        plan = FilePlan()
        plan.add(MENU, rendered, prior=previous)
        if args.dry_run:
            print('Menu changes:', len(plan.changes))
            return 0
        plan.apply()
    if probe(['omarchy', 'menu', 'ping']).returncode == 0:
        return run(['omarchy', 'menu', 'refresh'])
    print('Quickshell IPC is unavailable; the menu will load at the next login.')
    return 0


def choose_path(label, value=None, *, directory=False):
    if value is None:
        if not sys.stdin.isatty():
            raise PwnError(f"Pass a path for {label.lower()}.")
        value = input(f"{label}: ").strip()
    if not value:
        raise PwnError("No path selected.")
    path = Path(value).expanduser().resolve(strict=True)
    if not (path.is_dir() if directory else path.is_file()):
        raise PwnError(f"Expected a {'directory' if directory else 'regular file'}: {path}")
    return str(path)


def show_tool_help(tool):
    """Display a local manual without probing or starting the selected tool."""
    page = tool.get("manual_page", Path(tool["command"]).name)
    if not shutil.which("man"):
        print("Manual viewer unavailable. Enter --help to request help from the tool.")
        return
    env = os.environ.copy()
    env.update({"MANPAGER": "cat", "PAGER": "cat", "MANWIDTH": "80"})
    try:
        with tempfile.TemporaryFile() as output:
            result = subprocess.run(["man", "--", page], stdin=subprocess.DEVNULL,
                                    stdout=output, stderr=subprocess.DEVNULL,
                                    timeout=5, env=env, check=False)
            output.seek(0)
            content = output.read(32769)
    except (OSError, subprocess.TimeoutExpired):
        print("Could not read the local manual. Enter --help to request help from the tool.")
        return
    if result.returncode or not content:
        print(f"No local manual for {page}. Enter --help to request help from the tool.")
        return
    print(f"Local manual: man {shlex.quote(page)}\n")
    print(content[:32768].decode("utf-8", errors="replace"), end="\n")
    if len(content) > 32768:
        print(f"[Manual truncated; run man {shlex.quote(page)} for the complete page.]")


def launch(args, override=None):
    tool = override if override is not None else TOOLS[args.tool]
    if tool.get("external") == "artex-managed":
        if args.input:
            raise PwnError("Use pwn artex for ARTEX management actions.")
        return manage_artex(argparse.Namespace(action="open"))
    if tool.get("manual") and not tool.get("external"):
        raise PwnError(f"Use pwn install {args.tool} for this package.")
    if not tool.get("external"):
        installed = installed_packages()
        missing = [name for name in tool_packages(tool) if name.split('/')[1] not in installed]
        if missing:
            raise PwnError(f"{args.tool} is missing packages: {', '.join(missing)}. Run pwn install {args.tool}.")
    command = tool["command"]
    check_program(command)
    if tool.get("gui"):
        return run(["uwsm-app", "--", command, *args.input])
    if tool.get("interactive_args"):
        prefix = tool.get("prefix_args", [])
        if args.input:
            return run([command, *prefix, *args.input])
        if not sys.stdin.isatty():
            raise PwnError("Provide tool arguments or launch from an interactive terminal.")
        show_tool_help(tool)
        print(f"{tool['label']} — enter arguments or a complete command.")
        print("Use 'sudo' for privileges; :help shows the local manual; :probe checks tool help; :run starts without arguments; :q exits.")
        while True:
            try:
                line = input(f"{shlex.join([command, *prefix])}> ").strip()
            except KeyboardInterrupt:
                print("\nCancelled input. Type :q to exit.")
                continue
            if not line:
                print("Enter arguments, :run, or :q to exit.")
                continue
            if line in {":q", ":quit"}:
                return 0
            if line == ":help":
                show_tool_help(tool)
                continue
            if line == ":probe":
                print("Probing --help and -h runs the tool; it may have side effects.", flush=True)
                run(["/usr/bin/bash", str(HERE / "tool-help.sh"), command, *prefix])
                continue
            try:
                values = shlex.split(line)
            except ValueError as exc:
                print(f"Invalid arguments: {exc}", file=sys.stderr)
                continue
            elevated = bool(values and values[0] == "sudo")
            if elevated:
                values.pop(0)
            explicit_command = bool(values and values[0] in {command, Path(command).name, *tool.get("aliases", [])})
            if explicit_command:
                values.pop(0)
            if values == [":run"] or (explicit_command and not values):
                values = []
            elif not values:
                print("Enter arguments, :run, or :q to exit.")
                continue
            if elevated:
                check_program("sudo")
            argv = (["sudo", "--"] if elevated else []) + [command, *prefix, *values]
            print("Running: " + shlex.join(argv), flush=True)
            try:
                code = run(argv)
                print(f"Exit status: {code}. Type :q to close, or enter another command.")
            except KeyboardInterrupt:
                print("\nCommand interrupted. Type :q to close, or enter another command.")
    handler = tool.get("handler")
    values = args.input
    if handler == "wavemon":
        if values:
            raise PwnError("This action takes no input.")
        check_program("script")
        # wavemon 0.9.7 sends SIGTERM to its process group on fatal errors.
        # A separate PTY keeps that group from including this launcher/shell.
        return run(["/usr/bin/script", "-qefc", shlex.join([command]), "/dev/null"])
    if handler is None:
        if values:
            raise PwnError("This action takes no input.")
        return run([command, *tool["args"]])
    if handler == "dns":
        if len(values) > 1:
            raise PwnError("Pass one DNS name.")
        name = values[0] if values else input("Public DNS name: ").strip()
        if not re.fullmatch(r"(?=.{1,253}\.?$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.?", name):
            raise PwnError("Enter a valid public DNS name such as example.org.")
        return run([command, "+time=4", "+tries=1", name.rstrip(".") + ".", "A"])
    if handler == "headers":
        if values:
            raise PwnError("This action uses the fixed loopback lab URL.")
        return run([command, "-q", "--noproxy", "*", "--max-time", "5", "-fsSI", LAB_URL])
    if handler == "ollama":
        if values:
            raise PwnError("Use pwn ai for model operations.")
        return ai(argparse.Namespace(action="list", model=None))
    if handler == "password-quality":
        if values or not sys.stdin.isatty():
            raise PwnError("Enter the passphrase at the hidden terminal prompt.")
        secret = getpass("Passphrase: ")
        return run([command], input=secret + "\n", text=True)
    if handler == "yara":
        if len(values) > 2:
            raise PwnError("Pass the rules file and sample file.")
        rules = choose_path("YARA source rules", values[0] if values else None)
        path = choose_path("Sample file", values[1] if len(values) == 2 else None)
        return run([command, rules, path])
    if len(values) > 1:
        raise PwnError("Pass a single path.")
    path = choose_path("Local path", values[0] if values else None, directory=handler == "trivy")
    arguments = {
        "pcap": ["-r", path],
        "tshark": ["-n", "-r", path, "-q", "-z", "io,phs"],
        "tcpdump": ["-nn", "-r", path, "-c", "100"],
        "bandit": ["-f", "screen", path],
        "checksec": ["file", path],
        "elf": ["-h", "-l", "-W", path],
        "gdb": ["-nx", "-nh", "-iex", "set auto-load off", "-batch", "-ex", "info files", "--se", path],
        "file": ["--", path],
        "binwalk": [path],
        "volatility": ["--offline", "-f", path, "windows.info"],
        "sha256": ["dgst", "-sha256", path],
        "trivy": ["config", "--skip-check-update", path],
    }
    if handler == "sarif":
        return run([str(HERE / "analysis-tool"), "sarif-summary", path])
    if handler == "pcap":
        return run(["uwsm-app", "--", command, *arguments[handler]])
    return run([command, *arguments[handler]])


def launch_extra(args):
    if (args.tool, args.binary) not in discovered_binaries((args.tool,)):
        raise PwnError("This package executable is no longer available; synchronize the menu.")
    base = TOOLS[args.tool]
    tool = {"package": base["package"], "category": base["category"],
            "label": args.binary, "command": "/usr/bin/" + args.binary,
            "interactive_args": True}
    return launch(args, override=tool)


def launch_extra_gui(args):
    entries = discovered_binaries((args.tool,))
    if ((args.tool, args.binary, args.desktop_id) not in entries and
            (args.tool, args.binary, args.desktop_id, 'desktop-only') not in entries):
        raise PwnError("This graphical package entry is no longer available; synchronize the menu.")
    check_program('gtk-launch')
    return run(['gtk-launch', args.desktop_id])


def sample(args):
    if args.action == "demo":
        if args.path:
            raise PwnError("The demo takes no file path.")
        check_program("yara")
        return run(["yara", str(HERE / "fixtures/synthetic-marker.yar"),
                    str(HERE / "fixtures/synthetic-marker.txt")])
    path = choose_path("File for static analysis", args.path)
    print(json.dumps(inspect_file(path), indent=2, ensure_ascii=True))
    return 0


def install(args):
    omarchy_check()
    want_artex = "artex" in args.items
    other_items = [item for item in args.items if item != "artex"]
    tools = select(other_items) if other_items else {}
    planned_selection(args.items, read_selection())
    if want_artex:
        preflight_artex_install(interactive=not args.dry_run)
    if args.dry_run:
        packages = package_plan(tools)
        preflight_packages(tools, packages)
        print("Packages pending:", ", ".join(packages) or "none")
        for key, tool in tools.items():
            if tool.get("external") == "strix-pipx":
                state = "already available" if shutil.which("strix") else "official 1.7.0 wheel via pipx"
                print(f"{key}: {state}")
            if tool.get("external") == "vibe-uv":
                state = "already available" if shutil.which("vibe") else "official 3.2.0 wheel via uv"
                print(f"{key}: {state}")
        if want_artex:
            print("artex: " + artex_install_summary())
        return 0
    with locked():
        planned_selection(args.items, read_selection())
        if tools:
            install_packages(tools, package_plan(tools))
            record_selection(other_items)
        if want_artex:
            manage_artex(argparse.Namespace(action="install"))
            record_selection(['artex'])
    return sync_menu(argparse.Namespace(dry_run=False))


def update(args):
    omarchy_check()
    if not args.apply:
        result = probe(["omarchy", "update", "available"])
        output = result.stdout.strip()
        # Omarchy 4.5 reports "up to date" with exit 1; other failures must not
        # be mistaken for that documented-by-source status (including timeout).
        if not ((result.returncode == 0 and output) or
                (result.returncode == 1 and output == "Omarchy is up to date" and not result.stderr.strip())):
            detail = result.stderr.strip() or output or f"exit status {result.returncode}"
            raise PwnError(f"Omarchy update availability could not be checked: {detail}")
        print(output)
        if result.stderr.strip():
            print(result.stderr.strip(), file=sys.stderr)
        print("This checks Omarchy availability; it does not verify all system packages.")
        return 0
    if not sys.stdin.isatty():
        raise PwnError("Run the interactive update from an Omarchy terminal.")
    with locked():
        logged("update", ["omarchy", "update"])
    return doctor(None)


def selections(args):
    items = read_selection()
    result = {'recorded': items is not None, 'items': items or []}
    if args.json:
        print(json.dumps(result, indent=2))
    elif items is None:
        print('No selection history. Select the desired profiles or tools again to record them.')
    else:
        print('Recorded selections: ' + (', '.join(items) or 'none'))
    return 0


def upgrade(args):
    """Reapply selections from a local source tree or explicitly verified archive."""
    skipped = getattr(args, 'skip_selection', None) or []
    allow_downgrade = getattr(args, 'allow_downgrade', False)
    if getattr(args, 'archive', None):
        if not all(getattr(args, key, None) for key in ('signature', 'keyring', 'fingerprint')):
            raise PwnError('Signed archive updates require --signature, --keyring and --fingerprint.')
        lock = nullcontext() if args.dry_run else release_policy.upgrade_lock()
        with lock:
            information = {}
            with verified_tree(args.archive, args.signature, args.keyring, args.fingerprint, information) as source:
                candidate = release_policy.manifest(source)
                release_policy.check(candidate, information['sha256'], allow_downgrade=allow_downgrade,
                                     reserve=not args.dry_run)
                return upgrade_source(source, args.dry_run, getattr(args, 'skip_unavailable', False), skipped)
    if allow_downgrade:
        raise PwnError('--allow-downgrade requires --archive.')
    if any(getattr(args, key, None) for key in ('signature', 'keyring', 'fingerprint')):
        raise PwnError('--signature, --keyring and --fingerprint require --archive.')
    return upgrade_source(Path(args.source).expanduser().resolve(strict=True), args.dry_run,
                          getattr(args, 'skip_unavailable', False), skipped)


def upgrade_source(source, dry_run, skip_unavailable=False, skip_selections=()):
    installer = source / 'install.sh'
    catalog = source / 'omarchy/catalog.json'
    if not source.is_dir() or not installer.is_file() or not os.access(installer, os.X_OK) or not catalog.is_file():
        raise PwnError('Source must be a Pwn4rchy tree with an executable install.sh and catalog.')
    try:
        data = json.loads(catalog.read_text())
        sections = [data[key] for key in ('categories', 'profiles', 'tools')]
        if not all(isinstance(section, dict) for section in sections):
            raise ValueError('catalog sections must be objects')
    except (OSError, ValueError, KeyError) as exc:
        raise PwnError(f'Cannot inspect the source catalog: {exc}') from exc
    items = read_selection()
    if items is None:
        print('No selection history: only desktop files will be considered; select profiles again to record them.')
        items = []
    unknown_skips = sorted(set(skip_selections) - set(items))
    if unknown_skips:
        raise PwnError('Cannot skip selections not present in the record: ' + ', '.join(unknown_skips))
    if skip_selections:
        skipped = set(skip_selections)
        print('Recorded selections explicitly skipped (preserved in history): ' + ', '.join(sorted(skipped)), flush=True)
        items = [item for item in items if item not in skipped]
        if not items:
            print('No available selections remain; only desktop files will be considered.', flush=True)
    allowed = {'all'} | set().union(*(set(section) for section in sections))
    unsupported = [item for item in items if item not in allowed]
    if unsupported:
        if not skip_unavailable:
            raise PwnError('Source cannot apply these recorded selections: ' + ', '.join(unsupported)
                           + '. Use --skip-unavailable to leave them unapplied without deleting the record.')
        print('Recorded selections skipped (preserved in history): ' + ', '.join(unsupported), flush=True)
        items = [item for item in items if item not in unsupported]
        if not items:
            print('No available selections remain; only desktop files will be considered.', flush=True)
    command = [str(installer), '--no-keybinding', '--no-bar']
    command += ['--custom', *items] if items else ['--desktop-only']
    if dry_run:
        command.append('--dry-run')
    print('Local update source:', source, flush=True)
    print('Running:', shlex.join(command), flush=True)
    return run(command)


def doctor(_args):
    omarchy_check()
    version = probe(["omarchy", "version"])
    print(f"Omarchy {version.stdout.strip() or 'version unavailable'}")
    errors = []
    try:
        menu = parse_menu(MENU.read_text())
        if "pwn4rchy" not in menu:
            errors.append("Native Pwn4rchy menu entry is missing.")
        else:
            print("Native menu extension parsed.")
    except (OSError, ValueError) as exc:
        errors.append(f"Menu: {exc}")
    if BINDINGS.is_file() and KEY_LINE in BINDINGS.read_text():
        print(f"Hyprland binding configured: {KEY}")
    else:
        print("Hyprland shortcut is unset.")
    if SHELL.is_file() and WIDGET in SHELL.read_text():
        print("Quickshell bar widget configured.")
    session = probe(["omarchy", "menu", "ping"])
    print("Quickshell: " + ("responding" if session.returncode == 0 else "IPC unavailable"))
    hypr = probe(["hyprctl", "-j", "configerrors"])
    if hypr.returncode == 0:
        if hypr.stdout.strip() not in {"", "[]", '[\n\t""\n]'}:
            errors.append(f"Hyprland errors: {hypr.stdout.strip()}")
        else:
            print("Hyprland: no configuration errors")
    else:
        print("Hyprland: IPC unavailable")
    packages = installed_packages()
    ready = sum(tool_ready(tool, packages) for tool in TOOLS.values())
    broken = [key for key, tool in TOOLS.items()
              if not tool.get("external") and tool["package"].split("/")[1] in packages and not shutil.which(tool["command"])]
    if broken:
        errors.append(f"Installed packages with missing executables: {', '.join(broken)}")
    incomplete = [key for key, tool in TOOLS.items() if not tool.get('external')
                  and tool['package'].split('/')[1] in packages
                  and any(name.split('/')[1] not in packages for name in tool.get('requires_packages', []))]
    if incomplete:
        errors.append(f"Installed tools with missing supporting packages: {', '.join(incomplete)}")
    cuda, gpu = nvidia()
    print(f"Catalog: {ready} ready / {len(TOOLS)} total")
    installed_only = sum(tool_status(tool, packages) == "installed" for tool in TOOLS.values())
    if installed_only:
        print(f"Install-only components: {installed_only} installed (use their dedicated controls)")
    print(f"NVIDIA: {gpu}")
    if cuda:
        print("Driver CUDA API capability " + ".".join(map(str, cuda)))
    nvcc = shutil.which("nvcc")
    if not nvcc and os.access("/opt/cuda/bin/nvcc", os.X_OK):
        nvcc = "/opt/cuda/bin/nvcc"
    toolkit = probe([nvcc, "--version"]) if nvcc else None
    if toolkit and toolkit.returncode == 0:
        print("CUDA toolkit: " + next((line.strip() for line in toolkit.stdout.splitlines()
                                       if "release" in line), "version unavailable") + f" ({nvcc})")
    else:
        print("CUDA toolkit: nvcc unavailable (not required for every GPU workload)")
    print("NVIDIA device nodes: " + (", ".join(str(p) for p in sorted(Path('/dev').glob('nvidia[0-9]*'))) or "none"))
    print("Vulkan diagnostic: " + ("vulkaninfo available; run it in the graphical session" if shutil.which("vulkaninfo") else "vulkaninfo unavailable"))
    print(f"Logs and installation history: {STATE}")
    for error in errors:
        print(error, file=sys.stderr)
    return int(bool(errors))


def service_status(name):
    result = probe(["systemctl", "--user", "is-active", SERVICES[name]])
    state = result.stdout.strip() or (result.stderr.strip() or "unavailable")
    print(f"{name}: {state}")


def service_action(name, action):
    if action == "status":
        service_status(name)
        return 0
    if action == "start" and name == "ollama":
        check_program("ollama")
        if endpoint(AI_HOST, "/api/version"):
            result = probe(["systemctl", "--user", "is-active", SERVICES[name]])
            if result.returncode:
                raise PwnError(f"Ollama already responds on {AI_HOST}. Keep using the existing service.")
    if action == "start":
        if run(["systemctl", "--user", "daemon-reload"]):
            return 1
    return run(["systemctl", "--user", action, SERVICES[name]])


def system_service(args):
    label, package, unit = SYSTEM_SERVICES[args.name]
    if package not in installed_packages():
        raise PwnError(f'{label} requires the installed package {package}.')
    result = probe(['/usr/bin/systemctl', 'show', '--property=LoadState', '--value', unit])
    if result.returncode or result.stdout.strip() != 'loaded':
        detail = result.stderr.strip() or result.stdout.strip() or f'exit status {result.returncode}'
        raise PwnError(f'System unit unavailable: {unit} ({detail}).')
    if args.action == 'status':
        return run(['/usr/bin/systemctl', 'status', '--no-pager', unit])
    if not sys.stdin.isatty():
        raise PwnError('System service changes require an interactive terminal.')
    if args.action in {'start', 'restart'}:
        print(f'{args.action.title()} {label} ({unit}) may expose a network service.')
        if input(f'Type {args.action} to continue: ').strip() != args.action:
            print('Cancelled.')
            return 0
    check_program('sudo')
    return run(['/usr/bin/sudo', '--', '/usr/bin/systemctl', args.action, unit])


def services(args):
    if args.action == "status" and args.name is None:
        for name in SERVICES:
            service_status(name)
        return 0
    if args.name is None:
        raise PwnError("Specify a service: lab, ollama, honeypot or desktop.")
    if args.name == "lab" and args.action == "start":
        return start_lab()
    if args.name == "ollama" and args.action == "start":
        return start_ollama()
    if args.name == "desktop" and args.action == "start":
        return remote(argparse.Namespace(action="start"))
    return service_action(args.name, args.action)


def endpoint(host, path):
    try:
        with DIRECT.open(f"http://{host}{path}", timeout=1.5) as response:
            return json.loads(response.read(4096))
    except (OSError, ValueError, URLError):
        return {}


def wait_for(check, service):
    from time import monotonic, sleep
    deadline = monotonic() + 8
    while monotonic() < deadline:
        if check():
            return 0
        sleep(0.25)
    raise PwnError(f"{service} did not respond. Use pwn {service} logs for the service journal.")


def start_ollama():
    code = service_action("ollama", "start")
    if code:
        return code
    return wait_for(lambda: bool(endpoint(AI_HOST, "/api/version").get("version")), "ai")


def ai(args):
    if args.action in {"start", "stop", "status", "logs", "install", "cuda"} and args.model is not None:
        raise PwnError(f"pwn ai {args.action} takes no model name.")
    if args.action == "models-dir":
        envfile = Path.home() / ".config/pwn4rchy/ollama.env"
        marker = "# Managed by Pwn4rchy\n"
        if args.model is None:
            if envfile.is_symlink():
                raise PwnError(f"Refusing symlink: {envfile}")
            print(envfile.read_text().strip() if envfile.exists() else "Ollama uses its default model directory.")
            return 0
        path = Path(args.model).expanduser().resolve(strict=True)
        if not path.is_dir() or any(c in str(path) for c in "\n\r"):
            raise PwnError("Model storage must be an existing directory without newline characters.")
        if envfile.is_symlink() or (envfile.exists() and not envfile.read_text().startswith(marker)):
            raise PwnError(f"Refusing to overwrite an unmanaged configuration: {envfile}")
        escaped = str(path).replace("\\", "\\\\").replace('"', '\\"')
        with locked():
            atomic_write(envfile, (marker + f'OLLAMA_MODELS="{escaped}"\n').encode(), 0o600)
        print(f"Model storage configured: {path}. Restart the Pwn4rchy Ollama service to apply it.")
        return 0
    if args.action == "status":
        service_status("ollama")
        version = endpoint(AI_HOST, "/api/version").get("version")
        print(f"Ollama API {AI_HOST}: {version or 'unavailable'}")
        cuda, gpu = nvidia()
        print(f"NVIDIA: {gpu}")
        if cuda:
            print("Driver CUDA API capability " + ".".join(map(str, cuda)))
        if version and shutil.which("ollama"):
            return run(["ollama", "ps"], env={**os.environ, "OLLAMA_HOST": AI_HOST})
        return 0
    if args.action == "start":
        return start_ollama()
    if args.action == "stop":
        return service_action("ollama", "stop")
    if args.action == "logs":
        return service_logs("ollama")
    if args.action in {"install", "cuda"}:
        return install(argparse.Namespace(items=["ollama" if args.action == "install" else "ollama-cuda"],
                                          dry_run=False))
    if args.action == "list" and args.model is not None:
        raise PwnError("pwn ai list takes no model name.")
    if args.action in {"pull", "run"} and not args.model:
        raise PwnError(f"Pass a model name to pwn ai {args.action}.")
    if args.model and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,180}", args.model):
        raise PwnError("Invalid Ollama model name.")
    check_program("ollama")
    if not endpoint(AI_HOST, "/api/version").get("version"):
        raise PwnError("The loopback Ollama API is unavailable. Run pwn ai start.")
    command = ["ollama", args.action]
    if args.model:
        command.append(args.model)
    env = {**os.environ, "OLLAMA_HOST": AI_HOST}
    if args.action == "run":
        local = probe(["ollama", "show", args.model], env=env)
        if local.returncode:
            raise PwnError("Model is unavailable locally. Use pwn ai pull to download it explicitly.")
    return run(command, env=env)


class LabHandler(BaseHTTPRequestHandler):
    # Every response is synthetic. No forms, filesystem reads or command execution.
    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)

    def respond(self, body):
        self.connection.settimeout(3)
        if self.path == "/health":
            response = b'{"service":"pwn4rchy-lab","status":"ready"}\n'
            content = "application/json"
            status = 200
        elif self.path == "/":
            response = (
                b"<!doctype html><html lang='en'><meta charset='utf-8'>"
                b"<title>Pwn4rchy HTTP lab</title><h1>Pwn4rchy HTTP lab</h1>"
                b"<p>Inspect the response headers, request /health, then compare the local request log.</p>"
                b"<a href='/health'>Health endpoint</a></html>"
            )
            content = "text/html; charset=utf-8"
            status = 200
        else:
            response, content, status = b"Unknown lab route\n", "text/plain", 404
        self.send_response(status)
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(response)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        if body:
            self.wfile.write(response)

    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def log_request(self, code="-", size="-"):
        route = self.path if self.path in {"/", "/health"} else "(other)"
        method = self.command if self.command in {"HEAD", "GET"} else "(other)"
        print(f"{self.client_address[0]} {method} {route} {code}", flush=True)

    def log_message(self, _format, *_args):
        # Malformed requests may contain attacker-controlled data. Omit it.
        print("Malformed lab HTTP request", flush=True)


def lab_ready():
    return endpoint("127.0.0.1:8765", "/health").get("service") == "pwn4rchy-lab"


def start_lab():
    code = service_action("lab", "start")
    if code:
        return code
    return wait_for(lab_ready, "lab")


def service_logs(name):
    return run(["journalctl", "--user", "--unit", SERVICES[name], "-n", "50", "--no-pager"])


def lab(args):
    if args.action == "serve":
        with HTTPServer(("127.0.0.1", 8765), LabHandler) as server:
            print(f"Pwn4rchy HTTP lab at {LAB_URL}", flush=True)
            server.serve_forever()
        return 0
    if args.action == "start":
        return start_lab()
    if args.action == "stop":
        return service_action("lab", "stop")
    if args.action == "logs":
        return service_logs("lab")
    if args.action == "open":
        if not lab_ready():
            raise PwnError("The HTTP lab is unavailable. Run pwn lab start.")
        return run(["xdg-open", LAB_URL])
    service_status("lab")
    print(f"HTTP fixture: {LAB_URL} ({'ready' if lab_ready() else 'not responding'})")
    return 0


def file_server(args):
    directory = choose_path('Directory to serve', args.directory, directory=True)
    try:
        address = ipaddress.ip_address(args.bind)
    except ValueError as exc:
        raise PwnError('Bind address must be an IPv4 or IPv6 address.') from exc
    if not 1 <= args.port <= 65535:
        raise PwnError('Port must be between 1 and 65535.')
    if not address.is_loopback:
        if not sys.stdin.isatty():
            raise PwnError('Network exposure requires an interactive terminal.')
        print(f'Serving {directory} on {address}:{args.port} exposes files to the network.')
        print('The server has no authentication and follows symbolic links, which may expose files outside this directory.')
        if input('Type serve to continue: ').strip() != 'serve':
            print('Cancelled.')
            return 0
    print(f'Serving {directory} on {address}:{args.port}; Ctrl+C stops the server.', flush=True)
    return run(['/usr/bin/bash', str(HERE / 'file-server.sh'), directory, str(args.port), str(address)])


def listener(args):
    value = args.port
    if value is None:
        if not sys.stdin.isatty():
            raise PwnError('Provide a port or launch from an interactive terminal.')
        value = input('Listen port: ').strip()
    if not str(value).isascii() or not str(value).isdigit() or not 1 <= int(value) <= 65535:
        raise PwnError('Port must be between 1 and 65535.')
    try:
        address = ipaddress.ip_address(args.bind)
    except ValueError as exc:
        raise PwnError('Bind address must be an IPv4 or IPv6 address.') from exc
    if not address.is_loopback:
        if not sys.stdin.isatty():
            raise PwnError('Network exposure requires an interactive terminal.')
        print(f'Listening on {address}:{value} accepts network connections.')
        if input('Type listen to continue: ').strip() != 'listen':
            print('Cancelled.')
            return 0
    check_program('ncat')
    print(f'Listening on {address}:{value}; Ctrl+C stops the listener.', flush=True)
    return run(['/usr/bin/bash', str(HERE / 'listener.sh'), str(value), str(address)])


def inspect_proxy_ca(args):
    """Inspect an explicitly chosen local certificate without changing trust."""
    path = Path(choose_path('Certificate file', args.path))
    with path.open('rb') as stream:
        raw = stream.read(1024 * 1024 + 1)
    if not raw or len(raw) > 1024 * 1024:
        raise PwnError('Certificate must be nonempty and at most 1 MiB.')
    if raw.count(b'-----BEGIN CERTIFICATE-----') > 1:
        raise PwnError('Choose a single certificate, not a certificate bundle.')
    check_program('openssl')

    def openssl(arguments, data):
        try:
            return subprocess.run(['/usr/bin/openssl', 'x509', *arguments], input=data,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  timeout=10, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise PwnError(f'Could not inspect certificate: {exc}') from exc

    der = None
    for form in ('PEM', 'DER'):
        converted = openssl(['-inform', form, '-outform', 'DER'], raw)
        if converted.returncode == 0 and converted.stdout:
            der = converted.stdout
            break
    if der is None:
        raise PwnError('File is not a readable PEM or DER certificate.')
    detail = openssl(['-inform', 'DER', '-noout', '-subject', '-issuer', '-dates'], der)
    if detail.returncode:
        raise PwnError('Could not read certificate details.')
    text = detail.stdout.decode('utf-8', errors='replace')
    lines = text.splitlines()
    fields = {key: next((line[len(key) + 1:] for line in lines if line.startswith(key + '=')), None)
              for key in ('subject', 'issuer', 'notBefore', 'notAfter')}
    extension = openssl(['-inform', 'DER', '-noout', '-ext', 'basicConstraints'], der)
    constraint = extension.stdout.decode('utf-8', errors='replace') if extension.returncode == 0 else ''
    fields.update({'sha256': hashlib.sha256(der).hexdigest(),
                   'ca_marked': bool(re.search(r'\bCA\s*:\s*TRUE\b', constraint, re.I))})
    print(json.dumps(fields, indent=2, ensure_ascii=True))
    print('Inspection only; system trust was not changed.')
    return 0


def honeypot(args):
    if args.action == "init":
        honeypot_init()
        return 0
    if args.action == "config":
        print(f"Configuration: {HONEYPOT_CONFIG}")
        print(json.dumps(honeypot_config(), indent=2))
        return 0
    if args.action == "check":
        config = honeypot_config()
        scope = "loopback" if config["bind_address"].startswith("127.") else "non-loopback"
        print(f"Configuration valid: {config['bind_address']}:{config['port']} ({scope}).")
        return 0
    if args.action == "serve":
        honeypot_serve()
        return 0
    if args.action == "logs":
        return service_logs("honeypot")
    if args.action == "start":
        honeypot_config()
    return service_action("honeypot", args.action)


def remote_socket_path():
    raw = os.environ.get('XDG_RUNTIME_DIR', '')
    if not raw or not Path(raw).is_absolute():
        raise PwnError('XDG_RUNTIME_DIR must name the private user runtime directory.')
    directory = Path(raw)
    try:
        info = directory.lstat()
    except OSError as exc:
        raise PwnError('Cannot inspect the user runtime directory.') from exc
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise PwnError('The user runtime directory must be owned by this user and inaccessible to other users.')
    return directory / 'pwn4rchy-remote' / 'vnc.sock'


def remote_socket_ready(path):
    try:
        parent = path.parent.lstat()
        if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or stat.S_IMODE(parent.st_mode) & 0o077:
            return False
        info = path.lstat()
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            return False
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(0.25)
            conn.connect(str(path))
        return True
    except OSError:
        return False


def remote(args):
    if args.action == "status":
        ssh = probe(["systemctl", "is-active", "sshd.service"])
        pwn_ssh = probe(["systemctl", "is-active", "pwn4rchy-sshd.service"])
        vpn = probe(["systemctl", "is-active", "tailscaled.service"])
        print(f"SSH server: {ssh.stdout.strip() or 'unknown'}")
        print(f"Pwn4rchy Tailscale SSH: {pwn_ssh.stdout.strip() or 'unknown'}")
        print(f"Tailscale service: {vpn.stdout.strip() or 'unknown'}")
        service_status("desktop")
        print(f"Expected desktop socket: {remote_socket_path()}; use an authenticated SSH tunnel.")
        print("If the service was active during an upgrade, stop and start it to load the new transport.")
        return 0
    if args.action == "install":
        return install(argparse.Namespace(items=["wayvnc"], dry_run=False))
    if args.action == "start":
        check_program("wayvnc")
        path = remote_socket_path()
        env = probe(["systemctl", "--user", "show-environment"])
        if env.returncode or not any(line.startswith("WAYLAND_DISPLAY=") and line.split("=", 1)[1] for line in env.stdout.splitlines()):
            raise PwnError("The user service manager has no active Wayland display.")
        if probe(["systemctl", "--user", "is-active", SERVICES["desktop"]]).returncode == 0:
            if remote_socket_ready(path):
                print(f"Remote desktop service is already active at {path}.")
                return 0
            raise PwnError('Remote desktop is already active without the expected socket; stop and restart it after reviewing the service.')
        if os.path.lexists(path.parent):
            raise PwnError(f'Remote desktop runtime path already exists; preserved for review: {path.parent}')
        print("Use an authenticated SSH tunnel for remote access.", flush=True)
        code = service_action("desktop", "start")
        if code:
            return code
        from time import monotonic, sleep
        deadline = monotonic() + 5
        while monotonic() < deadline:
            if probe(["systemctl", "--user", "is-active", SERVICES["desktop"]]).returncode:
                raise PwnError("Remote desktop failed; inspect journalctl --user -u pwn4rchy-remote-desktop.service.")
            if remote_socket_ready(path):
                print(f"Remote desktop is listening on user socket {path}.")
                return 0
            sleep(0.1)
        raise PwnError("Remote desktop did not become ready; inspect its user journal.")
    return service_action("desktop", args.action)


def theme(args):
    if args.action == "set":
        if not args.name or args.name.startswith("-"):
            raise PwnError("Specify a theme name. Run pwn theme list.")
        # Omarchy 4.5 generates a keyboard color when this file is missing.
        # Preserve user files, but do not apply Pwn4rchy through this command
        # unless its explicit no-color marker is a regular, empty file.
        slug = re.sub(r"<[^>]+>", "", args.name).lower().replace(" ", "-")
        if slug == "pwn4rchy":
            theme_dir = OMARCHY_CONFIG / "themes/pwn4rchy"
            marker = theme_dir / "keyboard.rgb"
            if theme_dir.is_symlink() or marker.is_symlink() or not marker.is_file():
                raise PwnError("Pwn4rchy keyboard.rgb is missing or not a regular file; theme not applied.")
            if marker.read_bytes().strip():
                raise PwnError("Pwn4rchy keyboard.rgb contains a personal value; theme not applied or modified.")
        return run(["omarchy", "theme", "set", args.name])
    if args.name:
        raise PwnError(f"pwn theme {args.action} takes no theme name.")
    return run(["omarchy", "theme", args.action])


def boot(args):
    command = ["/usr/bin/python3", "-I", str(HERE / "boot/install-theme.py"), args.action]
    if args.action == "check":
        return run(command)
    if args.action == "apply" and not args.confirm:
        raise PwnError("Review pwn boot check and the recovery instructions, then run pwn boot apply --confirm.")
    if not sys.stdin.isatty():
        raise PwnError("Boot changes require a terminal for sudo.")
    with locked():
        logged("boot", ["/usr/bin/sudo", "--", *command])
    return 0


def login(args):
    command = ["/usr/bin/python3", "-I", str(HERE / "sddm/install-theme.py"), args.action]
    if args.action == "check":
        return run(command)
    if not sys.stdin.isatty():
        raise PwnError("SDDM changes require a terminal for sudo.")
    with locked():
        logged("login", ["/usr/bin/sudo", "--", *command])
    return 0


def do_rollback(_args):
    if probe(["systemctl", "--user", "show-environment"]).returncode == 0:
        for unit in SERVICES.values():
            if probe(["systemctl", "--user", "is-active", unit]).returncode == 0:
                raise PwnError("Stop active Pwn4rchy user services before rolling back.")
    with locked():
        rollback()
    return 0


def artex_command(args):
    if args.action in {"install", "start", "stop", "backup"}:
        with locked():
            return manage_artex(args)
    return manage_artex(args)


def parser():
    root = argparse.ArgumentParser(description=__doc__)
    commands = root.add_subparsers(dest="command", required=True)
    spec = {
        "tools": (show_tools, "show installed tools and the optional catalog"),
        "afl-check": (afl_check, "check local AFL++ compiler instrumentation"),
        "binaries": (show_binaries, "inspect package executables and the resolved command"),
        "menu-sync": (sync_menu, "regenerate the managed native menu"),
        "skills": (show_skills, "compare discovered skill files with the bundled copies"),
        "profiles": (show_profiles, "show curated profile contents and packages"),
        "selections": (selections, "show recorded tool and profile selections"),
        "upgrade": (upgrade, "reapply selections from a local Pwn4rchy source tree"),
        "install": (install, "install selected tools and categories"),
        "update": (update, "check for updates or invoke the interactive Omarchy updater"),
        "doctor": (doctor, "check workstation integration"),
        "launch": (launch, "run a catalog tool's local workflow"),
        "launch-extra": (launch_extra, "run a discovered package executable"),
        "launch-extra-gui": (launch_extra_gui, "open a discovered graphical package entry"),
        "ai": (ai, "manage local Ollama and models"),
        "mcp": (manage_mcp, "manage explicitly trusted local MCP stdio servers"),
        "artex": (artex_command, "manage optional local ARTEX fork"),
        "sample": (sample, "statically inspect a local sample or run the harmless YARA demo"),
        "lab": (lab, "manage the loopback HTTP training fixture"),
        "file-server": (file_server, "serve a selected directory in the foreground"),
        "listener": (listener, "open an interactive foreground Ncat listener"),
        "proxy-ca": (inspect_proxy_ca, "inspect a local proxy CA without modifying trust"),
        "honeypot": (honeypot, "manage the configurable HTTP honeypot"),
        "remote": (remote, "manage optional loopback Wayland remote desktop"),
        "services": (services, "check or control Pwn4rchy user services"),
        "system-service": (system_service, "inspect or control an existing system service"),
        "theme": (theme, "list, show or set Omarchy desktop themes"),
        "boot": (boot, "check, install or roll back the optional Plymouth theme"),
        "login": (login, "check, install or roll back the optional SDDM login theme"),
        "rollback": (do_rollback, "restore the most recent desktop file transaction"),
    }
    items = {key: commands.add_parser(key, help=help_text) for key, (_, help_text) in spec.items()}
    for key, (handler, _) in spec.items():
        items[key].set_defaults(handler=handler)
    items["tools"].add_argument("--catalog", action="store_true")
    items["tools"].add_argument("--json", action="store_true")
    items["binaries"].add_argument("tool", choices=TOOLS)
    items["binaries"].add_argument("--json", action="store_true")
    items["menu-sync"].add_argument("--dry-run", action="store_true")
    items["skills"].add_argument("--json", action="store_true")
    items["profiles"].add_argument("--json", action="store_true")
    items["selections"].add_argument("--json", action="store_true")
    upgrade_input = items["upgrade"].add_mutually_exclusive_group(required=True)
    upgrade_input.add_argument("--source", help="local Pwn4rchy source tree")
    upgrade_input.add_argument("--archive", help="local signed Pwn4rchy archive")
    items["upgrade"].add_argument("--signature", help="detached signature for --archive")
    items["upgrade"].add_argument("--keyring", help="keyring containing the independently trusted key")
    items["upgrade"].add_argument("--fingerprint", help="full independently trusted key fingerprint")
    items["upgrade"].add_argument("--allow-downgrade", action="store_true",
                                  help="explicitly allow an older, conflicting or unversioned signed archive for recovery")
    items["upgrade"].add_argument("--skip-unavailable", action="store_true",
                                  help="skip unavailable recorded selections, preserving history")
    items["upgrade"].add_argument("--skip-selection", action="append", metavar="ID",
                                  help="skip a recorded selection for this upgrade (repeatable; history preserved)")
    items["upgrade"].add_argument("--dry-run", action="store_true")
    items["install"].add_argument("items", nargs="+", metavar="TOOL_OR_CATEGORY")
    items["install"].add_argument("--dry-run", action="store_true")
    items["update"].add_argument("--apply", action="store_true")
    items["launch"].add_argument("tool", choices=TOOLS)
    items["launch"].add_argument("input", nargs="*")
    items["launch-extra"].add_argument("tool", choices=DISCOVERY_TOOLS)
    items["launch-extra"].add_argument("binary")
    items["launch-extra"].add_argument("input", nargs="*")
    items["launch-extra-gui"].add_argument("tool", choices=DISCOVERY_TOOLS)
    items["launch-extra-gui"].add_argument("binary")
    items["launch-extra-gui"].add_argument("desktop_id")
    items["ai"].add_argument("action", nargs="?", default="status",
                             choices=["status", "install", "cuda", "start", "stop", "logs", "list", "pull", "run", "models-dir"])
    items["ai"].add_argument("model", nargs="?")
    items["artex"].add_argument("action", nargs="?", default="status", choices=["install", "status", "start", "stop", "logs", "open", "backup"])
    items["artex"].add_argument("destination", nargs="?", help="new archive path for backup")
    items["mcp"].add_argument("action", choices=["list", "add", "remove", "run"])
    items["mcp"].add_argument("name", nargs="?")
    items["mcp"].add_argument("server_command", nargs=argparse.REMAINDER)
    items["sample"].add_argument("action", choices=["inspect", "demo"])
    items["sample"].add_argument("path", nargs="?")
    items["lab"].add_argument("action", nargs="?", default="status",
                              choices=["status", "start", "stop", "open", "logs", "serve"])
    items["file-server"].add_argument("directory", nargs="?")
    items["file-server"].add_argument("--bind", default='127.0.0.1')
    items["file-server"].add_argument("--port", type=int, default=8000)
    items["listener"].add_argument("port", nargs='?')
    items["listener"].add_argument("--bind", default='127.0.0.1')
    items["proxy-ca"].add_argument("path", nargs='?')
    items["honeypot"].add_argument("action", choices=["init", "config", "check", "start", "stop", "status", "logs", "serve"])
    items["remote"].add_argument("action", nargs="?", default="status", choices=["status", "install", "start", "stop"])
    items["services"].add_argument("action", nargs="?", default="status", choices=["status", "start", "stop"])
    items["services"].add_argument("name", nargs="?", choices=SERVICES)
    items["system-service"].add_argument("action", choices=['status', 'start', 'stop', 'restart'])
    items["system-service"].add_argument("name", choices=SYSTEM_SERVICES)
    items["theme"].add_argument("action", nargs="?", default="current", choices=["list", "current", "set"])
    items["theme"].add_argument("name", nargs="?")
    items["boot"].add_argument("action", nargs="?", default="check", choices=["check", "apply", "rollback"])
    items["boot"].add_argument("--confirm", action="store_true")
    items["login"].add_argument("action", nargs="?", default="check", choices=["check", "apply", "rollback"])
    return root


def main(argv):
    hold = bool(argv and argv[0] == "terminal")
    if hold:
        argv = argv[1:]
    try:
        reject_root()
        if argv == ["completion-ids"]:
            print("\n".join(["all", *CATEGORIES, *PROFILES, *TOOLS]))
            return 0
        args = parser().parse_args(argv)
        return args.handler(args)
    except (PwnError, OSError, ValueError, EOFError) as exc:
        print(f"pwn: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    finally:
        if hold and sys.stdin.isatty():
            try:
                input("\nPress Enter to close.")
            except (EOFError, KeyboardInterrupt):
                pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

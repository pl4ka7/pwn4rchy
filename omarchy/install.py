"""Provision Pwn4rchy on an existing Omarchy desktop."""

import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from artex import manage as manage_artex
from artex import preflight_install as preflight_artex_install
from artex import install_summary as artex_install_summary
from common import (BIN, CONFIG, DATA, HERE, HOME, PwnError, RUNTIME, STATE, install_packages,
                    locked, omarchy_check, package_plan, preflight_packages, probe, reject_root, select)
from desktop import MENU, SKILLS, desktop_plan, discovered_binaries, merge_menu
from transaction import FilePlan, journals, read_file, restore
from honeypot import CONFIG_FILE as HONEYPOT_CONFIG, DEFAULT as HONEYPOT_DEFAULT
from common import json_bytes
from selection import planned_selection, read_selection, record_selection

PROJECT = HERE.parent


def tree(plan, source, destination):
    for file in sorted(source.rglob("*")):
        if file.is_file() and "__pycache__" not in file.parts:
            plan.add(destination / file.relative_to(source), file.read_bytes())


def empty_skill_destination(path):
    """Allow reinstall after rollback leaves empty directories, never follow links."""
    if path.is_symlink():
        return False
    if not path.exists():
        return True
    if not path.is_dir():
        return False
    return all(not child.is_symlink() and child.is_dir() and empty_skill_destination(child)
               for child in path.iterdir())


def build_plan(args):
    plan = FilePlan()
    launcher = f"#!/bin/bash\n# Pwn4rchy launcher\nexec /usr/bin/python3 -B {shlex.quote(str(RUNTIME / 'pwn.py'))} \"$@\"\n"
    previous = read_file(BIN)
    if previous[0] is not None and b"# Pwn4rchy launcher\n" not in previous[0]:
        raise PwnError(f"An existing program already owns {BIN}.")
    # Make the launcher available last, after all its dependencies.
    for filename in ("pwn.py", "common.py", "desktop.py", "transaction.py", "selection.py", "signed_archive.py", "release_policy.py", "mcp_manager.py", "sample_analysis.py", "honeypot.py", "artex.py", "baarai.py", "catalog.json", "analysis-tool", "file-server.sh", "listener.sh", "tool-help.sh"):
        plan.add(RUNTIME / filename, (HERE / filename).read_bytes(),
                 mode=0o755 if filename == "analysis-tool" else None)
    tree(plan, PROJECT / "licenses", RUNTIME / "licenses")
    plan.add(RUNTIME / "LICENSE", (PROJECT / "LICENSE").read_bytes())
    plan.add(RUNTIME / "docs/ASSET-PROVENANCE.md", (PROJECT / "docs/ASSET-PROVENANCE.md").read_bytes())
    tree(plan, HERE / "fixtures", RUNTIME / "fixtures")
    tree(plan, PROJECT / "boot/pwn4rchy", RUNTIME / "boot/pwn4rchy")
    tree(plan, PROJECT / "desktop/sddm", RUNTIME / "sddm")
    plan.add(RUNTIME / "boot/install-theme.py", (PROJECT / "boot/install-theme.py").read_bytes())
    for manifest in ("legacy-pwn4rchy-v1.json", "legacy-pwn4rchy-v2.json", "legacy-pwn4rchy-v3.json"):
        plan.add(RUNTIME / "boot" / manifest, (PROJECT / "boot" / manifest).read_bytes())
    plan.add(RUNTIME / "README.md", (PROJECT / "README.md").read_bytes())
    for key in SKILLS:
        # Install the whole skill, not just SKILL.md: several skills resolve
        # scripts, references or fixtures relative to their own directory.
        source = PROJECT / ".agents/skills" / key
        if not (source / "SKILL.md").is_file():
            raise PwnError(f"Skill entry point missing: {source / 'SKILL.md'}")
        tree(plan, source, RUNTIME / "skills" / key)
        if key not in {"privacy-stealth", "vulnerability-research"}:
            target = HOME / ".agents/skills" / key
            # Do not merge into existing files or links. Rollback may leave a
            # tree of empty directories, which can be populated again.
            if empty_skill_destination(target):
                tree(plan, source, target)
            else:
                print(f"Existing skill preserved: {target}", file=sys.stderr)
                if key == "supply-chain-risk-auditor":
                    print("Review the preserved supply-chain skill's offline behavior before use; it may differ from the bundled version.",
                          file=sys.stderr)
    for key in ("privacy-stealth", "vulnerability-research"):
        skill_path = HOME / ".agents/skills" / key / "SKILL.md"
        prior_skill = read_file(skill_path)
        if prior_skill[0] is not None and b"<!-- Pwn4rchy managed skill -->" not in prior_skill[0]:
            raise PwnError(f"An existing unmanaged skill owns {skill_path}.")
        source = PROJECT / ".agents/skills" / key / "SKILL.md"
        plan.add(skill_path, source.read_bytes(), prior=prior_skill)
    plan.add(HONEYPOT_CONFIG, json_bytes(HONEYPOT_DEFAULT), mode=0o600, preserve=True)
    desktop = PROJECT / "desktop"
    plan.add(RUNTIME / "screensaver/ttfx", (desktop / "screensaver/ttfx").read_bytes(), mode=0o755)
    for unit in desktop.glob("*.service"):
        plan.add(CONFIG / "systemd/user" / unit.name, unit.read_bytes())
    plan.add(DATA / "applications/Pwn4rchy.desktop", (desktop / "Pwn4rchy.desktop").read_bytes())
    plan.add(DATA / "bash-completion/completions/pwn", (PROJECT / "completions/pwn.bash").read_bytes())
    plan.add(RUNTIME / "completions/_pwn", (PROJECT / "completions/_pwn").read_bytes())
    plan.add(CONFIG / "waybar/pwn4rchy.jsonc", (desktop / "waybar.jsonc").read_bytes())
    desktop_plan(plan, desktop, bind=not args.no_keybinding, bar=not args.no_bar)
    plan.add(BIN, launcher.encode(), mode=0o755, prior=previous)
    return plan


def update_planned_menu(plan, previous):
    """Refresh discovered entries while retaining the pre-package file baseline."""
    if read_file(MENU) != previous:
        raise PwnError(f"Menu changed during package installation: {MENU}. Personal edits were preserved.")
    source = previous[0].decode('utf-8') if previous[0] is not None else '{\n}\n'
    rendered = merge_menu(source, discovered_binaries()).encode('utf-8')
    update = FilePlan()
    update.add(MENU, rendered, prior=previous)
    if MENU in update.changes:
        plan.changes[MENU] = update.changes[MENU]
    else:
        plan.changes.pop(MENU, None)
    # Keep the executable entry point last when a newly discovered menu row
    # makes the menu a change only after the package transaction.
    launcher = plan.changes.pop(BIN, None)
    if launcher is not None:
        plan.changes[BIN] = launcher


def refresh():
    if shutil.which("systemctl") and probe(["systemctl", "--user", "show-environment"]).returncode == 0:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    if probe(["omarchy", "menu", "ping"]).returncode == 0:
        subprocess.run(["omarchy-shell", "shell", "rescanPlugins"], check=True)
        subprocess.run(["omarchy", "menu", "refresh"], check=True)
    else:
        print("Quickshell IPC is unavailable. The desktop overlays load at the next Omarchy login.")
    if probe(["hyprctl", "version"]).returncode == 0:
        subprocess.run(["hyprctl", "reload"], check=True)
        result = probe(["hyprctl", "-j", "configerrors"])
        if result.returncode or result.stdout.strip() not in {"", "[]", '[\n\t""\n]'}:
            raise PwnError(f"Hyprland reported configuration errors:\n{result.stdout or result.stderr}")
        print("Hyprland reloaded with no configuration errors.")
    else:
        print("Hyprland IPC is unavailable. Live keybinding validation is pending.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--full", action="store_true", help="install the full standard catalog (default)")
    modes.add_argument("--custom", nargs="+", metavar="ID", help="select tools, categories or profile IDs")
    modes.add_argument("--desktop-only", action="store_true", help="install CLI and desktop without package changes")
    parser.add_argument("--dry-run", action="store_true", help="validate and show planned changes")
    parser.add_argument("--resume", action="store_true", help="restore any interrupted desktop transaction, then retry the selected profile")
    parser.add_argument("--no-keybinding", action="store_true", help="skip new keybinding during this run")
    parser.add_argument("--no-bar", action="store_true", help="skip new bar widget during this run")
    parser.add_argument("--activate-theme", action="store_true", help="apply the Pwn4rchy desktop theme")
    args = parser.parse_args()
    try:
        reject_root()
        omarchy_check()
        requested = [] if args.desktop_only else (args.custom or ["all"])
        want_artex = "artex" in requested
        other_items = [item for item in requested if item != "artex"]
        tools = select(other_items) if other_items else {}
        if requested:
            planned_selection(requested, read_selection())
        if want_artex:
            preflight_artex_install(interactive=not args.dry_run)
        if args.dry_run:
            packages = package_plan(tools)
            preflight_packages(tools, packages)
            plan = build_plan(args)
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
            print(f"Desktop changes ({len(plan.changes)}):")
            for path in plan.changes:
                print(f"  {path}")
            if args.activate_theme:
                print("Theme will be applied through Omarchy.")
            return 0
        with locked():
            if requested:
                planned_selection(requested, read_selection())
            pending = [(directory, journal) for directory, journal in journals()
                       if journal["status"] == "pending"]
            if pending and not args.resume:
                raise PwnError("Interrupted desktop transaction found. Re-run with --resume or use pwn rollback.")
            if len(pending) > 1:
                raise PwnError("Multiple interrupted desktop transactions require manual review.")
            if pending:
                restore(*pending[0])
            packages = package_plan(tools)
            menu_before = read_file(MENU)
            plan = build_plan(args)
            if args.desktop_only:
                print("Installing the desktop and CLI for the existing package set.")
            else:
                if tools:
                    install_packages(tools, packages)
                if want_artex:
                    manage_artex(argparse.Namespace(action="install"))
            update_planned_menu(plan, menu_before)
            plan.apply()
            refresh()
            if args.activate_theme:
                subprocess.run([str(BIN), "theme", "set", "pwn4rchy"], check=True)
            record_selection(requested)
        print(f"Ready: {BIN}. Open the native menu with 'omarchy menu summon pwn4rchy'.")
        return 0
    except (PwnError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"install: {exc}", file=sys.stderr)
        if (STATE / "transactions").is_dir():
            print(f"Desktop recovery data: {STATE / 'transactions'}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())

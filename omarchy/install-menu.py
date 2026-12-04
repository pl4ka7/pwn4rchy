#!/usr/bin/env python3
"""Install the Pwn4rchy block into the user's native Omarchy JSONC menu."""

import argparse
import json
from pathlib import Path
import re
import shlex
import stat
import tempfile

ROOT = Path(__file__).resolve().parents[1]
START = "  // BEGIN Pwn4rchy"
END = "  // END Pwn4rchy"
BLOCK = re.compile(r"(?ms)^" + re.escape(START) + r"\n.*?^" + re.escape(END) + r"(?=\n|[ \t]+//)\n?")
JSONC_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|,(?=\s*[}\]])')
SKILLS = {
    "code-security-review": "Code Security Review",
    "evidence-triage": "Evidence Triage",
    "ai-defense-evaluation": "AI Defense Evaluation",
    "sarif-parsing": "SARIF Parsing",
    "supply-chain-risk-auditor": "Supply Chain Risk Auditor",
    "vulnerability-research": "Vulnerability Research",
}


def read_jsonc(source):
    def without_comments(match):
        value = match.group()
        return value if value.startswith('"') or value == "," else ""
    uncommented = JSONC_TOKEN.sub(without_comments, source)
    return json.loads(JSONC_TOKEN.sub(lambda match: "" if match.group() == "," else match.group(), uncommented))


def menu_rows():
    tool = ROOT / "omarchy" / "analysis-tool"
    rows = {
        "pwn4rchy": {"label": "Pwn4rchy", "icon": "󰒃"},
        "pwn4rchy.dashboard": {
            "label": "Dashboard locale", "icon": "󰨇",
            "action": shlex.join(["xdg-open", str(ROOT / "dashboard/dist/index.html")]),
        },
        "pwn4rchy.skills": {"label": "Skill", "icon": "󰈙"},
        "pwn4rchy.analysis": {"label": "Analisi locale", "icon": "󰍉"},
        "learn.pwn4rchy": {"label": "Pwn4rchy Skills", "target": "pwn4rchy.skills", "icon": "󰒃"},
    }
    for key, label in SKILLS.items():
        rows[f"pwn4rchy.skills.{key}"] = {
            "label": label, "icon": "󰈙",
            "action": shlex.join(["omarchy-launch-editor", str(ROOT / ".agents/skills" / key / "SKILL.md")]),
        }
    for mode, label, dependency in [
        ("sarif", "Riepilogo report SARIF", "jq"),
        ("pcap", "Apri cattura Wireshark", "wireshark"),
        ("yara", "Verifica file con YARA", "yara"),
    ]:
        rows[f"pwn4rchy.analysis.{mode}"] = {
            "label": label, "icon": "󰈞",
            "action": shlex.join(["omarchy-launch-tui", str(tool), mode]),
            "when": f"command -v gum >/dev/null && command -v {dependency} >/dev/null",
        }
    return rows


def update_menu(source):
    if source.count(START) != source.count(END) or source.count(START) > 1:
        raise ValueError("Marcatori Pwn4rchy incoerenti nel menu")
    clean = BLOCK.sub("", source)
    existing = read_jsonc(clean)
    rows = menu_rows()
    if "learn.pwn4rchy" in existing:
        # Keep the installed Learn subtree and fill in its missing skill links.
        del rows["learn.pwn4rchy"]
        for key in SKILLS:
            if f"learn.pwn4rchy.{key}" not in existing:
                rows[f"learn.pwn4rchy.{key}"] = rows[f"pwn4rchy.skills.{key}"]
    collisions = set(rows).intersection(existing)
    if collisions:
        raise ValueError(f"Voci già presenti nel menu: {', '.join(sorted(collisions))}")
    opening = re.match(r"\s*\{[ \t]*\n", clean)
    if not opening:
        raise ValueError("Il menu deve iniziare con l'apertura dell'oggetto su una riga")
    managed = "\n".join(json.dumps(rows, ensure_ascii=False, indent=2).splitlines()[1:-1])
    delimiter = "," if existing else ""
    offset = opening.end()
    result = clean[:offset] + START + "\n" + managed + delimiter + "\n" + END + "\n" + clean[offset:]
    merged = read_jsonc(result)
    if any(merged.get(key) != row for key, row in rows.items()):
        raise ValueError("Verifica delle voci generate fallita")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("menu", type=Path, nargs="?", default=Path.home() / ".config/omarchy/extensions/omarchy-menu.jsonc")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    menu = args.menu
    if menu.is_symlink():
        parser.error(f"Specificare il percorso reale del menu: {menu}")
    source = menu.read_text() if menu.exists() else "{\n}\n"
    result = update_menu(source)
    if not args.check and result != source:
        menu.parent.mkdir(parents=True, exist_ok=True)
        mode = stat.S_IMODE(menu.stat().st_mode) if menu.exists() else 0o644
        with tempfile.NamedTemporaryFile(mode="w", dir=menu.parent, delete=False) as temporary:
            saved = Path(temporary.name)
            try:
                temporary.write(result)
                temporary.close()
                if menu.exists() and menu.read_text() != source:
                    parser.error("Il menu è cambiato durante la scrittura")
                saved.chmod(mode)
                saved.replace(menu)
            finally:
                saved.unlink(missing_ok=True)
    print(f"{'Validato' if args.check else 'Configurato'}: {menu}")


if __name__ == "__main__":
    main()

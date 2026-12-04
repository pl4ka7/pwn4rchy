"""Generate the Omarchy overlays while retaining unmanaged configuration."""

import hashlib
import configparser
import json
import os
import re
import shlex
from pathlib import Path

from common import BIN, CATEGORIES, CONFIG, HOME, OMARCHY, PROFILES, PwnError, RUNTIME, SYSTEM_SERVICES, TOOLS, json_bytes, probe, select, tool_packages
from transaction import read_file

OMARCHY_CONFIG = HOME / ".config/omarchy"
MENU = OMARCHY_CONFIG / "extensions/omarchy-menu.jsonc"
SHELL = OMARCHY_CONFIG / "shell.json"
BINDINGS = HOME / ".config/hypr/bindings.lua"
WIDGET = "pwn4rchy.menu"
START = "  // BEGIN Pwn4rchy"
END = "  // END Pwn4rchy"
BLOCK = re.compile(rf"(?ms)^{re.escape(START)}\r?\n.*?^{re.escape(END)}[ \t]*\r?$")
KEY = "SUPER + SHIFT + F12"
KEY_COMMENT = "-- Pwn4rchy menu (managed by Pwn4rchy)"
KEY_LINE = f'o.bind("{KEY}", "Pwn4rchy", {{ menu = "pwn4rchy" }})'
SKILLS = {
    "code-security-review": "Code Security Review",
    "evidence-triage": "Evidence Triage",
    "ai-defense-evaluation": "AI Defense Evaluation",
    "sarif-parsing": "SARIF Parsing",
    "supply-chain-risk-auditor": "Supply Chain Risk Auditor",
    "privacy-stealth": "Privacy & Stealth",
    "vulnerability-research": "Vulnerability Research",
}


def parse_menu(source):
    # Match the installed MenuModel.js grammar. Keep the original formatting.
    source = re.sub(r"^\s*//[^\n]*(\n|$)", "", source, flags=re.M)
    source = re.sub(r",(\s*[}\]])", r"\1", source)

    def unique_object(items):
        result = {}
        for key, value in items:
            if key in result:
                raise PwnError(f"Duplicate Omarchy menu key: {key}")
            result[key] = value
        return result

    result = json.loads(source, object_pairs_hook=unique_object) if source.strip() else {}
    if not isinstance(result, dict):
        raise PwnError("The Omarchy menu extension must be a JSONC object.")
    return result


def terminal(*args):
    return shlex.join(["omarchy-launch-tui", "--app-id=org.pwn4rchy.Terminal",
                       str(BIN), "terminal", *args])


# Labels fit the compact native Omarchy menu at the reference font size.
# Full names remain available as search terms without adding a truncated subtitle.
COMPACT_LABELS = {
    "AI Defense Evaluation": "AI Defense Eval",
    "Supply Chain Risk Auditor": "Supply Chain Audit",
    "Vulnerability Research": "Vuln Research",
    "Look up public DNS records": "Public DNS lookup",
    "Local listening sockets": "Listening sockets",
    "Open a saved packet capture": "Open saved capture",
    "Summarize a saved capture": "Summarize capture",
    "Read capture: tcpdump": "tcpdump capture",
    "Scapy interactive shell": "Scapy shell",
    "Python source: Bandit": "Bandit: Python",
    "ELF hardening: checksec": "checksec: ELF",
    "ELF headers & segments": "ELF headers",
    "radare2 binary analysis": "radare2 analysis",
    "strace (manual execution)": "strace",
    "ltrace (manual execution)": "ltrace",
    "UPX packer / unpacker": "UPX pack/unpack",
    "LLVM libFuzzer compiler": "libFuzzer compiler",
    "Identify a local file": "Identify local file",
    "Scan local file: YARA": "YARA: local file",
    "File signatures: binwalk": "binwalk signatures",
    "Memory image: Volatility": "Volatility: memory",
    "Sleuth Kit partition analysis": "Sleuth Kit: disk",
    "Current user and groups": "Current user/groups",
    "Show current Kerberos tickets": "Kerberos tickets",
    "Wireless link monitor": "Wireless monitor",
    "Evaluate a passphrase locally": "Passphrase quality",
    "List local Podman images": "Local Podman images",
    "Show Kubernetes context names": "Kubernetes contexts",
    "Show local MCP SDK version": "MCP SDK version",
    "CTF, Labs & Diagnostics": "CTF & Labs",
    "Recent system warnings": "System warnings",
    "Install remote desktop": "Install WayVNC",
    "Install OpenRGB lighting": "Install OpenRGB",
    "Electrum Bitcoin wallet": "Electrum wallet",
    "Harmless YARA exercise": "YARA exercise",
    "Local AI and GPU status": "AI and GPU status",
    "Local training lab status": "Lab status",
    "Start loopback HTTP lab": "Start local lab",
    "Stop loopback HTTP lab": "Stop local lab",
    "Open loopback HTTP lab": "Open local lab",
    "View local lab requests": "Local lab requests",
    "Start loopback remote desktop": "Start remote desktop",
    "Remmina remote desktop client": "Remmina client",
    "View honeypot configuration": "View honeypot config",
    "Edit honeypot configuration": "Edit honeypot config",
    "Check honeypot config": "Check honeypot",
}


def row(label, *args, **options):
    original = label
    label = COMPACT_LABELS.get(label, label)
    if label != original:
        options.setdefault("searchTerms", [original])
    value = {"label": label}
    if args:
        value["action"] = terminal(*args)
    value.update(options)
    return value


SHORT_CATEGORIES = {
    "recon": "Recon & OSINT", "network": "Network Security", "web": "Web Security",
    "vulnerability": "Vulnerability Research", "exploit-development": "Exploit Development",
    "reverse": "Reverse Engineering", "fuzzing": "Fuzzing", "forensics": "Malware & Forensics",
    "identity": "AD & Identity", "wireless": "Wireless Security", "crypto": "Crypto & Passwords",
    "cloud": "Cloud & Containers", "ai": "AI Security & MCP", "privacy": "Privacy & Anonymity",
    "training": "CTF, Labs & Diagnostics", "stealth": "Privacy & Stealth",
}
SHORT_TOOLS = {
    "tcpdump": "Read capture: tcpdump", "bandit": "Python source: Bandit", "lynis": "Audit system: Lynis",
    "checksec": "ELF hardening: checksec", "yara": "Scan local file: YARA",
    "binwalk": "File signatures: binwalk", "volatility": "Memory image: Volatility",
    "trivy": "Local config: Trivy", "headers": "HTTP lab headers", "sarif": "SARIF report summary",
    "elf": "ELF headers & segments", "gdb": "Inspect binary: GDB", "sha256": "File SHA-256 digest",
    "ollama-cuda": "Ollama CUDA", "wayvnc": "remote desktop", "torsocks": "Run via torsocks",
}

# Curated from Oniomarchy's install/security/webapps.tsv. Opening a service
# is always a user action; generating the menu performs no network requests.
WEB_RESOURCES = {
    'revshells': ('revshells.com', 'https://www.revshells.com/'),
    'shodan': ('Shodan', 'https://www.shodan.io/'),
    'exploit-db': ('Exploit-DB', 'https://www.exploit-db.com/'),
    'attack-navigator': ('ATT&CK Navigator', 'https://mitre-attack.github.io/attack-navigator/'),
    'gtfobins': ('GTFOBins', 'https://gtfobins.org/'),
    'lolbas': ('LOLBAS', 'https://lolbas-project.github.io/'),
    'censys': ('Censys', 'https://search.censys.io/'),
    'virustotal': ('VirusTotal', 'https://www.virustotal.com/gui/home/upload'),
    'hibp': ('Have I Been Pwned', 'https://haveibeenpwned.com/'),
    'pimeyes': ('PimEyes', 'https://pimeyes.com/en'),
    'ssllabs': ('SSL Labs', 'https://www.ssllabs.com/ssltest/'),
    'urlscan': ('urlscan.io', 'https://urlscan.io/'),
    'wigle': ('WiGLE', 'https://wigle.net/'),
    'anyrun': ('any.run', 'https://any.run/'),
    'osint-framework': ('OSINT Framework', 'https://osintframework.com/'),
    'cyberchef': ('CyberChef', 'https://cyberchef.org/'),
    'kiwisdr': ('KiwiSDR (HTTP)', 'http://kiwisdr.com/public/'),
    'sigidwiki': ('SIGIDWiki', 'https://www.sigidwiki.com/'),
}


# These upstream packages are marked "auto" in Oniomarchy's categories.tsv.
# Other packages need review: system utilities, GUI wrappers and data packages
# cannot all be safely inferred from a filename alone.
DISCOVERY_TOOLS = ("nmap", "aircrack", "radare2", "sleuthkit", "binwalk", "volatility",
                   "masscan", "sqlmap", "nikto", "metasploit", "impacket", "hydra",
                   "kismet", "foremost", "gobuster", "ghidra", "wireshark")


def graphical_desktop_entry(path, allow_opt=False):
    """Return (binary, desktop ID) for a simple package-owned GUI entry."""
    path = Path(path)
    if path.parent != Path('/usr/share/applications') or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*\.desktop', path.name):
        return None
    try:
        if not path.is_file() or path.stat().st_size > 262144:
            return None
        parser = configparser.ConfigParser(interpolation=None, strict=True)
        parser.read_string(path.read_text(encoding='utf-8'))
        entry = parser['Desktop Entry']
        if entry.get('Type') != 'Application' or entry.get('Terminal', 'false').lower() != 'false':
            return None
        if entry.get('Hidden', 'false').lower() == 'true' or entry.get('NoDisplay', 'false').lower() == 'true':
            return None
        words = shlex.split(entry['Exec'])
        if words and Path(words[0]).name == 'env':
            words = words[1:]
            while words and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*=.*', words[0]):
                words.pop(0)
        if not words or not (re.fullmatch(r'(?:/usr/bin/)?[A-Za-z0-9_+.-]+', words[0]) or
                             (allow_opt and re.fullmatch(r'/opt/[A-Za-z0-9_+.-]+(?:/[A-Za-z0-9_+.-]+)+', words[0]))):
            return None
        return Path(words[0]).name, path.stem
    except (OSError, UnicodeError, KeyError, ValueError, configparser.Error):
        return None


def discovered_binaries(keys=DISCOVERY_TOOLS):
    if any(key not in DISCOVERY_TOOLS for key in keys):
        raise PwnError("Unknown package for executable discovery.")
    result = []
    installed = probe(["pacman", "-Qq"])
    if installed.returncode:
        raise PwnError("Cannot read pacman's installed package database for menu discovery.")
    packages = set(installed.stdout.splitlines())
    for key in keys:
        tool = TOOLS[key]
        package = tool["package"].split("/", 1)[1]
        if package not in packages:
            continue
        files = probe(["pacman", "-Qlq", "--", package])
        if files.returncode:
            raise PwnError(f"Cannot list files for {package}: {files.stderr.strip()}")
        paths = sorted(set(files.stdout.splitlines()))
        gui = {}
        for path in paths:
            if entry := graphical_desktop_entry(path):
                gui.setdefault(*entry)
        binaries = []
        for path in paths:
            candidate = Path(path)
            if (candidate.parent == Path('/usr/bin') and re.fullmatch(r'[A-Za-z0-9_+.-]+', candidate.name)
                    and os.path.isfile(path) and os.access(path, os.X_OK)):
                desktop_id = gui.get(candidate.name)
                binaries.append((key, candidate.name, desktop_id) if desktop_id else (key, candidate.name))
        result.extend(binaries)
        if not binaries:
            # Like the upstream fallback, preserve a GUI-only package in the
            # menu, but only when its package-owned entry passed our parser.
            fallback = {}
            for path in paths:
                if entry := graphical_desktop_entry(path, allow_opt=True):
                    fallback.setdefault(*entry)
            result.extend((key, binary, desktop_id, 'desktop-only') for binary, desktop_id in fallback.items())
    return result


def menu_rows(existing, discovered=()):
    result = {
        "pwn4rchy": row("Pwn4rchy", icon="󰒃"),
        "pwn4rchy.about": row("About Pwn4rchy", action="omarchy-launch-about"),
        "pwn4rchy.tools": row("Installed tools", "tools"),
        "pwn4rchy.profiles": row("Tool profiles"),
        "pwn4rchy.profiles.list": row("View profiles", "profiles"),
        "pwn4rchy.doctor": row("System diagnostics", "doctor"),
        "pwn4rchy.update": row("Update via Omarchy", "update", "--apply"),
        "pwn4rchy.services": row("Services status", "services", "status"),
        "pwn4rchy.theme": row("Apply Pwn4rchy theme", "theme", "set", "pwn4rchy"),
        "pwn4rchy.login": row("Login screen"),
        "pwn4rchy.login.check": row("Check login theme", "login", "check"),
        "pwn4rchy.login.apply": row("Install login theme", "login", "apply"),
        "pwn4rchy.login.rollback": row("Restore login theme", "login", "rollback"),
        "pwn4rchy.skills": row("Pwn4rchy Skills"),
        "pwn4rchy.skills.status": row("Check skill copies", "skills"),
        "pwn4rchy.web-resources": row("Web resources"),
        "pwn4rchy.system-services": row("System services"),
    }
    for key, (label, url) in WEB_RESOURCES.items():
        result[f"pwn4rchy.web-resources.{key}"] = row(
            label, action=shlex.join(['omarchy-launch-browser', url]))
    for key, (label, package, _) in SYSTEM_SERVICES.items():
        parent = f'pwn4rchy.system-services.{key}'
        guard = shlex.join(['omarchy-pkg-present', package])
        result[parent] = row(label, when=guard)
        for action in ('status', 'start', 'stop', 'restart'):
            result[f'{parent}.{action}'] = row(action.title(), 'system-service', action, key, when=guard)
    for key, title in SKILLS.items():
        item = row(title, action=shlex.join(["omarchy-launch-editor", str(RUNTIME / "skills" / key / "SKILL.md")]))
        result[f"pwn4rchy.skills.{key}"] = item
        if f"learn.pwn4rchy.{key}" not in existing:
            result[f"learn.pwn4rchy.{key}"] = item
    if "learn.pwn4rchy" not in existing:
        result["learn.pwn4rchy"] = row("Pwn4rchy Skills")

    for key, profile in PROFILES.items():
        packages = sorted({package.split('/')[1] for tool in select([key]).values() for package in tool_packages(tool)})
        result[f"pwn4rchy.profiles.{key}"] = row(f"Install {profile['label']}", "install", key,
                                                  when="! " + shlex.join(["omarchy-pkg-present", *packages]))

    for category, label in CATEGORIES.items():
        parent = f"pwn4rchy.{category}"
        result[parent] = row(SHORT_CATEGORIES.get(category, label))
        tools = {key: tool for key, tool in TOOLS.items() if tool["category"] == category}
        packages = sorted({package.split("/")[1] for t in tools.values() if not t.get("manual") for package in tool_packages(t)})
        if packages:
            result[f"{parent}.install"] = row("Install tools", "install", category,
                                              when="! " + shlex.join(["omarchy-pkg-present", *packages]))
        for key, tool in tools.items():
            if tool.get("external") == "artex-managed":
                continue  # The ARTEX submenu is defined below.
            packages = [package.split('/')[1] for package in tool_packages(tool)]
            command = tool["command"]
            guard = shlex.join(['omarchy-pkg-present', *packages]) + f" && command -v {shlex.quote(command)} >/dev/null"
            label = SHORT_TOOLS.get(key, tool["label"])
            if tool.get("external"):
                # An externally installed tool has its own optional install row.
                executable_guard = "command -v " + shlex.quote(command) + " >/dev/null"
                result[f"{parent}.{key}.install"] = row(f"Install {label}", "install", key, when="! ( " + executable_guard + " )")
                item = row(label, "launch", key, when=executable_guard)
            elif tool.get("manual"):
                item = row(f"Install {label}", "install", key, when="! ( " + guard + " )")
            elif tool.get("gui"):
                item = row(label, action=shlex.join(["uwsm-app", "--", command]), when=guard)
            else:
                item = row(label, "launch", key, when=guard)
            result[f"{parent}.{key}"] = item

    # Keep curated commands and their established actions; add only other
    # package binaries under a separate stable-ID submenu.
    for entry in sorted(set(discovered)):
        key, name, *gui = entry
        if key not in DISCOVERY_TOOLS or not re.fullmatch(r'[A-Za-z0-9_+.-]+', name):
            raise PwnError("Invalid discovered menu entry.")
        tool = TOOLS[key]
        category = tool['category']
        curated = next((t for t in TOOLS.values() if t['category'] == category
                        and Path(t['command']).name == name), None)
        if curated and len(entry) != 4:
            continue
        parent = f"pwn4rchy.{category}.extra-{key}"
        result[parent] = row(f"{tool['label']} tools")
        ident = name.encode('utf-8').hex()
        guard = shlex.join(['omarchy-pkg-present', tool['package'].split('/', 1)[1]])
        when = guard + ' && test -x ' + shlex.quote('/usr/bin/' + name)
        if gui:
            if (len(gui) not in (1, 2) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.+-]*', gui[0])
                    or (len(gui) == 2 and gui[1] != 'desktop-only')):
                raise PwnError("Invalid discovered desktop ID.")
            if len(gui) == 2:
                when = guard + ' && test -f ' + shlex.quote('/usr/share/applications/' + gui[0] + '.desktop')
                if curated:
                    when += ' && ! command -v ' + shlex.quote(curated['command']) + ' >/dev/null'
            result[f"{parent}.b{ident}"] = row(name, action=shlex.join(
                ['uwsm-app', '--', str(BIN), 'launch-extra-gui', key, name, gui[0]]), when=when)
        else:
            result[f"{parent}.b{ident}"] = row(name, 'launch-extra', key, name, when=when)

    result.update({
        "pwn4rchy.forensics.static-triage": row("Static sample triage", "sample", "inspect"),
        "pwn4rchy.fuzzing.afl-check": row("AFL++ compiler check", "afl-check", when="command -v afl-cc >/dev/null"),
        "pwn4rchy.forensics.yara-demo": row("Harmless YARA exercise", "sample", "demo"),
        "pwn4rchy.ai.artex": row("ARTEX"),
        "pwn4rchy.ai.artex.status": row("ARTEX status", "artex", "status"),
        "pwn4rchy.ai.artex.install": row("Install ARTEX", "artex", "install", when="! test -f " + shlex.quote(str(RUNTIME / "optional/artex/baarai/installed-revision"))),
        "pwn4rchy.ai.artex.start": row("Start ARTEX", "artex", "start", when="test -f " + shlex.quote(str(RUNTIME / "optional/artex/baarai/installed-revision"))),
        "pwn4rchy.ai.artex.open": row("Open ARTEX", "artex", "open", when="test -f " + shlex.quote(str(RUNTIME / "optional/artex/baarai/installed-revision"))),
        "pwn4rchy.ai.artex.stop": row("Stop local ARTEX", "artex", "stop", when="test -f " + shlex.quote(str(RUNTIME / "optional/artex/baarai/installed-revision"))),
        "pwn4rchy.ai.artex.logs": row("ARTEX logs", "artex", "logs", when="test -f " + shlex.quote(str(RUNTIME / "optional/artex/baarai/installed-revision"))),
        "pwn4rchy.ai.servers": row("Trusted MCP servers", "mcp", "list"),
        "pwn4rchy.ai.status": row("Local AI and GPU status", "ai", "status"),
        "pwn4rchy.ai.start": row("Start local Ollama", "ai", "start", when="command -v ollama >/dev/null"),
        "pwn4rchy.ai.stop": row("Stop local Ollama", "ai", "stop", when="command -v ollama >/dev/null"),
        "pwn4rchy.training.status": row("Local training lab status", "lab", "status"),
        "pwn4rchy.training.start": row("Start loopback HTTP lab", "lab", "start"),
        "pwn4rchy.training.file-server": row("Serve directory", "file-server"),
        "pwn4rchy.training.serve-linpeas": row("Serve linPEAS", "file-server", "/usr/share/peass-ng/linux",
                                                when="test -d /usr/share/peass-ng/linux"),
        "pwn4rchy.training.serve-winpeas": row("Serve winPEAS", "file-server", "/usr/share/peass-ng/windows",
                                                when="test -d /usr/share/peass-ng/windows"),
        "pwn4rchy.network.listener": row("Ncat listener", "listener", when="command -v ncat >/dev/null"),
        # Oniomarchy's Trigger > Pentest menu launches the existing Remmina
        # client directly; it neither installs nor starts a desktop server.
        "pwn4rchy.network.remmina": row("Remmina remote desktop client", action=shlex.join(["uwsm-app", "--", "remmina"]),
                                         when="command -v remmina >/dev/null"),
        "pwn4rchy.network.proxy-ca": row("Inspect proxy CA", "proxy-ca"),
        "pwn4rchy.training.stop": row("Stop loopback HTTP lab", "lab", "stop"),
        "pwn4rchy.training.open": row("Open loopback HTTP lab", "lab", "open"),
        "pwn4rchy.training.lab-events": row("View local lab requests", "lab", "logs"),
        "pwn4rchy.training.rgb-controls": row("OpenRGB controls", action=shlex.join(["uwsm-app", "--", "openrgb", "--gui"]), when="command -v openrgb >/dev/null"),
        "pwn4rchy.training.remote": row("Remote desktop"),
        "pwn4rchy.training.remote.status": row("Remote access status", "remote", "status"),
        "pwn4rchy.training.remote.install": row("Install WayVNC", "remote", "install", disabled="omarchy-pkg-present wayvnc"),
        "pwn4rchy.training.remote.start": row("Start loopback remote desktop", "remote", "start", when="command -v wayvnc >/dev/null"),
        "pwn4rchy.training.remote.stop": row("Stop remote desktop", "remote", "stop"),
        "pwn4rchy.training.honeypot": row("HTTP honeypot"),
        "pwn4rchy.training.honeypot.config": row("View honeypot configuration", "honeypot", "config"),
        "pwn4rchy.training.honeypot.edit": row("Edit honeypot configuration", action=shlex.join(["omarchy-launch-editor", str(CONFIG / "pwn4rchy/honeypot.json")])),
        "pwn4rchy.training.honeypot.check": row("Check honeypot config", "honeypot", "check"),
        "pwn4rchy.training.honeypot.start": row("Start HTTP honeypot", "honeypot", "start"),
        "pwn4rchy.training.honeypot.stop": row("Stop HTTP honeypot", "honeypot", "stop"),
        "pwn4rchy.training.honeypot.status": row("HTTP honeypot status", "honeypot", "status"),
        "pwn4rchy.training.honeypot.logs": row("HTTP honeypot events", "honeypot", "logs"),
    })
    # MenuModel normalizes omitted fields before merging, so a label-only
    # override erases the native action. Leave stock rows untouched instead.
    return result


def merge_menu(source, discovered=()):
    starts = re.findall(rf"(?m)^{re.escape(START)}[ \t]*\r?$", source)
    ends = re.findall(rf"(?m)^{re.escape(END)}[ \t]*\r?$", source)
    matches = list(BLOCK.finditer(source))
    if len(starts) != len(ends) or len(starts) != len(matches) or len(starts) > 1:
        raise PwnError("The Pwn4rchy menu markers are malformed.")
    if matches:
        match = matches[0]
        prefix = source[:match.start()]
        # The block owns the newline after the brace. Older installs used the
        # same marker and their original template already had a newline.
        if prefix.endswith("\n"):
            prefix = prefix[:-1]
        source = prefix + source[match.end():]
    existing = parse_menu(source)
    if isinstance(existing.get("items"), dict):
        raise PwnError("Flatten the menu's optional items wrapper before installing the overlay.")
    rows = menu_rows(existing, discovered)
    if conflicts := existing.keys() & rows.keys():
        raise PwnError(f"User menu entries already use these IDs: {', '.join(sorted(conflicts))}")
    opening = re.search(r"(?m)^[ \t]*\{", source)
    if not opening:
        if source and not source.endswith("\n"):
            source += "\n"
        opening = re.search(r"\{$", source := source + "{\n}\n", flags=re.M)
    index = opening.end()
    payload = "\n".join(json.dumps(rows, indent=2, ensure_ascii=False).splitlines()[1:-1])
    ending = source[index:]
    if not ending.startswith(("\n", "\r\n")):
        ending = "\n" + ending
    text = source[:index] + "\n" + START + "\n" + payload
    text += (",\n" if existing else "\n") + END + ending
    merged = parse_menu(text)
    if merged != rows | existing:
        raise PwnError("Generated menu did not verify.")
    return text


def add_widget(raw):
    config = json.loads(raw)
    if not isinstance(config, dict):
        raise PwnError("Omarchy shell.json must be a JSON object.")
    bar = config.setdefault("bar", {})
    if not isinstance(bar, dict):
        raise PwnError("Omarchy shell.json bar must be an object.")
    layout = bar.get("layout")
    if layout is None:
        defaults = json.loads((OMARCHY / "config/omarchy/shell.json").read_text())
        layout = bar["layout"] = defaults["bar"]["layout"]
    if not isinstance(layout, dict) or any(not isinstance(section, list) for section in layout.values()):
        raise PwnError("Omarchy bar layout is not in the supported section format.")
    for section in layout.values():
        if any(item == WIDGET or (isinstance(item, dict) and item.get("id") == WIDGET)
               for item in section):
            return raw
    left = layout.setdefault("left", [])
    index = next((i + 1 for i, item in enumerate(left)
                  if item == "omarchy.menu" or (isinstance(item, dict) and item.get("id") == "omarchy.menu")), 0)
    left.insert(index, {"id": WIDGET})
    return json_bytes(config)


def add_key(raw):
    source = raw.decode()
    if KEY_COMMENT in source:
        if KEY_LINE not in source:
            raise PwnError(f"Review the existing managed binding in {BINDINGS}.")
        return raw
    live = probe(["hyprctl", "-j", "binds"])
    if live.returncode == 0:
        for bind in json.loads(live.stdout):
            if bind.get("modmask") == 65 and str(bind.get("key", "")).casefold() == "f12":
                print(f"Binding skipped because {KEY} is already in use.")
                return raw
    # Also check the local and shipped Lua for a textual declaration when IPC
    # is unavailable or the files have changed since the last compositor reload.
    files = [*BINDINGS.parent.glob("*.lua"), *(OMARCHY / "default/hypr").rglob("*.lua")]
    for path in files:
        content = path.read_text(errors="replace")
        for line in content.splitlines():
            if not line.lstrip().startswith("--") and re.search(r"\bF12\b", line, re.I):
                if "SUPER" in line.upper() and "SHIFT" in line.upper():
                    print(f"Binding skipped because {KEY} appears in {path}.")
                    return raw
    return raw + (b"\n" if raw.endswith(b"\n") else b"\n\n") + f"{KEY_COMMENT}\n{KEY_LINE}\n".encode()


SHELL_BEGIN = "# BEGIN Pwn4rchy command"
SHELL_END = "# END Pwn4rchy command"
SHELL_BLOCK = (SHELL_BEGIN + '\n'
               + 'pwn() { "$HOME/.local/bin/pwn" "$@"; }\n'
               + SHELL_END + '\n')


def add_shell_command(raw):
    text = raw.decode()
    start, end = text.count(SHELL_BEGIN), text.count(SHELL_END)
    if start != end or start > 1:
        raise PwnError("Malformed Pwn4rchy shell command markers.")
    if start:
        pattern = re.compile(r"(?ms)^" + re.escape(SHELL_BEGIN) + r"\n.*?^" + re.escape(SHELL_END) + r"\n?")
        text, count = pattern.subn(SHELL_BLOCK, text)
        if count != 1:
            raise PwnError("Malformed Pwn4rchy shell command block.")
        return text.encode()
    if re.search(r"(?m)^\s*(?:function\s+pwn\b|pwn\s*\(\s*\)|alias\s+pwn=)", text):
        raise PwnError("An existing pwn shell function or alias needs manual review.")
    return (text.rstrip("\n") + "\n\n" + SHELL_BLOCK).encode()


# Exact fingerprints of assets shipped by the previous Pwn4rchy wordmark.
# Only untracked files with these bytes can be migrated; edits remain user-owned.
LEGACY_WORDMARK_ASSETS = {
    ("theme", "unlock.png"): "3fc518dcfda864f04c92097362616cf74ed5db21e6e528cfc739e6497a2979a8",
    ("theme", "backgrounds/pwn4rchy.png"): "eb8bab7d8e83dd12bebe2026d5fd24562111b8b28a809912e43c3a9fbbb4a5ee",
    ("branding", "about.txt"): "2a09afab9f703c5a71ded99a13193f894409438069128acd05a3df83a4f61541",
    ("branding", "screensaver.txt"): "2a09afab9f703c5a71ded99a13193f894409438069128acd05a3df83a4f61541",
}


def add_managed_theme_asset(plan, source, destination, baseline, *, legacy_hash=None):
    """Upgrade only assets identical to our recorded last-installed bytes."""
    desired = source.read_bytes()
    current, current_mode = read_file(destination)
    recorded, _ = read_file(baseline)
    known_legacy = (current is not None and recorded is None and legacy_hash is not None
                    and hashlib.sha256(current).hexdigest() == legacy_hash)
    if current is None or current == desired or known_legacy or (recorded is not None and current == recorded):
        plan.add(destination, desired, prior=(current, current_mode))
        plan.add(baseline, desired, mode=0o600)
    # Unknown or user-modified files keep their content and baseline untouched.


def add_managed_branding_asset(plan, source, destination, baseline, stock_default, *, legacy_hash=None):
    """Treat unchanged Omarchy defaults as replaceable; preserve custom branding."""
    current, mode = read_file(destination)
    recorded, _ = read_file(baseline)
    default, _ = read_file(stock_default)
    if current is not None and recorded is None and default is not None and current == default:
        desired = source.read_bytes()
        plan.add(destination, desired, prior=(current, mode))
        plan.add(baseline, desired, mode=0o600)
        return
    add_managed_theme_asset(plan, source, destination, baseline, legacy_hash=legacy_hash)


def add_widget_assets(plan, stock, *, install):
    """Update known widget files together; preserve an edited or unknown widget."""
    target = OMARCHY_CONFIG / 'plugins' / WIDGET
    if target.is_symlink() or (target.exists() and not target.is_dir()):
        print(f'Widget files preserved for review: {target}')
        return
    if not install and not target.is_dir():
        return
    anchor_files = ('manifest.json', 'BarWidget.qml')
    recognized = all(
        (current := read_file(target / name)[0]) is not None
        and current == read_file(RUNTIME / 'widget-baseline' / name)[0]
        for name in anchor_files
    ) if target.is_dir() else False
    staged = []
    for asset in sorted((stock / 'widget').iterdir()):
        if not asset.is_file() or asset.is_symlink():
            raise PwnError(f'Invalid bundled widget file: {asset}')
        destination = target / asset.name
        baseline = RUNTIME / 'widget-baseline' / asset.name
        current, mode = read_file(destination)
        recorded, _ = read_file(baseline)
        # A missing file with a recorded baseline was removed after installation;
        # preserve that choice. New files are added only to a fully recognized
        # existing widget, without adding it to the bar layout.
        if current is None and not install and (not recognized or recorded is not None):
            continue
        desired = asset.read_bytes()
        if current is not None and current != desired and (recorded is None or current != recorded):
            print(f'Widget files preserved for review: {target}')
            return
        staged.append((destination, baseline, current, mode, desired))
    for destination, baseline, current, mode, desired in staged:
        plan.add(destination, desired, prior=(current, mode))
        plan.add(baseline, desired, mode=0o600)


def desktop_plan(plan, stock, *, bind=True, bar=True):
    for shell_file in (HOME / ".bashrc", HOME / ".zshrc"):
        if shell_file.exists() or shell_file.is_symlink():
            previous_shell = read_file(shell_file)
            plan.add(shell_file, add_shell_command(previous_shell[0]), prior=previous_shell)
    previous = read_file(MENU)
    source = previous[0].decode() if previous[0] is not None else "{\n}\n"
    plan.add(MENU, merge_menu(source, discovered_binaries()).encode(), prior=previous)
    if bind:
        main = BINDINGS.with_name("hyprland.lua")
        if main.is_file() and re.search(r'require\s*\(\s*["\x27]hypr\.bindings["\x27]\s*\)', main.read_text()):
            previous = read_file(BINDINGS)
            if previous[0] is None:
                raise PwnError(f"Hyprland loads a missing binding file: {BINDINGS}")
            plan.add(BINDINGS, add_key(previous[0]), prior=previous)
        else:
            print(f"Binding skipped because {main} does not load hypr.bindings.")
    if bar:
        previous = read_file(SHELL)
        defaults = OMARCHY / "config/omarchy/shell.json"
        raw = previous[0] if previous[0] is not None else defaults.read_bytes()
        plan.add(SHELL, add_widget(raw), prior=previous)
    add_widget_assets(plan, stock, install=bar)
    for folder, destination in (("theme", OMARCHY_CONFIG / "themes/pwn4rchy"),
                                ("branding", OMARCHY_CONFIG / "branding")):
        for asset in (stock / folder).rglob("*"):
            if asset.is_file():
                relative = asset.relative_to(stock / folder)
                if folder == "theme":
                    add_managed_theme_asset(plan, asset, destination / relative,
                                            RUNTIME / "theme-baseline" / relative,
                                            legacy_hash=LEGACY_WORDMARK_ASSETS.get((folder, relative.as_posix())))
                else:
                    default_name = {"about.txt": "icon.txt", "screensaver.txt": "logo.txt"}.get(relative.as_posix())
                    if default_name:
                        add_managed_branding_asset(plan, asset, destination / relative,
                                                   RUNTIME / "branding-baseline" / relative,
                                                   OMARCHY / default_name,
                                                   legacy_hash=LEGACY_WORDMARK_ASSETS.get((folder, relative.as_posix())))
                    else:
                        plan.add(destination / relative, asset.read_bytes(), preserve=True)

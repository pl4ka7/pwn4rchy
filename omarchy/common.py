"""Shared catalog, paths and package transactions."""

from contextlib import contextmanager
from datetime import datetime
import fcntl
import hashlib
import json
import os
import platform
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CONFIG = Path(os.getenv("XDG_CONFIG_HOME") or HOME / ".config")
DATA = Path(os.getenv("XDG_DATA_HOME") or HOME / ".local/share")
STATE = Path(os.getenv("XDG_STATE_HOME") or HOME / ".local/state") / "pwn4rchy"
RUNTIME = DATA / "pwn4rchy"
BIN = HOME / ".local/bin/pwn"
OMARCHY = Path(os.getenv("OMARCHY_PATH") or "/usr/share/omarchy")
CATALOG = json.loads((HERE / "catalog.json").read_text())
CATEGORIES = CATALOG["categories"]
TOOLS = CATALOG["tools"]
PROFILES = CATALOG.get("profiles", {})
LAB_URL = "http://127.0.0.1:8765"
AI_HOST = "127.0.0.1:11434"
SERVICES = {"lab": "pwn4rchy-lab.service", "ollama": "pwn4rchy-ollama.service",
            "honeypot": "pwn4rchy-honeypot.service", "desktop": "pwn4rchy-remote-desktop.service"}
SYSTEM_SERVICES = {'ssh': ('SSH', 'openssh', 'sshd.service'),
                   'postgresql': ('Database', 'postgresql', 'postgresql.service'),
                   'apache': ('Apache', 'apache', 'httpd.service'),
                   'nginx': ('Nginx', 'nginx', 'nginx.service')}


class PwnError(Exception):
    pass


def reject_root():
    if os.geteuid() == 0:
        raise PwnError("Run Pwn4rchy as your Omarchy desktop user.")


def omarchy_check():
    for relative in ("default/omarchy/omarchy-menu.jsonc", "shell/plugins/menu/MenuModel.js"):
        if not (OMARCHY / relative).is_file():
            raise PwnError("Pwn4rchy requires Omarchy 4.x with the native Quickshell menu.")
    for command in ("omarchy", "pacman", "omarchy-launch-tui", "uwsm-app"):
        if not shutil.which(command):
            raise PwnError(f"Required command unavailable: {command}")


def probe(args, **kwargs):
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace",
                              timeout=12, check=False, **kwargs)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def run(args, **kwargs):
    return subprocess.run(args, check=False, **kwargs).returncode


@contextmanager
def locked():
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise PwnError("Another Pwn4rchy operation is running.") from exc
        yield


def logged(module, args):
    logs = STATE / "logs"
    logs.mkdir(parents=True, exist_ok=True, mode=0o700)
    log = logs / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{module}.log"
    with log.open("x") as stream:
        stream.write(f"$ {shlex.join(args)}\n")
    if sys.stdin.isatty() and sys.stdout.isatty() and shutil.which("script"):
        code = run(["script", "-qef", "-a", "-c", shlex.join(args), str(log)])
    else:
        with log.open("a") as stream:
            process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            with process.stdout:
                for line in process.stdout:
                    stream.write(line.decode(errors="replace"))
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
            code = process.wait()
    with log.open("a") as stream:
        stream.write(f"\nExit status {code}\n")
    print(f"Log: {log}", flush=True)
    if code:
        raise PwnError(f"{module} exited with status {code}.")


def installed_packages():
    result = probe(["pacman", "-Qq"])
    if result.returncode:
        raise PwnError(f"Cannot read pacman's installed package database: {result.stderr.strip()}")
    return set(result.stdout.splitlines())


def select(ids):
    if not ids:
        raise PwnError("Choose a tool, category or profile. Run pwn tools --catalog or pwn profiles.")
    result = {}
    for item in ids:
        if item == "all":
            result.update({key: tool for key, tool in TOOLS.items() if not tool.get("manual")})
        elif item in CATEGORIES:
            result.update({key: tool for key, tool in TOOLS.items()
                           if tool["category"] == item and not tool.get("manual")})
        elif item in PROFILES:
            for key in PROFILES[item]["tools"]:
                tool = TOOLS.get(key)
                if tool is None or tool.get("manual") or tool.get("external"):
                    raise PwnError(f"Invalid or optional tool {key!r} in profile {item}; refusing the selection.")
                result[key] = tool
        elif item in TOOLS:
            result[item] = TOOLS[item]
        else:
            raise PwnError(f"Unknown tool, category or profile: {item}")
    return result


def tool_packages(tool):
    return [tool['package'], *tool.get('requires_packages', [])]


def existing_external(tool):
    return (tool.get('external') in {'vibe-uv', 'strix-pipx'}
            and shutil.which(tool['command']) is not None)


def package_plan(tools):
    installed = installed_packages()
    packages = sorted({package for tool in tools.values() for package in tool_packages(tool)
                       if package.split("/")[1] not in installed
                       and not existing_external(tool)})
    if packages:
        result = probe(["pacman", "-Si", "--", *packages], env={**os.environ, "LC_ALL": "C"})
        if result.returncode:
            detail = result.stderr.strip()
            if "database file for" in detail and "does not exist" in detail:
                detail += ("\nPackage databases are missing. Complete a full Omarchy system update "
                           "with 'omarchy update', then retry. Do not perform a partial upgrade.")
            raise PwnError(f"Required packages unavailable in the configured Arch databases:\n{detail}")
    return packages


def nvidia():
    if not shutil.which("nvidia-smi"):
        return None, "nvidia-smi is unavailable."
    result = probe(["nvidia-smi", "--query-gpu=name,memory.total,driver_version,compute_cap",
                    "--format=csv,noheader,nounits"])
    if result.returncode or not result.stdout.strip():
        return None, (result.stderr or result.stdout).strip() or "No NVIDIA device responded."
    listing = probe(["nvidia-smi"])
    maximum = re.search(r"CUDA (?:UMD )?Version:\s*(\d+)\.(\d+)", listing.stdout)
    cuda = tuple(map(int, maximum.groups())) if maximum else None
    return cuda, result.stdout.strip()


def verify_cuda_plan(packages):
    if "extra/ollama-cuda" not in packages:
        return
    cuda, description = nvidia()
    if not cuda:
        raise PwnError(f"CUDA driver capability could not be verified. {description}")
    candidates = installed_packages()
    driver_packages = re.compile(r"(?:^|-)nvidia(?:-|$)")
    if not any(driver_packages.search(pkg) for pkg in candidates):
        raise PwnError("No existing NVIDIA driver package found.")
    plan = probe(["pacman", "-Sp", "--needed", "--print-format", "%n %v", "--", *packages],
                 env={**os.environ, "LC_ALL": "C"})
    if plan.returncode:
        raise PwnError(f"Unable to resolve the CUDA package transaction: {plan.stderr.strip()}")
    versions = dict(line.split(maxsplit=1) for line in plan.stdout.splitlines() if len(line.split()) == 2)
    if any(driver_packages.search(pkg) and pkg != "opencl-nvidia" for pkg in versions):
        raise PwnError("The proposed CUDA transaction changes NVIDIA driver packages.")
    if "opencl-nvidia" in versions:
        installed_driver = probe(["pacman", "-Q", "nvidia-utils"]).stdout.split()
        if len(installed_driver) != 2 or versions["opencl-nvidia"] != installed_driver[1]:
            raise PwnError("The OpenCL runtime does not match the installed NVIDIA userspace driver version.")
    version = versions.get("cuda")
    if not version:
        present = probe(["pacman", "-Q", "cuda"]).stdout.split()
        version = present[1] if len(present) == 2 else ""
    required = re.match(r"(?:\d+:)?(\d+)\.(\d+)", version)
    if not required or cuda < tuple(map(int, required.groups())):
        raise PwnError(f"The driver reports CUDA {'.'.join(map(str, cuda))}. Package cuda requires {version or 'an unverified version'}.")
    for line in description.splitlines():
        fields = line.rsplit(",", 3)
        if len(fields) == 4 and re.fullmatch(r"\d+\.\d+", fields[-1].strip()):
            driver = re.match(r"\d+", fields[-2].strip())
            compute = tuple(map(int, fields[-1].strip().split(".")))
            if driver and int(driver.group()) >= (550 if compute >= (7, 0) else 570) and compute >= (5, 0):
                return
    raise PwnError("No GPU passed the Ollama NVIDIA driver and compute-capability checks.")


# Official PyPI 1.7.0 platform wheels; their hashes were read from PyPI's
# version-specific JSON API. Dependencies remain resolved by pip from PyPI.
STRIX_WHEELS = {
    "x86_64": "https://files.pythonhosted.org/packages/b5/2f/a77feba0112fc0ff32d30ed77a28aea97ade45c4241e29093fedc5145bbb/strix_agent-1.7.0-py3-none-manylinux_2_17_x86_64.whl#sha256=854f2aea63768a3e6280ef17e609542fdb85917bbcfccf0ed89238a1411ebf82",
    "aarch64": "https://files.pythonhosted.org/packages/e4/4c/a87086a201ebaceacdef5b6189c6e7442ce9c9ddd900b645f3892a4190eb/strix_agent-1.7.0-py3-none-manylinux_2_17_aarch64.whl#sha256=03f478a7285995edbe6a3f8a836e62c003db38443f1435f4c9bd7906eb6c9a6a",
}

# Official version-specific PyPI metadata, 2026-12-02. Only the top-level
# wheel is verified here; uv resolves its dependencies separately from PyPI.
VIBE_WHEELS = {
    "x86_64": ("https://files.pythonhosted.org/packages/39/79/9707f4ccb7326655f37d166024284024ea6ff187cc59c3b488b623a158c0/mistral_vibe-3.2.0-cp312-abi3-manylinux_2_28_x86_64.whl", "9dcc7cce94405869af50c3f8ea2f7026ef71425000314379f9d01119ba6f1bb8"),
    "aarch64": ("https://files.pythonhosted.org/packages/ab/8c/ba2ac79c78cc1c638107f0aa21de6e27d671124b15d3415b2f96e3cc7e40/mistral_vibe-3.2.0-cp312-abi3-manylinux_2_28_aarch64.whl", "5691e64f872c5a5573182422631449d632cdfc26dcd362bba33076d68b63d488"),
}

MAX_VIBE_WHEEL = 256 * 1024 * 1024


def vibe_wheel_digest(stream):
    digest = hashlib.sha256()
    size = 0
    while chunk := stream.read(1024 * 1024):
        size += len(chunk)
        if size > MAX_VIBE_WHEEL:
            raise PwnError('Mistral Vibe wheel exceeds the size limit.')
        digest.update(chunk)
    return digest.hexdigest()


def verified_vibe_wheel(url, digest):
    """Keep the verified wheel: uv records its path for later upgrades."""
    downloads = STATE / "downloads"
    directory = downloads / ("vibe-" + digest)
    for parent in (STATE, downloads, directory):
        if parent.is_symlink():
            raise PwnError(f"Refusing a linked Vibe cache directory: {parent}")
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / url.rsplit("/", 1)[-1]
    if not path.exists() and not path.is_symlink():
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=directory, prefix=".download-", delete=False) as dest:
                temporary = Path(dest.name)
                with urlopen(url, timeout=60) as response:
                    total = 0
                    while chunk := response.read(1024 * 1024):
                        total += len(chunk)
                        if total > MAX_VIBE_WHEEL:
                            raise PwnError('Mistral Vibe wheel exceeds the size limit.')
                        dest.write(chunk)
            with temporary.open('rb') as downloaded:
                actual = vibe_wheel_digest(downloaded)
            if actual != digest:
                raise PwnError("Mistral Vibe wheel checksum mismatch; installation refused.")
            # link is atomic and never replaces an existing user file.
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    if path.is_symlink() or not path.is_file():
        raise PwnError(f"Vibe wheel cache is not the expected file; preserved for review: {path}")
    with path.open('rb') as cached:
        if vibe_wheel_digest(cached) != digest:
            raise PwnError(f"Vibe wheel cache is not the expected file; preserved for review: {path}")
    return path

def external_preflight(tool):
    if tool.get("external") == "vibe-uv":
        if shutil.which("vibe"):
            return None
        wheel = VIBE_WHEELS.get(platform.machine())
        if wheel is None:
            raise PwnError("Mistral Vibe 3.2.0 has no selected wheel for this CPU architecture.")
        if sys.version_info < (3, 12):
            raise PwnError("Mistral Vibe 3.2.0 requires Python 3.12 or newer.")
        return wheel
    if tool.get("external") != "strix-pipx":
        raise PwnError("Unknown external installer; refusing to guess a source.")
    if shutil.which("strix"):
        return None
    wheel = STRIX_WHEELS.get(platform.machine())
    if wheel is None:
        raise PwnError("Strix 1.7.0 has no verified wheel for this CPU architecture.")
    if sys.version_info < (3, 12):
        raise PwnError("Strix 1.7.0 requires Python 3.12 or newer.")
    return wheel


def install_external(tool):
    wheel = external_preflight(tool)
    if tool.get("external") == "vibe-uv":
        if wheel is None:
            print("Mistral Vibe already exists in PATH; leaving the existing installation untouched.")
            return
        if not sys.stdin.isatty():
            raise PwnError("Mistral Vibe installation requires an interactive terminal.")
        if not Path("/usr/bin/uv").is_file():
            raise PwnError("Arch uv is unavailable after the package transaction.")
        url, digest = wheel
        print("Installing Mistral Vibe 3.2.0 with uv; the main wheel is hash-verified.")
        print("Dependencies are resolved separately from PyPI; existing uv tools are not replaced.")
        path = verified_vibe_wheel(url, digest)
        logged("vibe-install", ["/usr/bin/env", "-u", "UV_INDEX", "-u", "UV_INDEX_URL",
                               "-u", "UV_EXTRA_INDEX_URL", "-u", "UV_FIND_LINKS",
                               "-u", "UV_NO_INDEX", "-u", "UV_DEFAULT_INDEX",
                               "/usr/bin/uv", "--no-config", "tool", "install",
                               "--default-index", "https://pypi.org/simple",
                               "--python", "/usr/bin/python3", str(path)])
        if not shutil.which("vibe"):
            raise PwnError("uv finished but vibe is not in PATH; check the uv tool bin directory and retry.")
        return
    if wheel is None:
        print("Strix already exists in PATH; leaving the existing installation untouched.")
        return
    if not sys.stdin.isatty():
        raise PwnError("Strix installation requires an interactive terminal.")
    if not shutil.which("pipx"):
        raise PwnError("python-pipx is unavailable after the Arch package transaction.")
    print("Installing Strix 1.7.0 in an isolated pipx environment from the official PyPI wheel.")
    print("The pinned wheel is hash-verified; transitive dependencies are resolved from PyPI.")
    logged("strix-install", ["/usr/bin/env", "-u", "PIP_EXTRA_INDEX_URL", "-u", "PIP_FIND_LINKS",
                             "-u", "PIP_TRUSTED_HOST", "-u", "PIP_NO_INDEX", "PIP_CONFIG_FILE=/dev/null",
                             "PIP_INDEX_URL=https://pypi.org/simple", "/usr/bin/pipx", "install",
                             "--python", "/usr/bin/python3", wheel])
    if not shutil.which("strix"):
        raise PwnError("pipx finished but strix is not in PATH; add the pipx binary directory and retry.")


def preflight_packages(tools, packages):
    verify_cuda_plan(packages)
    for tool in tools.values():
        if tool.get("external"):
            external_preflight(tool)


def install_packages(tools, packages):
    preflight_packages(tools, packages)
    preexisting = {key for key, tool in tools.items() if existing_external(tool)}
    if packages:
        if not sys.stdin.isatty():
            raise PwnError("Package changes require a terminal for pacman review and sudo.")
        logged("packages", ["/usr/bin/sudo", "/usr/bin/pacman", "-S", "--needed", "--", *packages])
    installed = installed_packages()
    for key, tool in tools.items():
        if tool.get("external"):
            install_external(tool)
        missing = [package for package in tool_packages(tool) if package.split('/')[1] not in installed]
        if (missing and key not in preexisting) or not shutil.which(tool["command"]):
            raise PwnError(f"{key} did not verify (missing packages: {', '.join(missing) or 'none'}; expected command {tool['command']}).")
    print(f"Verified {len(tools)} tool entries.")


def atomic_write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}.", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()

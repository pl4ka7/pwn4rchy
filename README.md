# Pwn4rchy

**A security workstation overlay for Omarchy**, built for red teaming, vulnerability research, reverse engineering and malware analysis. Pwn4rchy brings a native desktop theme, tool catalog, selectable profiles and maintenance commands to an existing Omarchy installation.

![Pwn4rchy desktop and menu slideshow](docs/screenshots/pwn4rchy-preview.gif)

*Slideshow of real screenshots from Omarchy 4.5.0-3 test VMs, showing the Pwn4rchy theme and menu in earlier development builds.*

## Getting started

Run the installer as your desktop user. Review the planned changes first:

```bash
./install.sh --desktop-only --dry-run
```

To install desktop integration or preview selected tool categories:

```bash
./install.sh --desktop-only
./install.sh --custom network reverse --dry-run
```

Installation, rollback, package prerequisites and supported environments are documented in the [installer guide](docs/INSTALLER-README.md). Project and third-party notices are in [licenses](licenses/THIRD-PARTY.md).

## Features and current status

- A Pwn4rchy theme and extensions to Omarchy's native menu.
- A catalog of security tools and selectable profiles for networking, web, forensics, reverse engineering, wireless, fuzzing and other areas.
- Seven bundled skills, local maintenance commands and optional components selected explicitly.
- Desktop transaction history, rollback and signed archive update support.

The installer has been tested on Omarchy 4.5.0-3 x86-64 in virtual machines. Other Omarchy versions, architectures and physical hardware need separate validation. The project is being prepared for its first release. ARTEX BaaRai is optional and installed only on request; updates between its versions and automated restoration are not implemented.

The full installation requires an interactive terminal and sudo. Inspect available categories and profiles before selecting packages:

```bash
pwn tools --catalog
pwn profiles
```

Use `pwn tools --catalog` to view the tool catalog and `pwn install CATEGORY` to install a category. Arch package versions and licenses are available through `pacman -Si PACKAGE`.

Desktop changes are backed up under `~/.local/state/pwn4rchy/transactions`. `pwn rollback` restores the most recent desktop transaction when those files have not been edited since installation. Package changes and activated themes require separate reversal. Logs are under `~/.local/state/pwn4rchy/logs`.

`pwn ai install` installs Ollama. `pwn ai cuda` verifies the existing NVIDIA driver and proposed CUDA transaction. Model downloads require an explicit `pwn ai pull MODEL`. Set an existing model directory with `pwn ai models-dir PATH`, then restart the Pwn4rchy Ollama service. `pwn lab start` starts a loopback HTTP training fixture.

`pwn boot check` checks the optional Plymouth configuration. The apply and rollback paths have been tested only in the documented x86-64 UEFI/Limine VM, not on physical hardware. Do not modify the host boot without a verified recovery procedure. Backups and recovery limitations are described in [docs/INSTALLER-README.md](docs/INSTALLER-README.md); the existence of an EFI backup is not a verified physical recovery procedure.

## Development snapshot and hardware

This project is not yet a complete workstation installer. See [the current checklist](docs/TASKS.md) and [session handoff](docs/SESSION-HANDOFF.md) for outstanding work, compatibility limits, and tests still required. The general installer detects the target environment rather than assuming a specific GPU. The optional Plymouth implementation currently supports only its verified UEFI/Limine layout and remains separate from normal installation.

After an interrupted desktop transaction, rerun the same profile with `--resume`; the interrupted file changes are restored before retrying. If the affected files were modified afterward, recovery stops for manual review. Package installations are retried using pacman's `--needed`; they are not rolled back automatically.

Run `python3 -B -m unittest discover -s tests -v` for local tests. `python3 -B scripts/package.py` creates a development snapshot in `dist/`; it does not certify a release or include the local Omarchy checkout, previous configuration backups, or installed packages.

In interactive Bash and existing Zsh configurations, Pwn4rchy installs a managed `pwn` shell function to resolve the pwntools name collision without changing PATH precedence. In scripts, use `$HOME/.local/bin/pwn` for Pwn4rchy and `/usr/bin/pwn` for pwntools. Start a new shell after installation.

The native Omarchy capability inventory and Pwn4rchy integration status are in [docs/OMARCHY-FEATURES.md](docs/OMARCHY-FEATURES.md). The Privacy & Stealth category provides Tor Browser, torsocks, Electrum and a privacy skill; it does not enable Tor or create a wallet.

The [Vulnerability Research skill](.agents/skills/vulnerability-research/SKILL.md) provides a reusable workflow for authorized validation, reproducible evidence, impact assessment and coordinated disclosure. The installer makes it discoverable under `~/.agents/skills/` and adds it to the generated skills menu without replacing an unmanaged skill.

Trusted local MCP stdio servers can be registered explicitly using `pwn mcp add NAME -- /absolute/path/to/server [arguments...]`, listed with `pwn mcp list`, launched in the foreground with `pwn mcp run NAME`, and removed with `pwn mcp remove NAME`. The registry is user-readable only. Do not put secrets in arguments. Servers are not sandboxed or automatically started; register only code you trust. See [the MCP guide](docs/MCP.md) for registry permissions, client configuration and limitations.

Static malware-analysis workflows and the harmless YARA fixture are described in [docs/MALWARE-ANALYSIS.md](docs/MALWARE-ANALYSIS.md). `pwn sample inspect PATH` does not execute the selected file; `pwn sample demo` exercises the bundled YARA rule. Dynamic analysis requires separately configured isolation.

The optional HTTP honeypot starts only on request and listens on loopback by default. Its editable configuration and commands are documented in [docs/HONEYPOT.md](docs/HONEYPOT.md).

Optional local Wayland desktop sharing and the status of the requested Android companion are described in [docs/ANDROID-REMOTE.md](docs/ANDROID-REMOTE.md). Remote access is not enabled automatically.

For interactive tool launchers, enter arguments or the full command; prefix with `sudo` when you explicitly need elevated privileges. Empty input keeps the launcher open; `:run` starts without arguments and `:q` closes it. Press Enter once more to close the terminal. When passing arguments directly on the command line, use `--` before tool options, for example `$HOME/.local/bin/pwn launch radare2 -- -q -c i /usr/bin/true`.


A development Android client can be built with `scripts/build-android.sh`; it writes a debug-signed universal APK and checksum to `dist/`. It is based on TabSSH and its licenses remain in `android/`. The APK is not a production release and its remote pairing has not been tested on a phone. See [Android remote access](docs/ANDROID-REMOTE.md) before using it.

Android appearance controls that preserve the native home screen are described in [docs/ANDROID-HOME.md](docs/ANDROID-HOME.md).

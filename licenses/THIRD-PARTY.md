# Third-party notices

The directories `.agents/skills/sarif-parsing` and `.agents/skills/supply-chain-risk-auditor` are copied from [Trail of Bits skills](https://github.com/trailofbits/skills), respectively `plugins/static-analysis/skills/sarif-parsing` and `plugins/supply-chain-risk-auditor/skills/supply-chain-risk-auditor`. Their tracked files initially matched upstream commit `149d7b21f4067765b82e67029730b42d228ef4b4`, ignoring local Python cache files. Pwn4rchy subsequently adapted `supply-chain-risk-auditor/SKILL.md` and `scripts/collect.py`: the collector now defaults to offline cache-only mode, avoids GitHub token access and the pip-audit cross-check offline, and requires `--online` to opt in to external queries. The upstream repository declares [CC BY-SA 4.0](https://github.com/trailofbits/skills/blob/149d7b21f4067765b82e67029730b42d228ef4b4/LICENSE); a copy is in `CC-BY-SA-4.0.txt` and applies to the adaptation. The upstream brand assets remain subject to their applicable rights.

The Trail of Bits notice covers only these two skill trees, not other content or trademarks. Pwn4rchy adds an attribution file and a copy of the license inside each skill so they remain available when the installer provisions the skills separately. See `docs/ASSET-PROVENANCE.md` for the asset inventory and remaining limitations.

Pwn4rchy theme and integration work uses Omarchy as a reference and may contain material derived from Omarchy. The Omarchy checkout includes an MIT license; its original notice is retained in `OMARCHY-MIT.txt`. Omarchy names, logos, and other marks are not licensed by this software notice. The Plymouth script is generated from the Omarchy Plymouth script by `boot/build-theme.py`; `desktop/theme/shell.toml` is derived from Omarchy shell theme configuration. The results of comparing the remaining graphical assets with project sources are recorded in `docs/ASSET-PROVENANCE.md`; their prior history and any applicable brand rights remain subject to review.

The root `LICENSE` applies to original Pwn4rchy material contributed under that license; it does not override separate third-party licenses or grant rights in third-party marks.

The Pwn4rchy wordmark uses glyph outlines from [Omarchy Font by Mark Cuda](https://github.com/markcuda/Omarchy-Font) at commit `cddbc3eaa86f982e6301c162d6ad25555411f508`. Its MIT license and copyright notice are reproduced in `OMARCHY-FONT-MIT.txt`. The specimen is included in `assets/omarchy-font/specimen.svg` to reproduce the artwork; the wordmark derives from its glyph paths. The font license does not grant rights to the Omarchy trademark.

Pwn4rchy maintenance selection recording adapts the cumulative pack-selection approach from [Oniomarchy](https://github.com/SalimRK/oniomarchy) commit `2cb7d76e622de387cb622b6be9294caa940dd3ae`. The original MIT copyright notice and license are reproduced in `ONIOMARCHY-MIT.txt`. Project names and trademarks are not granted by that software license.

The security web-resource names and URLs in `omarchy/desktop.py` are adapted from `install/security/webapps.tsv` at the same Oniomarchy revision. They link to independent third-party services; the services and their marks are not part of Pwn4rchy.

The foreground file-server script `omarchy/file-server.sh` is adapted from Oniomarchy's `install/trigger/http-server.sh` at the same revision. The Pwn4rchy entry point in `omarchy/pwn.py` adds explicit bind-address handling and confirmation for non-loopback addresses.

The foreground Ncat listener script `omarchy/listener.sh` is adapted from Oniomarchy's `install/trigger/revshell.sh` at the same revision. Its Pwn4rchy entry point in `omarchy/pwn.py` uses a loopback default and explicit confirmation for other bind addresses; the script also handles IPv6.

The optional linPEAS and winPEAS directory shortcuts adapt `install/trigger/serve-linpeas.sh` and `serve-winpeas.sh` at that revision. Pwn4rchy does not bundle PEASS-ng in these shortcuts.

`omarchy/tool-help.sh` is adapted from Oniomarchy `install/security/tool-help.sh` at the revision above; explicit probing replaces automatic execution, sudo and bare-tool fallback are removed, the positional `help` probe is omitted, and fixed launcher arguments are supported.

The optional Remmina client menu action follows Oniomarchy `install/trigger/menu.sh` at the revision above; it launches an existing local installation and does not bundle Remmina.

The optional ARTEX installer retrieves [BaaRai/ARTEX v0.7.1](https://github.com/BaaRai/ARTEX/tree/6479ed70f339057118e32b93df238850eed658b7) at commit `6479ed70f339057118e32b93df238850eed658b7`; the upstream repository declares AGPL-3.0. Its license text is reproduced in `AGPL-3.0.txt`. `omarchy/baarai.py` validates and adapts that revision's `docker-compose.yml` for a separate, explicitly started Pwn4rchy deployment; the installer obtains the upstream source rather than bundling its repository in the Pwn4rchy development archive. ARTEX and its transitive components have their own licensing and attribution requirements; including this notice does not complete their distribution review.

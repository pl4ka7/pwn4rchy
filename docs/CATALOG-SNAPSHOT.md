# Inventario del catalogo — database pacman locale

Rilevato il 2026-12-03T15:34:08+01:00 con `pacman -Si` sui database sincronizzati presenti, senza aggiornare il sistema.
81 voci, 77 pacchetti distinti: {'core': 11, 'extra': 66}.
La presenza nel database non prova installazione, esecuzione, aggiornamento riuscito, sicurezza o supporto hardware. I dati possono essere obsoleti e vanno verificati prima di ogni release. Le prove effettive sono nel diario `DEVELOPMENT-STEPS.md` della copia di sviluppo, non incluso in questo archivio.

Le voci esterne indicano il pacchetto di supporto Arch, non il pacchetto upstream: `vibe` usa uv e una wheel Mistral, `strix` usa pipx e una wheel Strix; ARTEX è opzionale e usa una build BaaRai fissata: l'inventario include anche git, docker-compose e docker-buildx, richiesti separatamente dal relativo installer, con limiti documentati.

## Voci

| ID | Categoria | Funzione | Pacchetto di supporto | Comando | Stato di selezione |
|---|---|---|---|---|---|
| dns | recon | Look up public DNS records | extra/bind | dig | standard |
| interfaces | network | Network interfaces | core/iproute2 | ip | standard |
| sockets | network | Local listening sockets | core/iproute2 | ss | standard |
| wireshark | network | Wireshark | extra/wireshark-qt | wireshark | standard |
| pcap | network | Open a saved packet capture | extra/wireshark-qt | wireshark | standard |
| tshark | network | Summarize a saved capture | extra/wireshark-cli | tshark | standard |
| tcpdump | network | Read a saved capture with tcpdump | extra/tcpdump | tcpdump | standard |
| bandit | web | Review a local Python source file | extra/bandit | bandit | standard |
| headers | web | Inspect local lab HTTP headers | core/curl | curl | standard |
| sarif | vulnerability | Summarize a local SARIF report | extra/jq | jq | standard |
| lynis | vulnerability | Audit this workstation with Lynis | extra/lynis | lynis | standard |
| checksec | exploit-development | Inspect ELF hardening with checksec | extra/checksec | checksec | standard |
| elf | exploit-development | Inspect ELF headers and segments | core/binutils | readelf | standard |
| ghidra | reverse | Ghidra | extra/ghidra | ghidra | standard |
| cutter | reverse | Cutter | extra/rz-cutter | cutter | standard |
| gdb | reverse | Inspect a local binary with GDB | extra/gdb | gdb | standard |
| file | forensics | Identify a local file | core/file | file | standard |
| yara | forensics | Scan a local file with YARA rules | extra/yara | yara | standard |
| binwalk | forensics | Identify signatures in a local file | extra/binwalk | binwalk | standard |
| volatility | forensics | Inspect Windows memory image metadata | extra/volatility3 | vol | standard |
| identity-local | identity | Current user and groups | core/coreutils | id | standard |
| kerberos | identity | Show current Kerberos tickets | core/krb5 | klist | standard |
| iw | wireless | Wireless interfaces | core/iw | iw | standard |
| wavemon | wireless | Wireless link monitor | extra/wavemon | wavemon | standard |
| keepassxc | crypto | KeePassXC | extra/keepassxc | keepassxc | standard |
| password-quality | crypto | Evaluate a passphrase locally | extra/libpwquality | pwscore | standard |
| sha256 | crypto | Calculate a file SHA-256 digest | core/openssl | openssl | standard |
| trivy | cloud | Review a local infrastructure or repository directory | extra/trivy | trivy | standard |
| podman | cloud | List local Podman images | extra/podman | podman | standard |
| kubectl | cloud | Show Kubernetes context names | extra/kubectl | kubectl | standard |
| ollama | ai | Ollama local models | extra/ollama | ollama | standard |
| ollama-cuda | ai | Ollama CUDA acceleration | extra/ollama-cuda | ollama | esplicita |
| mcp | ai | Show local MCP SDK version | extra/python-mcp | python3 | standard |
| tor-browser | privacy | Tor Browser Launcher | extra/torbrowser-launcher | torbrowser-launcher | standard |
| processes | training | System monitor | extra/btop | btop | standard |
| journal | training | Recent system warnings | core/systemd | journalctl | standard |
| gcc | exploit-development | GCC compiler | core/gcc | gcc | standard |
| clang | exploit-development | Clang compiler | extra/clang | clang | standard |
| nasm | exploit-development | NASM assembler | extra/nasm | nasm | standard |
| afl | fuzzing | AFL++ fuzzer | extra/afl++ | afl-fuzz | standard |
| radare2 | reverse | radare2 binary analysis | extra/radare2 | r2 | standard |
| zap | web | OWASP ZAP | extra/zaproxy | zaproxy | standard |
| nmap | network | Nmap | extra/nmap | nmap | standard |
| ncat | network | Ncat | extra/nmap | ncat | standard |
| nping | network | Nping | extra/nmap | nping | standard |
| masscan | network | Masscan | extra/masscan | masscan | standard |
| sqlmap | web | sqlmap | extra/sqlmap | sqlmap | standard |
| nikto | web | Nikto | extra/nikto, extra/perl-xml-writer | nikto | standard |
| metasploit | vulnerability | Metasploit Framework | extra/metasploit | msfconsole | standard |
| pwndbg | exploit-development | pwndbg | extra/pwndbg | pwndbg | standard |
| pwntools | exploit-development | pwntools CLI | extra/python-pwntools | /usr/bin/pwn | standard |
| ropgadget | exploit-development | ROPgadget | extra/ropgadget | ROPgadget | standard |
| impacket | identity | Impacket getArch | extra/impacket | getArch.py | standard |
| hashcat | crypto | Hashcat | extra/hashcat | hashcat | standard |
| john | crypto | John the Ripper | extra/john | john | standard |
| hydra | crypto | Hydra | extra/hydra | hydra | standard |
| aircrack | wireless | Aircrack-ng | extra/aircrack-ng | aircrack-ng | standard |
| kismet | wireless | Kismet | extra/kismet | kismet | standard |
| foremost | forensics | Foremost | extra/foremost | foremost | standard |
| gnupg | crypto | GnuPG | core/gnupg | gpg | standard |
| stealth-browser | stealth | Tor Browser | extra/torbrowser-launcher | torbrowser-launcher | standard |
| torsocks | stealth | Run a command through torsocks | extra/torsocks | torsocks | standard |
| electrum | stealth | Electrum Bitcoin wallet | extra/electrum | electrum | standard |
| libfuzzer | fuzzing | LLVM libFuzzer compiler | extra/clang | clang++ | standard |
| gobuster | web | Gobuster | extra/gobuster | gobuster | standard |
| rustscan | network | RustScan | extra/rustscan | rustscan | standard |
| exiftool | forensics | ExifTool | extra/perl-image-exiftool | /usr/bin/vendor_perl/exiftool | standard |
| sleuthkit | forensics | Sleuth Kit partition analysis | extra/sleuthkit | mmls | standard |
| scapy | network | Scapy interactive shell | extra/python-scapy | python3 | standard |
| strace | reverse | strace (manual execution) | extra/strace | strace | standard |
| ltrace | reverse | ltrace (manual execution) | extra/ltrace | ltrace | standard |
| hexyl | forensics | hexyl hex viewer | extra/hexyl | hexyl | standard |
| ghex | forensics | GHex editor | extra/ghex | ghex | standard |
| upx | reverse | UPX packer / unpacker | extra/upx | upx | standard |
| wayvnc | training | Wayland remote desktop server | extra/wayvnc | wayvnc | esplicita |
| tcpdump-live | network | tcpdump (manual) | extra/tcpdump | tcpdump | standard |
| tshark-live | network | TShark (manual) | extra/wireshark-cli | tshark | standard |
| openrgb | training | OpenRGB lighting | extra/openrgb | openrgb | esplicita |
| vibe | ai | Mistral Vibe | extra/uv | vibe | esplicita |
| strix | ai | Strix | extra/python-pipx | strix | esplicita |
| artex | ai | ARTEX | extra/docker | docker | esplicita |

## Metadati dei pacchetti Arch

Le dipendenze sono quelle obbligatorie dirette dichiarate dal database; non rappresentano una verifica delle dipendenze transitive o dei componenti upstream esterni.

| Pacchetto | Versione | Architettura | Licenze dichiarate | Dipendenze dirette | Upstream |
|---|---|---|---|---|---|
| [core/binutils](https://archlinux.org/packages/core/x86_64/binutils/) | 2.47-4 | x86_64 | GPL-2.0-or-later  GPL-3.0-or-later  LGPL-2.0-or-later  LGPL-3.0-or-later  GFDL-1.3  FSFAP | glibc  jansson  libelf  libgcc  libstdc++  zlib  zstd | https://www.gnu.org/software/binutils/ |
| [core/coreutils](https://archlinux.org/packages/core/x86_64/coreutils/) | 9.12-2 | x86_64 | GPL-3.0-or-later  GFDL-1.3-or-later | acl  attr  glibc  gmp  libcap  openssl | https://www.gnu.org/software/coreutils/ |
| [core/curl](https://archlinux.org/packages/core/x86_64/curl/) | 8.23.0-1 | x86_64 | curl | ca-certificates  brotli  libbrotlidec.so=1-64  krb5  libgssapi_krb5.so=2-64  libidn2  libidn2.so=0-64  libnghttp2  libnghttp2.so=14-64  libnghttp3  libnghttp3.so=9-64  libngtcp2  libngtcp2.so=16-64  libpsl  libpsl.so=5-64  libssh2  libssh2.so=1-64  openssl  libcrypto.so=3-64  libssl.so=3-64  zlib  libz.so=1-64  zstd  libzstd.so=1-64 | https://curl.se/ |
| [core/file](https://archlinux.org/packages/core/x86_64/file/) | 5.48-1 | x86_64 | BSD-2-Clause-Darwin | glibc  bzip2  libbz2.so=1.0-64  libseccomp  libseccomp.so=2-64  xz  liblzma.so=5-64  zlib  libz.so=1-64  zstd  libzstd.so=1-64 | https://www.darwinsys.com/file/ |
| [core/gcc](https://archlinux.org/packages/core/x86_64/gcc/) | 16.2.1+r23+gd564253eb6c8-1 | x86_64 | GPL-3.0-or-later WITH GCC-exception-3.1  GFDL-1.3-or-later | libasan=16.2.1+r23+gd564253eb6c8-1  libgcc=16.2.1+r23+gd564253eb6c8-1  libhwasan=16.2.1+r23+gd564253eb6c8-1  liblsan=16.2.1+r23+gd564253eb6c8-1  libstdc++=16.2.1+r23+gd564253eb6c8-1  libtsan=16.2.1+r23+gd564253eb6c8-1  libubsan=16.2.1+r23+gd564253eb6c8-1  binutils>=2.28  glibc>=2.27  gmp  libisl.so=23-64  libmpc  mpfr  zlib  zstd | https://gcc.gnu.org |
| [core/gnupg](https://archlinux.org/packages/core/x86_64/gnupg/) | 2.4.9-3 | x86_64 | BSD-2-Clause  BSD-3-Clause  BSD-4-Clause  CC0-1.0  GPL-2.0-or-later  GPL-3.0-or-later  LGPL-2.1-or-later  LGPL-3.0-or-later OR GPL-2.0-or-later  MIT  Unicode-TOU | glibc  gnutls  libgcrypt  libgpg-error  libksba  libldap  libusb  pinentry  sh  sqlite  tpm2-tss  zlib  bzip2  libbz2.so=1.0-64  libassuan  libassuan.so=9-64  npth  libnpth.so=0-64  readline  libreadline.so=8-64 | https://www.gnupg.org/ |
| [core/iproute2](https://archlinux.org/packages/core/x86_64/iproute2/) | 7.3.0-1 | x86_64 | GPL-2.0-or-later | glibc  libxtables.so=12-64  libcap  libcap.so=2-64  libelf  libbpf  libbpf.so=1-64 | https://git.kernel.org/pub/scm/network/iproute2/iproute2.git |
| [core/iw](https://archlinux.org/packages/core/x86_64/iw/) | 6.17-1 | x86_64 | GPL | libnl | https://wireless.wiki.kernel.org/en/users/documentation/iw |
| [core/krb5](https://archlinux.org/packages/core/x86_64/krb5/) | 1.22.2-1 | x86_64 | custom | bash  e2fsprogs  glibc  keyutils  libldap  libverto-module-base  openssl  lmdb  libcom_err.so=2-64  libkeyutils.so=1-64  libss.so=2-64  libverto.so=1-64 | https://web.mit.edu/kerberos/ |
| [core/openssl](https://archlinux.org/packages/core/x86_64/openssl/) | 3.6.5-1 | x86_64 | Apache-2.0 | brotli  glibc  zlib  zstd | https://www.openssl.org |
| [core/systemd](https://archlinux.org/packages/core/x86_64/systemd/) | 262.1-1 | x86_64 | LGPL-2.1-or-later  CC0-1.0  GPL-2.0-or-later  MIT-0 | systemd-libs=262.1  acl  bash  cryptsetup  dbus  dbus-units  glibc  kbd  kmod  hwdata  libgcrypt  libxcrypt  libidn2  lz4  pam  libelf  libgcc  libseccomp  util-linux  xz  pcre2  audit  openssl | https://www.github.com/systemd/systemd |
| [extra/afl++](https://archlinux.org/packages/extra/x86_64/afl++/) | 5.00c-1 | x86_64 | Apache-2.0 | bash  clang  compiler-rt  glib2  glibc  libgcc  libstdc++  lld  llvm  python  python-tqdm  zlib | https://aflplus.plus/ |
| [extra/aircrack-ng](https://archlinux.org/packages/extra/x86_64/aircrack-ng/) | 1.7-7 | x86_64 | GPL-2.0-only  BSD-3-Clause  OpenSSL | glibc  libgcc  libstdc++  openssl  sqlite  iw  net-tools  wireless_tools  ethtool  pcre  libpcap  libpcap.so=1-64  python  zlib  libnl  hwloc  usbutils | https://www.aircrack-ng.org |
| [extra/bandit](https://archlinux.org/packages/extra/any/bandit/) | 1.9.4-1 | any | Apache-2.0 | python-yaml  python-stevedore  python-gitpython  python-rich | https://github.com/PyCQA/bandit |
| [extra/bind](https://archlinux.org/packages/extra/x86_64/bind/) | 9.20.30-1 | x86_64 | MPL2 | bash  dnssec-anchors  e2fsprogs  glibc  icu  libedit  json-c  krb5  libcap  libidn2  libmaxminddb  libnsl  libuv  libxml2  lmdb  openssl  readline  xz  zlib  jemalloc  libnghttp2  liburcu | https://www.isc.org/software/bind/ |
| [extra/binwalk](https://archlinux.org/packages/extra/x86_64/binwalk/) | 3.1.0-1 | x86_64 | MIT | bzip2  gcc-libs  freetype2  fontconfig  xz | https://github.com/ReFirmLabs/binwalk |
| [extra/btop](https://archlinux.org/packages/extra/x86_64/btop/) | 1.4.7-1 | x86_64 | Apache-2.0 | glibc  hicolor-icon-theme  libgcc  libstdc++ | https://github.com/aristocratos/btop |
| [extra/checksec](https://archlinux.org/packages/extra/any/checksec/) | 3.2.0-2 | any | BSD-3-Clause | glibc | https://slimm609.github.io/checksec/ |
| [extra/clang](https://archlinux.org/packages/extra/x86_64/clang/) | 23.1.3-4 | x86_64 | Apache-2.0 WITH LLVM-exception | clang-libs=23.1.3-4  llvm-libs  llvm  gcc  compiler-rt  libgcc  libxml2 | https://llvm.org/ |
| [extra/docker](https://archlinux.org/packages/extra/x86_64/docker/) | 1:29.9.2-1 | x86_64 | Apache-2.0 | glibc  iproute2  device-mapper  sqlite  systemd-libs  libseccomp  libtool  nftables  runc  containerd | https://www.docker.com/ |
| [extra/docker-buildx](https://archlinux.org/packages/extra/x86_64/docker-buildx/) | 0.38.1-1 | x86_64 | Apache-2.0 | glibc | https://github.com/docker/buildx |
| [extra/docker-compose](https://archlinux.org/packages/extra/x86_64/docker-compose/) | 5.6.1-1 | x86_64 | Apache-2.0 | None | https://www.docker.com/ |
| [extra/electrum](https://archlinux.org/packages/extra/any/electrum/) | 4.8.2-1 | any | MIT | hicolor-icon-theme  python  python-aiohttp  python-aiohttp-socks  python-aiorpcx  python-attrs  python-certifi  python-cryptography  python-dnspython  python-electrum-aionostr  python-electrum-ecc  python-jsonpatch  python-jsonpointer  python-pillow  python-pyaes  python-pyqt6  python-qrcode  qt6-declarative | https://electrum.org |
| [extra/foremost](https://archlinux.org/packages/extra/x86_64/foremost/) | 1.5.7-7 | x86_64 | custom | glibc | http://foremost.sourceforge.net/ |
| [extra/gdb](https://archlinux.org/packages/extra/x86_64/gdb/) | 18.1-1 | x86_64 | GPL-3.0-or-later  LGPL-3.0-or-later | bash  boost-libs  expat  libgcc  libstdc++  gdb-common=18.1  glibc  gmp  guile  libelf  liblzma.so=5-64  libmpfr.so=6-64  libncursesw.so=6-64  libreadline.so=8-64  libxxhash.so=0-64  libzstd.so=1-64  mpfr  ncurses  python  readline  source-highlight  xxhash  xz  zstd | https://www.gnu.org/software/gdb/ |
| [extra/ghex](https://archlinux.org/packages/extra/x86_64/ghex/) | 50.4-1 | x86_64 | GPL-2.0-or-later | cairo  dconf  glib2  glibc  gtk4  hicolor-icon-theme  libadwaita  pango | https://wiki.gnome.org/Apps/Ghex |
| [extra/ghidra](https://archlinux.org/packages/extra/x86_64/ghidra/) | 12.1.2-2 | x86_64 | Apache-2.0 | java-environment>=21  bash  glibc  libgcc  libstdc++  python  python-packaging | https://ghidra-sre.org/ |
| [extra/git](https://archlinux.org/packages/extra/x86_64/git/) | 2.56.0-1 | x86_64 | GPL-2.0-only | curl  expat  perl  perl-error  perl-mailtools  openssl  pcre2  grep  shadow  zlib-ng | https://git-scm.com/ |
| [extra/gobuster](https://archlinux.org/packages/extra/x86_64/gobuster/) | 3.8.2-1 | x86_64 | Apache-2.0 | glibc | https://github.com/OJ/gobuster |
| [extra/hashcat](https://archlinux.org/packages/extra/x86_64/hashcat/) | 1:7.1.2-2 | x86_64 | MIT | ocl-icd  xxhash  zlib  minizip | https://hashcat.net/hashcat |
| [extra/hexyl](https://archlinux.org/packages/extra/x86_64/hexyl/) | 0.17.0-2 | x86_64 | Apache-2.0  MIT | libgcc | https://github.com/sharkdp/hexyl |
| [extra/hydra](https://archlinux.org/packages/extra/x86_64/hydra/) | 9.7-1 | x86_64 | AGPL-3.0-or-later | afpfs-ng  apr  bash  glibc  libfbclient  libgcrypt  libidn  libmemcached  mongo-c-driver  openssl  pcre2  subversion  zlib  freerdp  libfreerdp3.so=3-64  libwinpr3.so=3-64  libssh  libssh.so=4-64  mariadb-libs  libmariadb.so=3-64  ncurses  libncursesw.so=6-64  postgresql-libs  libpq.so=5-64 | https://github.com/vanhauser-thc/thc-hydra |
| [extra/impacket](https://archlinux.org/packages/extra/any/impacket/) | 0.13.1-1 | any | Apache-2.0 | python  python-charset-normalizer  python-dnspython  python-flask  python-ldap3  python-ldapdomaindump  python-pcapy  python-pyasn1  python-pyasn1-modules  python-pycryptodomex  python-pyopenssl  python-six | https://github.com/CoreSecurity/impacket |
| [extra/john](https://archlinux.org/packages/extra/x86_64/john/) | 1.9.0.jumbo1-13 | x86_64 | GPL2  custom | openssl  gmp  libpcap  openmpi  gcc-libs  opencl-icd-loader  libxcrypt  libcrypt.so=2-64 | https://www.openwall.com/john |
| [extra/jq](https://archlinux.org/packages/extra/x86_64/jq/) | 1.8.2-1 | x86_64 | MIT | glibc  oniguruma | https://jqlang.github.io/jq/ |
| [extra/keepassxc](https://archlinux.org/packages/extra/x86_64/keepassxc/) | 2.7.12-5 | x86_64 | GPL-2.0-only OR GPL-3.0-only OR LGPL-2.1-only | argon2  botan  glibc  hicolor-icon-theme  libgcc  libstdc++  libusb  libxtst  libx11  minizip  pcsclite  qrencode  qt5-base  qt5-svg  qt5-x11extras  readline  zlib | https://keepassxc.org/ |
| [extra/kismet](https://archlinux.org/packages/extra/x86_64/kismet/) | 2025_09_R1-4 | x86_64 | GPL-2.0-or-later | bash  bluez-libs  gcc-libs  glib2  glibc  libcap  libcap-ng  libelf  libnl  libnm  libnm.so=0-64  libpcap  libpcap.so=1-64  libsensors.so=5-64  libusb  libusb-1.0.so=0-64  libwebsockets  libwebsockets.so=21-64  lm_sensors  mosquitto  openssl  pcre2  rtl-sdr  sqlite  systemd  zlib | https://www.kismetwireless.net/ |
| [extra/kubectl](https://archlinux.org/packages/extra/x86_64/kubectl/) | 1.37.1-1 | x86_64 | Apache-2.0 | glibc | https://kubernetes.io/ |
| [extra/libpwquality](https://archlinux.org/packages/extra/x86_64/libpwquality/) | 1.4.5-7 | x86_64 | BSD-3-Clause OR GPL-2.0-or-later | cracklib  glibc  pam | https://github.com/libpwquality/libpwquality |
| [extra/ltrace](https://archlinux.org/packages/extra/x86_64/ltrace/) | 0.8.1-1 | x86_64 | GPL-2.0-or-later | glibc  libelf  libgcc | https://www.ltrace.org/ |
| [extra/lynis](https://archlinux.org/packages/extra/any/lynis/) | 3.1.7-1 | any | GPL-3.0-only | sh  awk | https://cisofy.com/lynis/ |
| [extra/masscan](https://archlinux.org/packages/extra/x86_64/masscan/) | 1.3.2-2 | x86_64 | AGPL3 | glibc  libpcap | https://github.com/robertdavidgraham/masscan |
| [extra/metasploit](https://archlinux.org/packages/extra/x86_64/metasploit/) | 6.5.6-1 | x86_64 | BSD-3-Clause | git  inetutils  libpcap  libxml2  libxslt  postgresql-libs  ruby  ruby-bundler  ruby-erb  sqlite | https://www.metasploit.com/ |
| [extra/nasm](https://archlinux.org/packages/extra/x86_64/nasm/) | 3.02-1 | x86_64 | BSD-2-Clause | glibc  zlib | https://www.nasm.us |
| [extra/nikto](https://archlinux.org/packages/extra/any/nikto/) | 2.6.1-1 | any | GPL-3.0-only | openssl  perl  perl-json  perl-net-ssleay  sh | https://github.com/sullo/nikto |
| [extra/nmap](https://archlinux.org/packages/extra/x86_64/nmap/) | 7.992-1 | x86_64 | LicenseRef-Nmap-Public-Source-License-Version-0.95 | glibc  libgcc  libpcap  libssh2  libstdc++  lua54  openssl  pcre2  zlib | https://nmap.org/ |
| [extra/ollama](https://archlinux.org/packages/extra/x86_64/ollama/) | 0.40.7-1 | x86_64 | MIT | libgcc  libstdc++  glibc | https://github.com/ollama/ollama |
| [extra/ollama-cuda](https://archlinux.org/packages/extra/x86_64/ollama-cuda/) | 0.40.7-1 | x86_64 | MIT | libgcc  libstdc++  glibc  ollama  cuda | https://github.com/ollama/ollama |
| [extra/openrgb](https://archlinux.org/packages/extra/x86_64/openrgb/) | 1.1-1 | x86_64 | GPL-2.0-or-later | glibc  libgcc  libstdc++  qt6-base  libusb  hidapi  mbedtls3  hicolor-icon-theme | https://gitlab.com/CalcProgrammer1/OpenRGB |
| [extra/perl-image-exiftool](https://archlinux.org/packages/extra/any/perl-image-exiftool/) | 13.55-1 | any | Artistic-1.0-Perl OR GPL-3.0-or-later | perl | https://exiftool.org/ |
| [extra/perl-xml-writer](https://archlinux.org/packages/extra/any/perl-xml-writer/) | 0.900-6 | any | custom | perl | https://search.cpan.org/dist/XML-Writer |
| [extra/podman](https://archlinux.org/packages/extra/x86_64/podman/) | 6.1.4-1 | x86_64 | Apache-2.0 | catatonit  conmon  containers-common  oci-runtime  glibc  nftables  gpgme  libgpgme.so=45-64  libgcc  libseccomp  libseccomp.so=2-64  passt  shadow  sqlite | https://github.com/podman-container-tools/podman |
| [extra/pwndbg](https://archlinux.org/packages/extra/any/pwndbg/) | 2026.09.15-1 | any | MIT | debuginfod  gdb  ipython  python  python-capstone  python-capstone6pwndbg  python-niche-elf  python-psutil  python-pt  python-ptrace  python-pwntools  python-pycparser  python-pyelftools  python-pygments  python-requests  python-rich  python-setuptools  python-sortedcontainers  python-tabulate  python-typing_extensions  python-unicorn  which | https://github.com/pwndbg/pwndbg |
| [extra/python-mcp](https://archlinux.org/packages/extra/any/python-mcp/) | 1.29.0-1 | any | MIT | python  python-anyio  python-dotenv  python-httpx  python-httpx-sse  python-jsonschema  python-pydantic  python-pydantic-settings  python-pyjwt  python-python-multipart  python-sse-starlette  python-starlette  python-typer  python-typing-inspection  python-typing_extensions  uvicorn | https://github.com/modelcontextprotocol/python-sdk |
| [extra/python-pipx](https://archlinux.org/packages/extra/any/python-pipx/) | 1.15.0-1 | any | MIT | python  python-userpath  python-argcomplete  python-packaging  python-platformdirs | https://github.com/pypa/pipx |
| [extra/python-pwntools](https://archlinux.org/packages/extra/any/python-pwntools/) | 4.15.0-2 | any | BSD-2-Clause AND GPL-2.0-or-later AND GPL-3.0-or-later AND MIT | python  python-capstone  python-colored-traceback  python-dateutil  python-intervaltree  python-mako  python-packaging  python-paramiko  python-psutil  python-pyelftools  python-pygments  python-pyserial  python-pysocks  python-requests  python-rpyc  python-six  python-sortedcontainers  python-unicorn  python-zstandard  ropgadget | https://github.com/Gallopsled/pwntools |
| [extra/python-scapy](https://archlinux.org/packages/extra/any/python-scapy/) | 2.8.0-1 | any | GPL-2.0-only | python  tcpdump | https://scapy.net/ |
| [extra/radare2](https://archlinux.org/packages/extra/x86_64/radare2/) | 6.2.2-1 | x86_64 | GPL-3.0-only AND LGPL-3.0-only | capstone  file  glibc  libuv  libzip  lz4  sh  xxhash  zlib  zydis  libcapstone.so=5-64  libmagic.so=1-64  libzip.so=5-64 | https://radare.org |
| [extra/ropgadget](https://archlinux.org/packages/extra/any/ropgadget/) | 7.7-1 | any | BSD-3-Clause | python  python-capstone | https://github.com/JonathanSalwan/ROPgadget |
| [extra/rustscan](https://archlinux.org/packages/extra/x86_64/rustscan/) | 2.4.1-2 | x86_64 | GPL-3.0-or-later | glibc  libgcc | https://github.com/rustscan/RustScan |
| [extra/rz-cutter](https://archlinux.org/packages/extra/x86_64/rz-cutter/) | 2.4.1-8 | x86_64 | GPL-3.0-only | rizin  capstone  qt6-base  qt6-svg  qt6-5compat  python  pyside6  graphviz  libgcc  libstdc++  syntax-highlighting | https://github.com/rizinorg/cutter |
| [extra/sleuthkit](https://archlinux.org/packages/extra/x86_64/sleuthkit/) | 4.15.0-1 | x86_64 | CPL-1.0  GPL-2.0-or-later  IPL-1.0 | glibc  libewf  libgcc  libstdc++  perl  sqlite  zlib | https://www.sleuthkit.org/sleuthkit |
| [extra/sqlmap](https://archlinux.org/packages/extra/any/sqlmap/) | 1.10.10-1 | any | GPL-2.0-or-later | python  sh | https://sqlmap.org |
| [extra/strace](https://archlinux.org/packages/extra/x86_64/strace/) | 7.2-1 | x86_64 | LGPL-2.1-or-later | glibc  libunwind | https://strace.io/ |
| [extra/tcpdump](https://archlinux.org/packages/extra/x86_64/tcpdump/) | 4.99.7-1 | x86_64 | BSD-3-Clause | glibc  libpcap  libpcap.so=1-64  libcap-ng  libcap-ng.so=0-64  openssl  libcrypto.so=3-64 | https://www.tcpdump.org/ |
| [extra/torbrowser-launcher](https://archlinux.org/packages/extra/any/torbrowser-launcher/) | 0.3.9-1 | any | MIT | dbus-glib  gnupg  hicolor-icon-theme  pyside6  python  python-gpgme  python-packaging  python-pysocks  python-requests  tor | https://github.com/torproject/torbrowser-launcher |
| [extra/torsocks](https://archlinux.org/packages/extra/x86_64/torsocks/) | 2.5.0-1 | x86_64 | GPL-2.0-or-later | bash  glibc  tor | https://gitlab.torproject.org/tpo/core/torsocks |
| [extra/trivy](https://archlinux.org/packages/extra/x86_64/trivy/) | 0.76.1-1 | x86_64 | Apache-2.0 | glibc | https://github.com/aquasecurity/trivy |
| [extra/upx](https://archlinux.org/packages/extra/x86_64/upx/) | 5.2.0-1 | x86_64 | custom  GPL-2.0-or-later | gcc-libs  glibc | https://github.com/upx/upx |
| [extra/uv](https://archlinux.org/packages/extra/x86_64/uv/) | 0.13.4-1 | x86_64 | MIT  Apache-2.0 | bzip2  libgcc  glibc  jemalloc  zstd | https://github.com/astral-sh/uv |
| [extra/volatility3](https://archlinux.org/packages/extra/any/volatility3/) | 2.28.2-1 | any | LicenseRef-VolatilityFoundation | python  python-pefile | https://github.com/volatilityfoundation/volatility3 |
| [extra/wavemon](https://archlinux.org/packages/extra/x86_64/wavemon/) | 0.9.7-1 | x86_64 | GPL-3.0-or-later | glibc  libcap  libcap.so=2-64  libncursesw.so=6-64  libnl  ncurses | https://github.com/uoaerg/wavemon |
| [extra/wayvnc](https://archlinux.org/packages/extra/x86_64/wayvnc/) | 0.10.2-1 | x86_64 | ISC | glibc  jansson  libaml.so=1-64  libdrm  libneatvnc.so=1-64  libpixman-1.so=0-64  libxkbcommon.so=0-64  mesa  wayland | https://github.com/any1/wayvnc |
| [extra/wireshark-cli](https://archlinux.org/packages/extra/x86_64/wireshark-cli/) | 4.7.4-1 | x86_64 | GPL-2.0-only | bcg729  brotli  c-ares  glib2  glibc  gnutls  krb5  libbrotlidec.so=1-64  libcap  libcap.so=2-64  libcares.so=2-64  libgcc  libgcrypt  libk5crypto.so=3-64  libkrb5.so=3-64  libmaxminddb  libnghttp2  libnghttp3  libnl  libpcap  libpcap.so=1-64  libssh  libxml2  lua54  lz4  opencore-amr  opus  pcre2  sbc  snappy  spandsp  speexdsp  systemd-libs  xxhash  zlib-ng  zstd | https://www.wireshark.org/ |
| [extra/wireshark-qt](https://archlinux.org/packages/extra/x86_64/wireshark-qt/) | 4.7.4-1 | x86_64 | GPL-2.0-only | desktop-file-utils  glib2  glibc  hicolor-icon-theme  libgcc  libgcrypt  libnl  libpcap  libpcap.so=1-64  libstdc++  libwireshark.so=0-64  libwiretap.so=0-64  libwsutil.so=0-64  minizip  qt6-5compat  qt6-base  qt6-multimedia  qt6-svg  shared-mime-info  speexdsp  wireshark-cli  xdg-utils | https://www.wireshark.org/ |
| [extra/yara](https://archlinux.org/packages/extra/x86_64/yara/) | 4.5.8-1 | x86_64 | BSD-3-Clause | glibc  openssl  file  libmagic.so=1-64 | https://github.com/VirusTotal/yara |
| [extra/zaproxy](https://archlinux.org/packages/extra/any/zaproxy/) | 2.17.0-4 | any | Apache-2.0 | bash  java-runtime>=17  ttf-font | https://www.zaproxy.org/ |

La licenza indicata è quella dichiarata dal pacchetto Arch, non una revisione legale della redistribuzione. Le versioni esterne, i rispettivi aggiornamenti e i launcher richiedono verifiche separate; una voce catalogata non è necessariamente installabile o testata.

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk with Aircrack-ng and a package cache}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-installer-new-package-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-installer-new-package.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy LANG=C.UTF-8; mkdir /tmp/pwn-installer-new-package; tar -xzf /tmp/pwn-installer-new-package.tar.gz -C /tmp/pwn-installer-new-package; cd /tmp/pwn-installer-new-package/pwn4rchy; pkg=$(pacman -Sp --print-format "%f" extra/aircrack-ng); test -n "$pkg"; test -f "/var/cache/pacman/pkg/$pkg" || { echo PACKAGE_NOT_IN_LOCAL_CACHE; exit 1; }; echo "CACHED_PACKAGE=$pkg"; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; sudo pacman -R --noconfirm aircrack-ng; if pacman -Qq aircrack-ng; then echo REMOVAL_FAILED; exit 1; fi; if grep -Fq '"'"'pwn4rchy.wireless.extra-aircrack.b61697264656361702d6e67'"'"' "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"; then echo STALE_MENU_ENTRY_PRESENT; exit 1; fi; echo MENU_ENTRY_ABSENT_BEFORE_INSTALL; ./install.sh --custom aircrack --no-keybinding --no-bar --dry-run; python3 tests/manual/confirm-package-pty.py ./install.sh --custom aircrack --no-keybinding --no-bar; pacman -Q aircrack-ng; python3 -c "import os,sys; from pathlib import Path; sys.path.insert(0,str(Path.home()/\".local/share/pwn4rchy\")); from desktop import parse_menu; p=Path.home()/\".config/omarchy/extensions/omarchy-menu.jsonc\"; rows=parse_menu(p.read_text()); key=\"pwn4rchy.wireless.extra-aircrack.b\"+\"airdecap-ng\".encode().hex(); assert \"launch-extra aircrack airdecap-ng\" in rows[key][\"action\"]; print(\"INSTALLER_NEW_PACKAGE_MENU_OK\")"'

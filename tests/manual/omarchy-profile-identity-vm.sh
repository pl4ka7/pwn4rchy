#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk with an updated Omarchy base}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-profile-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-profile.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-profile; tar -xzf /tmp/pwn-profile.tar.gz -C /tmp/pwn-profile; cd /tmp/pwn-profile/pwn4rchy; receipt="$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; cp "$receipt" /tmp/vibe-receipt-profile-before; ./install.sh --custom profile-identity --dry-run >/tmp/profile-before.log; cat /tmp/profile-before.log | head -8; python3 tests/manual/confirm-package-pty.py ./install.sh --custom profile-identity; cmp "$receipt" /tmp/vibe-receipt-profile-before; pacman -Q coreutils krb5 impacket; "$HOME/.local/bin/pwn" profiles --json | python3 -c "import json,sys; p={x[\"id\"]:x for x in json.load(sys.stdin)}; assert p[\"profile-identity\"][\"tools\"] == [\"identity-local\",\"kerberos\",\"impacket\"]; assert \"extra/perl-xml-writer\" in p[\"profile-web\"][\"packages\"]; print(\"PROFILE_CONTENTS_OK\")"; "$HOME/.local/bin/pwn" launch identity-local; "$HOME/.local/bin/pwn" launch impacket -- --help >/tmp/impacket-help.log; head -3 /tmp/impacket-help.log; ./install.sh --custom profile-identity --dry-run >/tmp/profile-after.log; grep -Fx "Packages pending: none" /tmp/profile-after.log; grep -Fx "Desktop changes (0):" /tmp/profile-after.log; echo PROFILE_IDENTITY_INSTALL_REPEAT_OK; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.profiles'
sleep 3
capture_console 'profiles-menu'
type_text 'View profiles'
sleep 2
press ret
sleep 4
capture_console 'profiles-list'
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal profiles"; echo PROFILE_MENU_LIST_PROCESS_OK'

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped VM disk without the Web profile}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-profile-menu-install-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-menu-profile.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-menu-profile; tar -xzf /tmp/pwn-menu-profile.tar.gz -C /tmp/pwn-menu-profile; cd /tmp/pwn-menu-profile/pwn4rchy; ./install.sh --desktop-only >/tmp/menu-profile-install.log; if pacman -Q nikto >/dev/null 2>&1; then echo WEB_ALREADY_INSTALLED; exit 1; fi; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh; omarchy menu summon pwn4rchy.profiles'
sleep 3
type_text 'Install Web'
sleep 2
capture_console 'profile-web-menu'
press ret
sleep 6
capture_console 'profile-web-provider'
press ret
sleep 4
capture_console 'profile-web-confirm'
press ret
for _ in $(seq 1 36); do
  if ssh_guest 'pacman -Q nikto perl-xml-writer zaproxy gobuster bandit sqlmap >/dev/null 2>&1'; then break; fi
  sleep 5
done
sleep 5
capture_console 'profile-web-result'
ssh_guest 'set -eu; pacman -Q nikto perl-xml-writer zaproxy gobuster bandit sqlmap; "$HOME/.local/bin/pwn" install profile-web --dry-run | grep -Fx "Packages pending: none"; pgrep -u "$(id -u)" -af "[p]wn.py terminal install profile-web"; echo PROFILE_WEB_MENU_INSTALL_OK'

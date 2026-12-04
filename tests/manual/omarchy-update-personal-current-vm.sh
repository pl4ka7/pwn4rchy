#!/usr/bin/env bash
# Real Omarchy update inside a disposable VM; requires network and the ISO test base.
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-update-personal
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check "$HOME/.config/omarchy/extensions" "$HOME/.config/omarchy/branding"; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; printf "{\"personal.test\":{\"label\":\"Personal\"}}\n" > "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"; printf "PERSONAL SCREEN\n" > "$HOME/.config/omarchy/branding/screensaver.txt"; cp "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc" /tmp/menu-before; cp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/screen-before; cp "$HOME/.config/omarchy/shell.json" /tmp/shell-before; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; cmp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/screen-before; grep -q personal.test "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"; pacman -Q omarchy; printf "%s\n" omarchy | sudo -S -p "" sh -c "printf '\''%s\\n'\'' '\''omarchy ALL=(ALL:ALL) NOPASSWD: ALL'\'' > /etc/sudoers.d/pwn-vm-test; chmod 440 /etc/sudoers.d/pwn-vm-test"; export OMARCHY_PATH=/usr/share/omarchy TERM=xterm-256color; script -qefc "omarchy update -y" /dev/null </dev/null >/tmp/pwn-update.log 2>&1 || { tail -30 /tmp/pwn-update.log; exit 1; }; pacman -Q omarchy; cmp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/screen-before; grep -q personal.test "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only --dry-run > /tmp/repeat.log; grep -q "Desktop changes (0)" /tmp/repeat.log; echo PERSONAL_UPDATE_AND_REPEAT_OK'
ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu refresh' >/dev/null
press meta_l-spc
sleep 3
type_text 'about'
sleep 2
capture_console 'post-update-about-search'
press ret
sleep 5
ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.omarchy.about\")"' >/dev/null
echo POST_UPDATE_ABOUT_OPEN_OK
press spc
sleep 2
ssh_guest 'set -eu; "$HOME/.local/bin/pwn" rollback >/tmp/rollback.log; cmp "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc" /tmp/menu-before; cmp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/screen-before; cmp "$HOME/.config/omarchy/shell.json" /tmp/shell-before; echo PERSONAL_UPDATE_ROLLBACK_OK'

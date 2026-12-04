#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk with Nmap}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-pwn-theme-menu-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-theme-menu-new.tar.gz"
ssh_guest 'set -eux; export OMARCHY_PATH=/usr/share/omarchy LANG=C.UTF-8; mkdir /tmp/pwn-theme-menu-new /tmp/pwn-no-led; tar -xzf /tmp/pwn-theme-menu-new.tar.gz -C /tmp/pwn-theme-menu-new; cd /tmp/pwn-theme-menu-new/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-theme-menu-install.log; export XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); printf "#!/bin/sh\nprintf stubbed > /tmp/pwn-keyboard-stub-ran\n" > /tmp/pwn-no-led/omarchy-theme-set-keyboard; chmod +x /tmp/pwn-no-led/omarchy-theme-set-keyboard; marker="$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb"; test -f "$marker"; test ! -L "$marker"; cp -p "$marker" /tmp/pwn-original-keyboard.rgb; trap '"'"'cp -p /tmp/pwn-original-keyboard.rgb "$marker"'"'"' EXIT; : > "$marker"; export PATH=/tmp/pwn-no-led:$PATH OMARCHY_THEME_WAIT=1; "$HOME/.local/bin/pwn" theme set pwn4rchy; test -f /tmp/pwn-keyboard-stub-ran; cp -p /tmp/pwn-original-keyboard.rgb "$marker"; trap - EXIT; test "$(cat "$HOME/.local/state/omarchy/current/theme.name")" = pwn4rchy; grep -qi "#ff3b5c" "$HOME/.local/state/omarchy/current/theme/colors.toml"; echo PWN_THEME_ACTIVE_KEYBOARD_STUB_OK; omarchy menu refresh; omarchy menu summon pwn4rchy.network'
sleep 3
type_text 'Ncat'
sleep 2
capture_console 'ncat-pwn-theme-menu'
press ret
sleep 5
capture_console 'ncat-pwn-theme-terminal'
ssh_guest 'pgrep -u "$(id -u)" -af "[p]wn.py terminal launch ncat"; if pgrep -u "$(id -u)" -x ncat; then exit 1; fi; echo PWN_THEME_NCAT_PROMPT_OK'
type_text ':q'
press ret
sleep 1
press ret
sleep 2

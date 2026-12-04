#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-gui-discovery-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-gui-discovery.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy LANG=C.UTF-8; mkdir /tmp/pwn-gui-discovery; tar -xzf /tmp/pwn-gui-discovery.tar.gz -C /tmp/pwn-gui-discovery; cd /tmp/pwn-gui-discovery/pwn4rchy/tests/manual/gui-package-fixture; makepkg --noconfirm; sudo pacman -U --noconfirm ./aircrack-ng-999-1-any.pkg.tar.zst; cd /tmp/pwn-gui-discovery/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/gui-discovery-install.log; export XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); python3 -c "from pathlib import Path; import sys; sys.path.insert(0,str(Path.home()/\".local/share/pwn4rchy\")); from desktop import parse_menu; m=parse_menu((Path.home()/\".config/omarchy/extensions/omarchy-menu.jsonc\").read_text()); k=\"pwn4rchy.wireless.extra-aircrack.b\"+\"pwn-fixture-gui\".encode().hex(); assert \"launch-extra-gui aircrack pwn-fixture-gui pwn-fixture-gui\" in m[k][\"action\"]; print(\"GENERATED_GUI_ACTION_OK\")"; omarchy menu refresh; omarchy menu summon pwn4rchy.wireless'
sleep 3
type_text 'pwn-fixture-gui'
sleep 2
capture_console 'gui-fixture-menu'
press ret
sleep 5
capture_console 'gui-fixture-open'
ssh_guest 'set -eu; export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); test "$(cat "$XDG_RUNTIME_DIR/pwn-fixture-gui.marker")" = from-desktop; hyprctl -j clients | python3 -c "import json,sys; clients=json.load(sys.stdin); assert any(x.get(\"title\")==\"PwnFixture\" for x in clients),clients; print(\"GUI_FIXTURE_WINDOW_AND_DESKTOP_ENV_OK\")"'

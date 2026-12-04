#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_FULL_PARENT_DISK:?Set a stopped VM disk with the full catalog installed}"
: "${PWN_FULL_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_FULL_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_FULL_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-catalog-gui-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-gui.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-gui; tar -xzf /tmp/pwn-gui.tar.gz -C /tmp/pwn-gui; cd /tmp/pwn-gui/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-gui-install.log; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; echo VM_OUTBOUND_NEW_CONNECTIONS_BLOCKED; export LANG=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy menu refresh'
if [[ ${PWN_SKIP_CLI:-false} != true ]]; then
  ssh_guest 'cd /tmp/pwn-gui/pwn4rchy; python3 tests/manual/catalog-retry-vm.py'
fi
for item in ${PWN_GUI_ITEMS:-ghex keepassxc wireshark cutter ghidra}; do
  case "$item" in
    ghex) category=forensics; query='GHex editor'; pattern='ghex' ;;
    keepassxc) category=crypto; query='KeePassXC'; pattern='keepassxc' ;;
    wireshark) category=network; query='Wireshark'; pattern='wireshark' ;;
    cutter) category=reverse; query='Cutter'; pattern='cutter' ;;
    ghidra) category=reverse; query='Ghidra'; pattern='ghidra' ;;
    zap) category=web; query='OWASP ZAP'; pattern='zap' ;;
    electrum) category=stealth; query='Electrum wallet'; pattern='electrum' ;;
    tor-browser) category=privacy; query='Tor Browser'; pattern='tor' ;;
    *) echo "Unsupported GUI test: $item" >&2; exit 1 ;;
  esac
  ssh_guest "export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; omarchy menu summon pwn4rchy.$category" >/dev/null
  sleep 2
  type_text "$query"
  sleep 2
  press ret
  sleep 8
  capture_console "$item-launched"
  if ssh_guest "export XDG_RUNTIME_DIR=/run/user/\$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=\$(ls \"\$XDG_RUNTIME_DIR/hypr\" | head -1); hyprctl clients -j | jq -e 'any(.[]; (.class | ascii_downcase | contains(\"$pattern\")))'" >/dev/null; then
    echo "GUI_WINDOW_OBSERVED $item"
    # Omarchy 4.5.0-3 binds SUPER+Q to the native close-window action.
    press meta_l-q
    sleep 2
    if ssh_guest "export XDG_RUNTIME_DIR=/run/user/\$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=\$(ls \"\$XDG_RUNTIME_DIR/hypr\" | head -1); hyprctl clients -j | jq -e 'any(.[]; (.class | ascii_downcase | contains(\"$pattern\")))'" >/dev/null; then
      echo "GUI_WINDOW_REMAINS $item"
    else
      echo "GUI_WINDOW_CLOSED $item"
    fi
  else
    echo "GUI_WINDOW_NOT_OBSERVED $item"
    ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j' || true
    press esc
  fi
  sleep 2
done

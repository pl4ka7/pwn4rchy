#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-vibe-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; printf "%s\n" omarchy | sudo -S -p "" sh -c "printf '\''%s\\n'\'' '\''omarchy ALL=(ALL:ALL) NOPASSWD: ALL'\'' > /etc/sudoers.d/pwn-vibe-vm; chmod 440 /etc/sudoers.d/pwn-vibe-vm"; mkdir -p /tmp/pwn-vibe; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-vibe; cd /tmp/pwn-vibe/pwn4rchy; omarchy update -y >/tmp/pwn-system-update.log 2>&1 || { tail -60 /tmp/pwn-system-update.log; exit 1; }; test ! -e "$HOME/.config/omarchy/defaults/agent" || cp "$HOME/.config/omarchy/defaults/agent" /tmp/agent-before; python3 tests/manual/confirm-package-pty.py ./install.sh --custom vibe; command -v vibe; vibe --version; "$HOME/.local/bin/pwn" install vibe --dry-run; script -qefc "$HOME/.local/bin/pwn install vibe" /dev/null </dev/null; if test -f /tmp/agent-before; then cmp /tmp/agent-before "$HOME/.config/omarchy/defaults/agent"; else test ! -e "$HOME/.config/omarchy/defaults/agent"; fi; echo VIBE_INSTALL_REPEAT_VERSION_DEFAULT_AGENT_OK'
ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu refresh; omarchy menu summon pwn4rchy.ai'
sleep 3
capture_console "vibe-menu"
type_text "Mistral Vibe"
sleep 2
press ret
sleep 8
capture_console "vibe-launched"
ssh_guest 'pgrep -u "$(id -u)" -af "[v]ibe"; echo VIBE_MENU_PROCESS_OBSERVED'

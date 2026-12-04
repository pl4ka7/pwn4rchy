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
wait_for_ssh 300 failure-profiles-install-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-profiles.tar.gz"
if ! ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-profiles; tar -xzf /tmp/pwn-profiles.tar.gz -C /tmp/pwn-profiles; cd /tmp/pwn-profiles/pwn4rchy; ./install.sh --desktop-only >/tmp/profiles-desktop.log; receipt="$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; cp "$receipt" /tmp/profiles-vibe-before; test ! -f "$HOME/.config/omarchy/defaults/agent" || cp "$HOME/.config/omarchy/defaults/agent" /tmp/profiles-agent-before; : >/tmp/profiles-install-details.log; for profile in profile-network profile-web profile-forensics profile-reverse profile-defensive profile-wireless profile-cloud; do echo "BEGIN $profile" | tee -a /tmp/profiles-install-details.log; "$HOME/.local/bin/pwn" install "$profile" --dry-run | tee -a /tmp/profiles-install-details.log; python3 tests/manual/confirm-package-pty.py "$HOME/.local/bin/pwn" install "$profile" >>/tmp/profiles-install-details.log 2>&1 || { tail -60 /tmp/profiles-install-details.log; exit 1; }; "$HOME/.local/bin/pwn" install "$profile" --dry-run | tee /tmp/profiles-repeat.log; grep -Fx "Packages pending: none" /tmp/profiles-repeat.log; echo "PROFILE_OK $profile" | tee -a /tmp/profiles-install-details.log; done; cmp "$receipt" /tmp/profiles-vibe-before; if test -f /tmp/profiles-agent-before; then cmp /tmp/profiles-agent-before "$HOME/.config/omarchy/defaults/agent"; else test ! -e "$HOME/.config/omarchy/defaults/agent"; fi; echo VIBE_AND_DEFAULT_AGENT_UNCHANGED; for unit in kismet.service podman.socket podman.service; do echo "$unit $(systemctl is-enabled "$unit" 2>/dev/null || true)"; done; echo ALL_SELECTED_PROFILES_OK'; then
  scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$GUEST_USER@127.0.0.1:/tmp/profiles-install-details.log" "$RUN_DIR/" || true
  exit 1
fi
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$GUEST_USER@127.0.0.1:/tmp/profiles-install-details.log" "$RUN_DIR/"

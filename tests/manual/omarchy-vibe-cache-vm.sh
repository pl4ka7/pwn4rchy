#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_VIBE_PARENT_DISK:?Set a stopped VM disk with uv installed}"
: "${PWN_VIBE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_VIBE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_VIBE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-vibe-cache-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-cache.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; /usr/bin/uv tool uninstall mistral-vibe; mkdir /tmp/pwn-cache-candidate; tar -xzf /tmp/pwn-cache.tar.gz -C /tmp/pwn-cache-candidate; cd /tmp/pwn-cache-candidate/pwn4rchy; python3 tests/manual/confirm-package-pty.py ./install.sh --custom vibe; vibe --version; cat "$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; /usr/bin/uv tool upgrade mistral-vibe; vibe --version; echo PINNED_WHEEL_UPGRADE_OK; /usr/bin/uv tool install --python /usr/bin/python3 mistral-vibe; cat "$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; vibe --version; echo UPSTREAM_INSTALL_REPOINT_OK'

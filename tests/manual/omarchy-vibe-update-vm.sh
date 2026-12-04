#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_VIBE_PARENT_DISK:?Set a stopped VM disk with Vibe installed}"
: "${PWN_VIBE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
qemu-img create -f qcow2 -F qcow2 -b "$PWN_VIBE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_VIBE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-vibe-update-boot
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; vibe --version; /usr/bin/uv tool list; printf "RECEIPT_BEGIN\n"; cat "$HOME/.local/share/uv/tools/mistral-vibe/uv-receipt.toml"; printf "RECEIPT_END\n"; set +e; /usr/bin/uv tool upgrade mistral-vibe; status=$?; set -e; echo "UV_UPGRADE_EXIT=$status"; vibe --version; exit "$status"'

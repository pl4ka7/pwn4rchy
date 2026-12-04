#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_VIBE_PARENT_DISK:?Set a stopped VM disk with uv installed}"
: "${PWN_VIBE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_VIBE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_VIBE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-vibe-url-boot
ssh_guest 'set -eu; export UV_TOOL_DIR=/tmp/vibe-url-test/tools UV_TOOL_BIN_DIR=/tmp/vibe-url-test/bin UV_CACHE_DIR=/tmp/vibe-url-test/cache; url="https://files.pythonhosted.org/packages/39/79/9707f4ccb7326655f37d166024284024ea6ff187cc59c3b488b623a158c0/mistral_vibe-3.2.0-cp312-abi3-manylinux_2_28_x86_64.whl"; if /usr/bin/uv tool install --python /usr/bin/python3 "$url#sha256=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" >/tmp/vibe-bad-hash.log 2>&1; then echo BAD_HASH_ACCEPTED; exit 1; fi; cat /tmp/vibe-bad-hash.log; echo BAD_HASH_REJECTED; /usr/bin/uv tool install --python /usr/bin/python3 "$url#sha256=9dcc7cce94405869af50c3f8ea2f7026ef71425000314379f9d01119ba6f1bb8"; "$UV_TOOL_BIN_DIR/vibe" --version; cat "$UV_TOOL_DIR/mistral-vibe/uv-receipt.toml"; /usr/bin/uv tool upgrade mistral-vibe; "$UV_TOOL_BIN_DIR/vibe" --version; echo REMOTE_HASH_UPGRADE_OK'

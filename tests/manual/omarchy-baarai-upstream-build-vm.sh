#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
: "${PWN_BAARAI_SOURCE_ARCHIVE:?Set the recorded v0.7.1 git archive}"
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-baarai-build-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_BAARAI_SOURCE_ARCHIVE" "$GUEST_USER@127.0.0.1:/tmp/pwn-baarai-v071-source.tar"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$SCRIPT_DIR/baarai-upstream-build-guest-vm.sh" "$GUEST_USER@127.0.0.1:/tmp/pwn-baarai-guest-test.sh"
ssh_guest 'bash /tmp/pwn-baarai-guest-test.sh'

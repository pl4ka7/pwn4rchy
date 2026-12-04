#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-baarai-adapter-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-baarai-candidate.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$SCRIPT_DIR/baarai-adapter-guest-vm.sh" "$GUEST_USER@127.0.0.1:/tmp/pwn-baarai-adapter.sh"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-baarai-adapter; tar -xzf /tmp/pwn-baarai-candidate.tar.gz -C /tmp/pwn-baarai-adapter; cd /tmp/pwn-baarai-adapter/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-baarai-desktop.log; bash /tmp/pwn-baarai-adapter.sh'

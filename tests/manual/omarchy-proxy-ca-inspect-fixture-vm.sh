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
wait_for_ssh 300 failure-proxy-ca-inspect-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-proxy-ca-inspect.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-proxy-ca-inspect; tar -xzf /tmp/pwn-proxy-ca-inspect.tar.gz -C /tmp/pwn-proxy-ca-inspect; cd /tmp/pwn-proxy-ca-inspect/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/proxy-ca-inspect-install.log; python3 tests/manual/proxy-ca-inspect-fixture-vm.py'

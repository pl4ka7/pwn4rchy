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
wait_for_ssh 300 failure-dns-fixture-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-dns.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-dns; tar -xzf /tmp/pwn-dns.tar.gz -C /tmp/pwn-dns; cd /tmp/pwn-dns/pwn4rchy; ./install.sh --desktop-only >/tmp/dns-desktop.log; bash tests/manual/dns-guest-vm.sh'

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_FAILED_DISK:?Set a stopped diagnostic VM disk}"
: "${PWN_FAILED_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_FAILED_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_FAILED_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-dns-inspect-boot
ssh_guest 'set -u; echo DNS_FIXTURE_LOG; cat /tmp/pwn-dns-fixture.log; echo RESOLVER_STATE; ls -l /etc/resolv.conf; readlink /etc/resolv.conf || true; if test -e /tmp/pwn-dns/original-resolv.conf || test -L /tmp/pwn-dns/original-resolv.conf; then echo BACKUP_STILL_PRESENT; else echo BACKUP_MOVED_OR_ABSENT; fi; echo DNS_INSPECTION_FINISHED'

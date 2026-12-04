#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-remmina-inventory-boot
ssh_guest 'if pacman -Q remmina >/dev/null 2>&1; then echo REMMINA_PACKAGE_INSTALLED; pacman -Q remmina; else echo REMMINA_PACKAGE_ABSENT; fi; if command -v remmina >/dev/null 2>&1; then echo REMMINA_EXECUTABLE_PRESENT; else echo REMMINA_EXECUTABLE_ABSENT; fi; if compgen -G "/var/cache/pacman/pkg/remmina-*.pkg.tar.zst" >/dev/null; then echo REMMINA_ARCHIVE_CACHED; else echo REMMINA_ARCHIVE_NOT_CACHED; fi'

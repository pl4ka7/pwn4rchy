#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_FULL_PARENT_DISK:?Set a stopped VM disk with the full catalog}"
: "${PWN_FULL_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_FULL_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_FULL_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-afl-fixture-boot
ssh_guest 'set +e; export LC_ALL=C; pacman -Q afl++ clang llvm llvm-libs compiler-rt; command -v clang; readlink -f "$(command -v clang)"; clang --version; /usr/bin/afl-cc --version; ls -l /usr/lib/afl/SanitizerCoveragePCGUARD.so; ldd /usr/lib/afl/SanitizerCoveragePCGUARD.so; pacman -Qkk afl++ clang llvm-libs 2>&1 | tail -15; exit 0'

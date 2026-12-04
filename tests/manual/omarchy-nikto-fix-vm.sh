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
wait_for_ssh 300 failure-nikto-fix-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-nikto.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-nikto; tar -xzf /tmp/pwn-nikto.tar.gz -C /tmp/pwn-nikto; cd /tmp/pwn-nikto/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-desktop.log; pacman -Q nikto; if pacman -Q perl-xml-writer; then echo XML_WRITER_ALREADY_INSTALLED; exit 1; fi; if "$HOME/.local/bin/pwn" launch nikto -- --help >/tmp/nikto-missing.log 2>&1; then echo MISSING_DEPENDENCY_NOT_REJECTED; exit 1; fi; cat /tmp/nikto-missing.log; python3 tests/manual/confirm-package-pty.py "$HOME/.local/bin/pwn" install nikto; pacman -Q perl-xml-writer; "$HOME/.local/bin/pwn" launch nikto -- --help >/tmp/nikto-help.log 2>&1; head -15 /tmp/nikto-help.log; "$HOME/.local/bin/pwn" install nikto --dry-run; echo NIKTO_DEPENDENCY_AND_HELP_OK'

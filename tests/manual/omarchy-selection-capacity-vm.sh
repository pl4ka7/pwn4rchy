#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-selection-capacity-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-selection-capacity.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-selection-capacity; tar -xzf /tmp/pwn-selection-capacity.tar.gz -C /tmp/pwn-selection-capacity; cd /tmp/pwn-selection-capacity/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-selection-desktop.log; python3 tests/manual/selection-capacity-fixture-vm.py'

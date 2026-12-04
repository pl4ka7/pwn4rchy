#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-builder-signed-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-builder-signed.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-builder-signed; tar -xzf /tmp/pwn-builder-signed.tar.gz -C /tmp/pwn-builder-signed; cd /tmp/pwn-builder-signed/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-builder-desktop.log; printf "omarchy\n" | sudo -S -p "" nft add table inet pwn_builder_only; printf "omarchy\n" | sudo -S -p "" nft add chain inet pwn_builder_only output "{ type filter hook output priority -5; policy accept; }"; printf "omarchy\n" | sudo -S -p "" nft add rule inet pwn_builder_only output ct state new ip daddr != 127.0.0.0/8 drop; printf "omarchy\n" | sudo -S -p "" nft add rule inet pwn_builder_only output ct state new ip6 daddr != ::1 drop; python3 tests/manual/release-builder-signed-fixture-vm.py'

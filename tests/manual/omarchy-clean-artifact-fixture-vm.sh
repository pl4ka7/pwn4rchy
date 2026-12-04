#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-clean-artifact-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-clean-artifact.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-clean-artifact; tar -xzf /tmp/pwn-clean-artifact.tar.gz -C /tmp/pwn-clean-artifact; cd /tmp/pwn-clean-artifact/pwn4rchy; printf "omarchy\n" | sudo -S -p "" nft add table inet pwn_vm_only; printf "omarchy\n" | sudo -S -p "" nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; printf "omarchy\n" | sudo -S -p "" nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; printf "omarchy\n" | sudo -S -p "" nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; printf "NODE_PATH=%s\n" "$(command -v node || true)"; if [ -e /usr/bin/node ]; then echo SYSTEM_NODE_PRESENT; else echo SYSTEM_NODE_ABSENT; fi; python3 -m unittest discover -s tests -p "test_*.py" >/tmp/pwn-artifact-tests.log 2>&1 || { cat /tmp/pwn-artifact-tests.log; exit 1; }; tail -n 8 /tmp/pwn-artifact-tests.log; python3 tests/manual/clean-artifact-fixture-vm.py'

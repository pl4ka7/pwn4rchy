#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-fresh-guard
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" apply; test "$(plymouth-set-default-theme)" = pwn4rchy; sudo touch /boot/pwn4rchy-vm-personal; if sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback >/tmp/efi-guard.log 2>&1; then echo UNEXPECTED_EFI_ROLLBACK; exit 1; fi; grep -F "EFI files changed after installation" /tmp/efi-guard.log; sudo test -f /boot/pwn4rchy-vm-personal; sudo rm /boot/pwn4rchy-vm-personal; sudo cp -p /etc/plymouth/plymouthd.conf /tmp/pwn-config-before-edit; printf "\n# personal change\n" | sudo tee -a /etc/plymouth/plymouthd.conf >/dev/null; if sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback >/tmp/config-guard.log 2>&1; then echo UNEXPECTED_CONFIG_ROLLBACK; exit 1; fi; grep -F "Plymouth configuration changed after installation" /tmp/config-guard.log; sudo grep -q "personal change" /etc/plymouth/plymouthd.conf; sudo cp -p /tmp/pwn-config-before-edit /etc/plymouth/plymouthd.conf; echo FRESH_CONFLICT_GUARDS_OK'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-fresh-guard-reboot
ssh_guest 'set -eu; test "$(plymouth-set-default-theme)" = pwn4rchy; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback; test "$(plymouth-set-default-theme)" = omarchy; echo FRESH_ROLLBACK_OK'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-fresh-guard-rollback-reboot
ssh_guest 'test "$(plymouth-set-default-theme)" = omarchy; echo FRESH_ROLLBACK_REBOOT_OK'

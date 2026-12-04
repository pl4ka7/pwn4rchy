#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set OMARCHY_ISO_CHECKOUT to the Omarchy ISO test checkout}"
: "${PWN_PACKAGE:?Set PWN_PACKAGE to the development tarball}"
: "${PWN_LEGACY_FIXTURE:?Set PWN_LEGACY_FIXTURE to the exact legacy theme tarball}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-migration-start
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_LEGACY_FIXTURE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-legacy-plymouth.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/desktop.log; printf "%s\n" omarchy | sudo -S -p "" sed -i "s/plymouthd --mode=boot/plymouthd --ignore-serial-consoles --mode=boot/" /usr/lib/initcpio/hooks/plymouth; printf "%s\n" omarchy | sudo -S -p "" sh -c "mkdir -p /usr/share/plymouth/themes/pwn4rchy && tar -xzf /tmp/pwn4rchy-legacy-plymouth.tar.gz -C /usr/share/plymouth/themes/pwn4rchy"; sudo plymouth-set-default-theme pwn4rchy; sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" check | grep "Pwn4rchy theme files: previous-known"; sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" apply; sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" check | grep "Pwn4rchy theme files: current"; sudo touch /boot/pwn4rchy-vm-user-change; if sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback >/tmp/guard.log 2>&1; then echo GUARD_FAILED; exit 1; fi; grep "EFI files changed" /tmp/guard.log; sudo test -f /boot/pwn4rchy-vm-user-change; sudo rm /boot/pwn4rchy-vm-user-change; echo MIGRATION_AND_GUARD_OK'
rm -f "$RUN_DIR"/success-boot-luks-prompt*.png
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-migration-reboot
shot=$(ls -t "$RUN_DIR"/success-boot-luks-prompt*.png | head -1)
cp "$shot" "$RUN_DIR/pwn-palette-unlock.png"
ssh_guest 'set -eu; test "$(plymouth-set-default-theme)" = pwn4rchy; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback; sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" check | grep "Pwn4rchy theme files: previous-known"; echo ROLLBACK_OK'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-migration-rollback-reboot
ssh_guest 'test "$(plymouth-set-default-theme)" = pwn4rchy; echo ROLLBACK_REBOOT_OK'

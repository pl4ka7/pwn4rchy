#!/usr/bin/env bash
# Use only a disposable VM and a supplied legacy theme fixture.
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
: "${PWN_LEGACY_FIXTURE:?Set the previous theme fixture archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-custom-theme
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_LEGACY_FIXTURE" "$GUEST_USER@127.0.0.1:/tmp/pwn-fixture.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; printf "%s\n" omarchy | sudo -S -p "" sh -c "mkdir -p /usr/share/plymouth/themes/pwn4rchy; tar -xzf /tmp/pwn-fixture.tar.gz -C /usr/share/plymouth/themes/pwn4rchy; printf custom >> /usr/share/plymouth/themes/pwn4rchy/logo.png"; sudo plymouth-set-default-theme pwn4rchy; sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" check | grep -F "Pwn4rchy theme files: unrecognized"; sudo sha256sum /usr/share/plymouth/themes/pwn4rchy/logo.png /etc/plymouth/plymouthd.conf > /tmp/custom-before; sudo sh -c "find /boot -type f -print0 | sort -z | xargs -0 -r sha256sum" > /tmp/boot-before; if sudo python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" apply >/tmp/reject.log 2>&1; then echo UNEXPECTED_CUSTOM_APPLY; exit 1; fi; grep -F "existing or modified theme owns" /tmp/reject.log; sudo sha256sum /usr/share/plymouth/themes/pwn4rchy/logo.png /etc/plymouth/plymouthd.conf > /tmp/custom-after; sudo sh -c "find /boot -type f -print0 | sort -z | xargs -0 -r sha256sum" > /tmp/boot-after; cmp /tmp/custom-before /tmp/custom-after; cmp /tmp/boot-before /tmp/boot-after; test "$(plymouth-set-default-theme)" = pwn4rchy; test -z "$(sudo find /var/lib/pwn4rchy-boot -name status.json -print -quit)"; echo CUSTOM_THEME_REJECTED_UNCHANGED_OK'

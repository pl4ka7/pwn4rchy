#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_OLD_PACKAGE:?Set the earlier development archive}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-branding-upgrade
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_OLD_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-old.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-new.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/old /tmp/new; tar -xzf /tmp/pwn-old.tar.gz -C /tmp/old; tar -xzf /tmp/pwn-new.tar.gz -C /tmp/new; cd /tmp/old/pwn4rchy; ./install.sh --desktop-only >/tmp/old-install.log; target="$HOME/.config/omarchy/branding/screensaver.txt"; baseline="$HOME/.local/share/pwn4rchy/branding-baseline/screensaver.txt"; cmp "$target" desktop/branding/screensaver.txt; cmp "$target" "$baseline"; cd /tmp/new/pwn4rchy; ./install.sh --desktop-only >/tmp/new-install.log; cmp "$target" desktop/branding/screensaver.txt; cmp "$target" "$baseline"; "$HOME/.local/bin/pwn" rollback >/tmp/new-rollback.log; cmp "$target" /tmp/old/pwn4rchy/desktop/branding/screensaver.txt; cmp "$target" "$baseline"; echo BRANDING_UPGRADE_ROLLBACK_OK; printf "\n# personal change\n" >> "$target"; cp "$target" /tmp/custom-branding; ./install.sh --desktop-only >/tmp/custom-install.log; cmp "$target" /tmp/custom-branding; cmp "$baseline" /tmp/old/pwn4rchy/desktop/branding/screensaver.txt; echo BRANDING_PERSONAL_EDIT_PRESERVED_OK'

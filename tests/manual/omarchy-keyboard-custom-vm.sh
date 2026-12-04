#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_OLD_PACKAGE:?Set the earlier development archive}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-keyboard-custom
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_OLD_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-old.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-new.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/old /tmp/new; tar -xzf /tmp/pwn-old.tar.gz -C /tmp/old; tar -xzf /tmp/pwn-new.tar.gz -C /tmp/new; cd /tmp/old/pwn4rchy; ./install.sh --desktop-only >/tmp/old-install.log; target="$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb"; printf "#123456\n" > "$target"; cp "$target" /tmp/personal-keyboard; cd /tmp/new/pwn4rchy; ./install.sh --desktop-only >/tmp/new-install.log; cmp "$target" /tmp/personal-keyboard; test ! -e "$HOME/.local/share/pwn4rchy/theme-baseline/keyboard.rgb"; echo PERSONAL_KEYBOARD_RGB_PRESERVED_OK'

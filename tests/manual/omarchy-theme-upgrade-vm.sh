#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-theme-upgrade
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install-v1.log; target="$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"; baseline="$HOME/.local/share/pwn4rchy/theme-baseline/colors.toml"; cp "$target" /tmp/theme-v1; cmp "$target" "$baseline"; sed -i "s/#ff3b5c/#ee3b5c/g" desktop/theme/colors.toml; ./install.sh --desktop-only >/tmp/install-v2.log; cmp "$target" desktop/theme/colors.toml; cmp "$baseline" "$target"; "$HOME/.local/bin/pwn" rollback >/tmp/rollback-v2.log; cmp "$target" /tmp/theme-v1; cmp "$baseline" /tmp/theme-v1; echo THEME_UPGRADE_AND_ROLLBACK_OK; ./install.sh --desktop-only >/tmp/install-v2-again.log; printf "\n# user customization\n" >> "$target"; sed -i "s/#ee3b5c/#dd3b5c/g" desktop/theme/colors.toml; ./install.sh --desktop-only >/tmp/install-v3.log; grep -q "# user customization" "$target"; grep -q "#ee3b5c" "$target"; if "$HOME/.local/bin/pwn" rollback >/tmp/rollback-custom.log 2>&1; then echo UNEXPECTED_ROLLBACK_SUCCESS; exit 1; fi; grep -q "Rollback found later edits" /tmp/rollback-custom.log; grep -q "# user customization" "$target"; echo THEME_USER_EDIT_PRESERVED_OK'

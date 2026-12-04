#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-desktop-reboot-start
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-desktop-reboot.tar.gz"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir "$HOME/pwn-reboot-fixture"; tar -xzf /tmp/pwn-desktop-reboot.tar.gz -C "$HOME/pwn-reboot-fixture"; cd "$HOME/pwn-reboot-fixture/pwn4rchy"; python3 tests/manual/clean-artifact-fixture-vm.py; sha256sum "$HOME/.local/bin/pwn" "$HOME/.local/share/pwn4rchy/pwn.py" "$HOME/.local/share/pwn4rchy/signed_archive.py" "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc" "$HOME/.config/hypr/bindings.lua" > "$HOME/pwn-reboot-fixture/before.sha256"; cat /proc/sys/kernel/random/boot_id > "$HOME/pwn-reboot-fixture/boot-id"'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-desktop-reboot-return
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; test "$(cat /proc/sys/kernel/random/boot_id)" != "$(cat "$HOME/pwn-reboot-fixture/boot-id")"; sha256sum -c "$HOME/pwn-reboot-fixture/before.sha256"; grep -q personal-clean-fixture "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"; "$HOME/.local/bin/pwn" tools --catalog --json >/tmp/pwn-reboot-catalog.json; cd "$HOME/pwn-reboot-fixture/pwn4rchy"; ./install.sh --desktop-only --dry-run > /tmp/pwn-reboot-dry-run.log; grep -F "Desktop changes (0):" /tmp/pwn-reboot-dry-run.log; echo DESKTOP_REBOOT_PRESERVES_OBSERVED_STATE_OK'

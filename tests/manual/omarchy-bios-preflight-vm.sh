#!/usr/bin/env bash
# Installs a disposable BIOS VM base only if a base is not already present.
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
export OMARCHY_INTEGRATION_FIRMWARE=bios
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
if ! base_image_ready; then
  if [[ -e $BASE_DISK || -e $BASE_DISK.building ]]; then
    echo "Existing incomplete BIOS base; preserving it for review" >&2
    exit 1
  fi
  install_phase
fi
start_vm_from_base
wait_for_ssh 300 failure-bios-preflight
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; test ! -d /sys/firmware/efi; test "$(uname -m)" = x86_64; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; before=$(plymouth-set-default-theme); if python3 /tmp/pwn-check/pwn4rchy/boot/install-theme.py check >/tmp/bios-check.log 2>&1; then echo UNEXPECTED_PREFLIGHT_SUCCESS; exit 1; fi; grep -F "Boot integration supports x86_64 UEFI Omarchy with Limine." /tmp/bios-check.log; test "$(plymouth-set-default-theme)" = "$before"; test ! -e /usr/share/plymouth/themes/pwn4rchy; echo BIOS_PREFLIGHT_REJECTED_OK
printf "%s\n" omarchy | sudo -S -p "" sh -c "find /boot -type f -print0 | sort -z | xargs -0 -r sha256sum" > /tmp/boot-before.sha256
sudo test ! -e /var/lib/pwn4rchy-boot
for action in apply rollback; do
  if sudo python3 /tmp/pwn-check/pwn4rchy/boot/install-theme.py "$action" >"/tmp/bios-$action.log" 2>&1; then echo "UNEXPECTED_${action}_SUCCESS"; exit 1; fi
  grep -F "Boot integration supports x86_64 UEFI Omarchy with Limine." "/tmp/bios-$action.log"
done
sudo test ! -e /var/lib/pwn4rchy-boot
sudo sh -c "find /boot -type f -print0 | sort -z | xargs -0 -r sha256sum" > /tmp/boot-after.sha256
cmp /tmp/boot-before.sha256 /tmp/boot-after.sha256
test "$(plymouth-set-default-theme)" = "$before"
test ! -e /usr/share/plymouth/themes/pwn4rchy
echo BIOS_APPLY_ROLLBACK_REJECTED_NO_BOOT_STATE_OK'

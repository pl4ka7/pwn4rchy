#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-sddm-login-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; printf "%s\n" omarchy | sudo -S -p "" -v; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; test -f /etc/sddm.conf.d/autologin.conf; sudo cp -a /etc/sddm.conf.d/autologin.conf /tmp/sddm-autologin-before; sudo test ! -e /usr/share/sddm/themes/pwn4rchy; sudo test ! -e /etc/sddm.conf.d/zz-pwn4rchy-vm.conf; sudo cp -a /tmp/pwn-check/pwn4rchy/desktop/sddm/pwn4rchy /usr/share/sddm/themes/pwn4rchy; sudo chown -R root:root /usr/share/sddm/themes/pwn4rchy; printf "[Theme]\nCurrent=pwn4rchy\n" | sudo tee /etc/sddm.conf.d/zz-pwn4rchy-vm.conf >/dev/null; sudo sed -i "s/^User=.*/User=/" /etc/sddm.conf.d/autologin.conf; echo SDDM_VM_CONFIGURED'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl restart sddm' || true
sleep 12
ssh_guest 'set -eu; systemctl is-active --quiet sddm; pgrep -f "[s]ddm-greeter-qt6" >/dev/null; echo REAL_SDDM_GREETER_RUNNING'
capture_console "sddm-pwn-real-login"
type_text "wrongtest"
press ret
sleep 5
ssh_guest 'set -eu; pgrep -f "[s]ddm-greeter-qt6" >/dev/null; echo WRONG_PASSWORD_STAYED_AT_GREETER'
capture_console "sddm-pwn-rejected-password"
type_text "$GUEST_PASSWORD"
press ret
sleep 12
ssh_guest 'set -eu; pgrep -u "$(id -u)" -x Hyprland >/dev/null; echo REAL_PASSWORD_LOGIN_OK; printf "%s\n" omarchy | sudo -S -p "" sh -c "cp -a /tmp/sddm-autologin-before /etc/sddm.conf.d/autologin.conf && rm /etc/sddm.conf.d/zz-pwn4rchy-vm.conf && rm -r /usr/share/sddm/themes/pwn4rchy"'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl restart sddm' || true
sleep 12
ssh_guest 'set -eu; cmp /tmp/sddm-autologin-before /etc/sddm.conf.d/autologin.conf; test ! -e /etc/sddm.conf.d/zz-pwn4rchy-vm.conf; test ! -e /usr/share/sddm/themes/pwn4rchy; pgrep -u "$(id -u)" -x Hyprland >/dev/null; echo SDDM_VM_RESTORE_AUTOLOGIN_OK'

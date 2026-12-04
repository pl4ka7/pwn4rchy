#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-sddm-installer-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; printf "%s\n" omarchy | sudo -S -p "" sh -c "printf '\''%s\\n'\'' '\''omarchy ALL=(ALL:ALL) NOPASSWD: ALL'\'' > /etc/sudoers.d/pwn-sddm-vm; chmod 440 /etc/sudoers.d/pwn-sddm-vm"; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; sudo cp -a /etc/sddm.conf.d/autologin.conf /tmp/sddm-auto-before; sudo sed -i "s/^User=.*/User=/" /etc/sddm.conf.d/autologin.conf; cp /etc/sddm.conf.d/autologin.conf /tmp/sddm-auto-disabled; sudo sh -c "sha256sum /boot/limine.conf /boot/EFI/Linux/*.efi" > /tmp/boot-before; "$HOME/.local/bin/pwn" login check; script -qefc "$HOME/.local/bin/pwn login apply" /dev/null </dev/null; script -qefc "$HOME/.local/bin/pwn login apply" /dev/null </dev/null | grep -q "already installed"; cmp /tmp/sddm-auto-disabled /etc/sddm.conf.d/autologin.conf; sudo sha256sum -c /tmp/boot-before; echo SDDM_INSTALL_REPEAT_NO_BOOT_OK'
ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu refresh; omarchy menu summon pwn4rchy.login'
sleep 3
capture_console "sddm-menu"
type_text "Check login theme"
sleep 2
press ret
sleep 4
capture_console "sddm-check-launched"
tesseract "$RUN_DIR/sddm-check-launched.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/sddm-check-ocr.txt"
if ! grep -qi 'Theme present' "$RUN_DIR/sddm-check-ocr.txt"; then cat "$RUN_DIR/sddm-check-ocr.txt"; echo SDDM_MENU_CHECK_NOT_OBSERVED; exit 1; fi
echo SDDM_MENU_CHECK_LAUNCHED_OK
press ret
sleep 2
ssh_guest 'sudo systemctl restart sddm' || true
sleep 12
ssh_guest 'set -eu; systemctl is-active --quiet sddm; pgrep -f "[s]ddm-greeter-qt6" >/dev/null; echo REAL_SDDM_GREETER_RUNNING'
capture_console "sddm-installer-real-login"
type_text "wrongtest"
press ret
sleep 5
ssh_guest 'set -eu; pgrep -f "[s]ddm-greeter-qt6" >/dev/null; echo WRONG_PASSWORD_STAYED_AT_GREETER'
type_text "$GUEST_PASSWORD"
press ret
sleep 12
ssh_guest 'set -eu; pgrep -u "$(id -u)" -x Hyprland >/dev/null; echo REAL_PASSWORD_LOGIN_OK; script -qefc "$HOME/.local/bin/pwn login rollback" /dev/null </dev/null; test ! -e /etc/sddm.conf.d/99-pwn4rchy.conf; test ! -e /usr/share/sddm/themes/pwn4rchy; cmp /tmp/sddm-auto-disabled /etc/sddm.conf.d/autologin.conf; sudo sha256sum -c /tmp/boot-before; sudo cp -a /tmp/sddm-auto-before /etc/sddm.conf.d/autologin.conf; echo SDDM_ROLLBACK_NO_BOOT_OK'
ssh_guest 'sudo systemctl restart sddm' || true
sleep 12
ssh_guest 'set -eu; cmp /tmp/sddm-auto-before /etc/sddm.conf.d/autologin.conf; pgrep -u "$(id -u)" -x Hyprland >/dev/null; echo SDDM_ORIGINAL_AUTOLOGIN_OK'

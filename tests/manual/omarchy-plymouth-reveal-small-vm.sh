#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
# Restrict the virtual GPU's initial mode for this isolated run.
eval "$(declare -f start_vm | sed 's/-device virtio-vga/-device virtio-vga,xres=1024,yres=768/')"
# Delay answering the LUKS prompt so the graphical splash has time to appear.
eval "$(declare -f answer_luks_prompt | sed '1s/^answer_luks_prompt/original_answer_luks_prompt/')"
answer_luks_prompt() {
  if original_answer_luks_prompt "$@"; then
    if [[ ${CAPTURE_REVEAL:-0} == 1 ]]; then
      mkdir -p "$RUN_DIR/reveal-frames"
      for i in $(seq -w 0 39); do
        printf '%s %s\n' "$i" "$(date +%s.%N)" >> "$RUN_DIR/reveal-times.txt"
        screendump "$RUN_DIR/reveal-frames/$i.ppm"
        sleep 0.08
      done
      echo REVEAL_SAMPLING_DONE
      CAPTURE_REVEAL=0
    fi
    return 0
  fi
  return 1
}
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-boot-test-start
rm -f "$RUN_DIR"/success-boot-luks-prompt*.png
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/desktop-install.log; printf "%s\n" omarchy | sudo -S -p "" sed -i "s/plymouthd --mode=boot/plymouthd --ignore-serial-consoles --mode=boot/" /usr/lib/initcpio/hooks/plymouth; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" check; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" apply; test "$(plymouth-set-default-theme)" = pwn4rchy; echo PLYMOUTH_APPLY_OK'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
CAPTURE_REVEAL=1
wait_for_ssh 300 failure-pwn-boot-reboot
shot=$(ls -t "$RUN_DIR"/success-boot-luks-prompt*.png | head -1)
cp "$shot" "$RUN_DIR/pwn-plymouth-unlock.png"
capture_console 'pwn-after-boot'
ssh_guest 'set -eu; test "$(plymouth-set-default-theme)" = pwn4rchy; echo PLYMOUTH_REBOOT_OK; printf "%s\n" omarchy | sudo -S -p "" python3 "$HOME/.local/share/pwn4rchy/boot/install-theme.py" rollback; test "$(plymouth-set-default-theme)" = omarchy; echo PLYMOUTH_ROLLBACK_OK'
ssh_guest 'printf "%s\n" omarchy | sudo -S -p "" systemctl reboot' || true
sleep 8
wait_for_ssh 300 failure-pwn-rollback-reboot
shot=$(ls -t "$RUN_DIR"/success-boot-luks-prompt*.png | head -1)
cp "$shot" "$RUN_DIR/omarchy-plymouth-unlock.png"
ssh_guest 'test "$(plymouth-set-default-theme)" = omarchy; echo PLYMOUTH_ROLLBACK_REBOOT_OK'

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-theme-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" tests/manual/terminal-swatches.sh "$GUEST_USER@127.0.0.1:/tmp/terminal-swatches.sh"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log'
ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; omarchy-launch-tui --app-id=org.pwn4rchy.Palette bash /tmp/terminal-swatches.sh >/tmp/palette-launch.log 2>&1 &'
sleep 5
for theme in pwn-initial tokyo pwn-return; do
  case "$theme" in
    tokyo) next=tokyo-night; expected='Tokyo Night' ;;
    pwn-return) next=pwn4rchy; expected=Pwn4rchy ;;
    *) next=; expected=Pwn4rchy ;;
  esac
  if [[ -n $next ]]; then
    ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set '"$next" >/dev/null
    actual=$(ssh_guest 'export OMARCHY_PATH=/usr/share/omarchy; omarchy theme current'); test "$actual" = "$expected"
  fi
  sleep 3
  pid=$(ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -er "[.[] | select(.class == \"org.pwn4rchy.Palette\") | .pid] | if length == 1 then .[0] else error(\"expected one terminal\") end"')
  if [[ -z ${initial_pid:-} ]]; then initial_pid=$pid; else test "$pid" = "$initial_pid"; fi
  capture_console "terminal-$theme"
  tesseract "$RUN_DIR/terminal-$theme.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/terminal-$theme-ocr.txt"
  if ! grep -qi 'TERMINAL PALETTE' "$RUN_DIR/terminal-$theme-ocr.txt"; then cat "$RUN_DIR/terminal-$theme-ocr.txt"; echo "TERMINAL_NOT_OBSERVED $theme"; exit 1; fi
  python - "$RUN_DIR/terminal-$theme.png" "$theme" <<'PY_CHECK'
from PIL import Image
import sys
image = Image.open(sys.argv[1]).convert('RGB')
assert image.size == (1280, 800), image.size
expected = (26, 27, 38) if sys.argv[2] == 'tokyo' else (16, 16, 20)
assert image.getpixel((100, 500)) == expected, (sys.argv[2], image.getpixel((100, 500)))
PY_CHECK
  echo "TERMINAL_RETINT_OK $theme"
done

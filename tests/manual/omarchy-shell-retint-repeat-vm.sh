#!/usr/bin/env bash
# Diagnostic only. Screenshots are classified at a known menu pixel in the 1280x800 VM.
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-shell-retint
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; omarchy menu refresh; omarchy-shell notifications dismissAll' >/dev/null
for iteration in 1 2 3 4; do
  ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set tokyo-night; test "$(omarchy theme current)" = "Tokyo Night"; sleep 4; omarchy theme set pwn4rchy; test "$(omarchy theme current)" = Pwn4rchy; omarchy menu refresh' >/dev/null
  sleep 3
  press meta_l-spc
  sleep 3
  capture_console "menu-$iteration"
  python - "$RUN_DIR/menu-$iteration.png" "$iteration" <<'PY_CHECK'
from PIL import Image
import sys
im = Image.open(sys.argv[1]).convert('RGB')
if im.size != (1280, 800):
    raise SystemExit(f'UNEXPECTED_SCREEN_SIZE {im.size}')
background = im.getpixel((600, 120))
selected = im.getpixel((520, 155))
status = 'PWN' if (background, selected) == ((16, 16, 20), (58, 32, 40)) else 'OTHER'
print(f'ITERATION {sys.argv[2]} background={background} selected={selected} status={status}', flush=True)
PY_CHECK
  press esc
  sleep 2
done

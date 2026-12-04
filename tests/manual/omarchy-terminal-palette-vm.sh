#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-terminal-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" tests/manual/terminal-swatches.sh "$GUEST_USER@127.0.0.1:/tmp/terminal-swatches.sh"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); "$HOME/.local/bin/pwn" theme set pwn4rchy; omarchy-shell notifications dismissAll; omarchy-launch-tui --app-id=org.pwn4rchy.Palette bash /tmp/terminal-swatches.sh >/tmp/palette.log 2>&1 &'
sleep 6
ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.pwn4rchy.Palette\")" >/dev/null; echo TERMINAL_MAPPED_OK'
capture_console "terminal-palette-current"
tesseract "$RUN_DIR/terminal-palette-current.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/terminal-palette-ocr.txt"
grep -qi 'TERMINAL PALETTE' "$RUN_DIR/terminal-palette-ocr.txt"
python - "$RUN_DIR/terminal-palette-current.png" <<'PY_CHECK'
from PIL import Image
import sys
image = Image.open(sys.argv[1]).convert('RGB')
assert image.size == (1280, 800), image.size
crop = image.crop((20, 85, 400, 380))
pixels = {color: count for count, color in crop.getcolors(crop.width * crop.height)}
assert pixels.get((232, 227, 218), 0) > 50, 'brand foreground absent in swatches'
assert pixels.get((255, 59, 92), 0) > 20, 'brand accent absent in swatches'
assert pixels.get((255, 193, 7), 0) == 0, 'old yellow green still visible in swatches'
print('TERMINAL_BRAND_PALETTE_OK')
PY_CHECK

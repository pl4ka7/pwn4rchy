#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set to the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set to the Pwn4rchy development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-category-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn4rchy-development.tar.gz"
ssh_guest 'set -eu; mkdir -p /tmp/pwn-check; tar -xzf /tmp/pwn4rchy-development.tar.gz -C /tmp/pwn-check; cd /tmp/pwn-check/pwn4rchy; ./install.sh --desktop-only >/tmp/pwn-install.log; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set pwn4rchy; omarchy menu refresh; omarchy-shell notifications dismissAll'
for mode in small large; do
  if [[ $mode == small ]]; then width=1024; height=768; scale=1; else width=1920; height=1080; scale=1.5; fi
  ssh_guest "set -eu; export OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/\$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=\$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=\$(ls \"\$XDG_RUNTIME_DIR/hypr\" | head -1); export WAYLAND_DISPLAY=\$(find \"\$XDG_RUNTIME_DIR\" -maxdepth 1 -type s -name 'wayland-[0-9]*' -printf '%f\n' | head -1); hyprctl eval 'hl.monitor({ output = \"Virtual-1\", mode = \"${width}x${height}@60\", position = \"0x0\", scale = ${scale} })'; sleep 3; hyprctl monitors -j | jq -e 'any(.[]; .name == \"Virtual-1\" and .width == ${width} and .height == ${height} and .scale == ${scale})'; omarchy-launch-about >/tmp/about-launch.log 2>&1 &" >/dev/null
  sleep 5
  capture_console "about-$mode"
  tesseract "$RUN_DIR/about-$mode.png" stdout --psm 11 2>/dev/null > "$RUN_DIR/about-$mode-ocr.txt"
  if ! grep -qiE 'hardware|software' "$RUN_DIR/about-$mode-ocr.txt"; then cat "$RUN_DIR/about-$mode-ocr.txt"; echo "ABOUT_NOT_CONFIRMED $mode"; exit 1; fi
  echo "ABOUT_OPEN $mode"
  press spc
  sleep 2
  ssh_guest 'export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy-launch-screensaver force >/tmp/screensaver-launch.log 2>&1 &' >/dev/null
  sleep 6
  if ! ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "any(.[]; .mapped and .class == \"org.omarchy.screensaver\")"' >/dev/null; then
    capture_console "screensaver-failure-$mode"
    ssh_guest 'cat /tmp/screensaver-launch.log; pgrep -af "[o]marchy-screensaver|[t]tfx" || true; export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -r ".[] | [.class, .mapped] | @tsv"'
    echo "SCREENSAVER_NOT_MAPPED $mode"; exit 1
  fi
  ssh_guest 'set -eu; for attempt in 1 2 3 4 5; do pid=$(pgrep -x ttfx | head -1 || true); [ -n "$pid" ] && break; sleep 1; done; test -n "$pid"; tty=$(ps -p "$pid" -o tty= | tr -d " "); test -n "$tty"; set -- $(stty size < "/dev/$tty"); width=$(LC_ALL=C.UTF-8 wc -L < "$HOME/.config/omarchy/branding/screensaver.txt"); printf "SCREEN_TERMINAL rows=%s columns=%s art_columns=%s\n" "$1" "$2" "$width"; test "$width" -le "$2"'
  ssh_guest 'pid=$(pgrep -x ttfx | head -1); tr "\000" " " < "/proc/$pid/cmdline" | tee /tmp/pwn-ttfx-command; grep -q -- "--final-gradient-stops FF3B5C E8E3DA" /tmp/pwn-ttfx-command; echo PALETTE_EFFECT_ACTIVE'
  capture_console "screensaver-$mode"
  if [[ $mode == large ]]; then
    for frame in {1..10}; do sleep 1; capture_console "screensaver-frame-$frame"; done
  fi
  press spc
  sleep 3
  ssh_guest 'export XDG_RUNTIME_DIR=/run/user/$(id -u); export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); hyprctl clients -j | jq -e "all(.[]; .class != \"org.omarchy.screensaver\")"' >/dev/null
  echo "SCREENSAVER_OPEN_AND_EXIT $mode"
done
ssh_guest 'set -eu; export LANG=C.UTF-8 OMARCHY_PATH=/usr/share/omarchy XDG_RUNTIME_DIR=/run/user/$(id -u); export DBUS_SESSION_BUS_ADDRESS=unix:path=$XDG_RUNTIME_DIR/bus; export HYPRLAND_INSTANCE_SIGNATURE=$(ls "$XDG_RUNTIME_DIR/hypr" | head -1); export WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -type s -name "wayland-[0-9]*" -printf "%f\n" | head -1); omarchy theme set tokyo-night; omarchy-launch-screensaver force >/tmp/other-launch.log 2>&1 &'
sleep 6
ssh_guest 'set -eu; pid=$(pgrep -x ttfx | head -1); tr "\000" " " < "/proc/$pid/cmdline" | tee /tmp/other-ttfx; grep -q -- "--random-effect" /tmp/other-ttfx; echo OTHER_THEME_NATIVE_RANDOM_OK'
press spc

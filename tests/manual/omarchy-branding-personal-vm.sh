#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO repository checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-personal-branding
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn.tar.gz"
ssh_guest 'set -eu
mkdir -p /tmp/pwn-check "$HOME/.config/omarchy/extensions" "$HOME/.config/omarchy/themes/pwn4rchy" "$HOME/.config/omarchy/branding" /tmp/personal
 tar -xzf /tmp/pwn.tar.gz -C /tmp/pwn-check
printf "{\"personal.test\":{\"label\":\"Personal\"}}\n" > "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"
printf "# personal palette\n" > "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml"
printf "%s\n" "-- personal theme configuration" > "$HOME/.config/omarchy/themes/pwn4rchy/hyprland.lua"
printf "#123456\n" > "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb"
printf "PERSONAL ABOUT\n" > "$HOME/.config/omarchy/branding/about.txt"
printf "PERSONAL SCREEN\n" > "$HOME/.config/omarchy/branding/screensaver.txt"
cp "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc" /tmp/personal/menu
cp "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml" /tmp/personal/colors
cp "$HOME/.config/omarchy/themes/pwn4rchy/hyprland.lua" /tmp/personal/hyprland
cp "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb" /tmp/personal/keyboard
cp "$HOME/.config/omarchy/branding/about.txt" /tmp/personal/about
cp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/personal/screen
cp "$HOME/.config/omarchy/shell.json" /tmp/personal/shell
cd /tmp/pwn-check/pwn4rchy
./install.sh --desktop-only >/tmp/personal-install.log
for pair in "colors.toml:colors" "keyboard.rgb:keyboard" "hyprland.lua:hyprland"; do source=${pair%%:*}; expected=${pair#*:}; cmp "$HOME/.config/omarchy/themes/pwn4rchy/$source" "/tmp/personal/$expected"; done
test -x "$HOME/.local/share/pwn4rchy/screensaver/ttfx"
cmp "$HOME/.config/omarchy/branding/about.txt" /tmp/personal/about
cmp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/personal/screen
grep -q personal.test "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc"
./install.sh --desktop-only --dry-run > /tmp/personal-repeat.log
grep -q "Desktop changes (0)" /tmp/personal-repeat.log
echo PERSONAL_BRANDING_INSTALL_REPEAT_OK
"$HOME/.local/bin/pwn" rollback >/tmp/personal-rollback.log
cmp "$HOME/.config/omarchy/extensions/omarchy-menu.jsonc" /tmp/personal/menu
cmp "$HOME/.config/omarchy/shell.json" /tmp/personal/shell
cmp "$HOME/.config/omarchy/themes/pwn4rchy/colors.toml" /tmp/personal/colors
cmp "$HOME/.config/omarchy/themes/pwn4rchy/hyprland.lua" /tmp/personal/hyprland
test ! -e "$HOME/.local/share/pwn4rchy/screensaver/ttfx"
cmp "$HOME/.config/omarchy/themes/pwn4rchy/keyboard.rgb" /tmp/personal/keyboard
cmp "$HOME/.config/omarchy/branding/about.txt" /tmp/personal/about
cmp "$HOME/.config/omarchy/branding/screensaver.txt" /tmp/personal/screen
echo PERSONAL_BRANDING_ROLLBACK_OK'

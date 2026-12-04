#!/usr/bin/env bash
# Exercises copies of Omarchy keyboard backends with synthetic paths and executables.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
case_dir=$(mktemp -d)
trap 'rm -rf "$case_dir"' EXIT
mkdir -p "$case_dir/bin" "$case_dir/home/.local/state/omarchy/current/theme"
cat > "$case_dir/bin/omarchy-cmd-present" <<'STUB'
#!/bin/sh
exit 0
STUB
for name in asusctl qmk_hid; do
  cat > "$case_dir/bin/$name" <<'STUB'
#!/bin/sh
printf '%s\n' "${0##*/} $*" >> "$PWN_TEST_RGB_LOG"
STUB
done
chmod +x "$case_dir/bin/"*
# Copies substitute only the home-directory reference; packaged files stay untouched.
for name in omarchy-theme-set-keyboard-asus-rog omarchy-theme-set-keyboard-f16; do
  sed 's/\$HOME/\$PWN_TEST_HOME/g' "/usr/share/omarchy/bin/$name" > "$case_dir/bin/$name"
  chmod +x "$case_dir/bin/$name"
done
export PWN_TEST_HOME="$case_dir/home" PWN_TEST_RGB_LOG="$case_dir/calls.log"
theme="$PWN_TEST_HOME/.local/state/omarchy/current/theme/keyboard.rgb"
printf '#ff3b5c\n' > "$theme"
env PATH="$case_dir/bin:/usr/share/omarchy/bin:/usr/bin" /usr/share/omarchy/bin/omarchy-theme-set-keyboard
grep -q '^asusctl ' "$PWN_TEST_RGB_LOG"
grep -q '^qmk_hid ' "$PWN_TEST_RGB_LOG"
echo MOCK_BACKENDS_CONTROL_OK
: > "$PWN_TEST_RGB_LOG"
cp "$root/desktop/theme/keyboard.rgb" "$theme"
env PATH="$case_dir/bin:/usr/share/omarchy/bin:/usr/bin" /usr/share/omarchy/bin/omarchy-theme-set-keyboard
test ! -s "$PWN_TEST_RGB_LOG"
echo EMPTY_THEME_SKIPS_MOCK_BACKENDS_OK

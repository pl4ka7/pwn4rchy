#!/usr/bin/env bash
printf 'PWN4RCHY  /  TERMINAL PALETTE\n\n'
for color in {30..37} {90..97}; do
  printf '\033[%smANSI %s  The quick brown fox  0123456789\033[0m\n' "$color" "$color"
done
printf '\nPress Enter to close. '
read -r _

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?}" "${PWN_PACKAGE:?}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
base_image_ready
start_vm_from_base
wait_for_ssh 300 failure-offline-profile-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" /var/lib/pacman/sync/core.db /var/lib/pacman/sync/extra.db /var/lib/pacman/sync/multilib.db /var/lib/pacman/sync/omarchy.db "$GUEST_USER@127.0.0.1:/tmp/"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy LC_ALL=C; printf "omarchy\n" | sudo -S -p "" sh -c "install -m 644 /tmp/core.db /tmp/extra.db /tmp/multilib.db /tmp/omarchy.db /var/lib/pacman/sync/; echo '\''omarchy ALL=(ALL:ALL) NOPASSWD: ALL'\'' > /etc/sudoers.d/pwn-vm-fixture; chmod 440 /etc/sudoers.d/pwn-vm-fixture"; sudo nft add table inet pwn_vm_only; sudo nft add chain inet pwn_vm_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_vm_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_vm_only output ct state new ip6 daddr != ::1 drop; mkdir /tmp/pwn-exact; tar -xzf /tmp/candidate-a.tar.gz -C /tmp/pwn-exact; cd /tmp/pwn-exact/pwn4rchy; sha256sum /tmp/candidate-a.tar.gz; echo BEFORE; pacman -Q krb5 impacket || :; ./install.sh --custom profile-identity --dry-run | head -n 2; pacman -Sp --needed --print-format "%f" -- extra/impacket > /tmp/pwn-needed-files; echo NEEDED_ARCHIVES; cat /tmp/pwn-needed-files'
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$GUEST_USER@127.0.0.1:/tmp/pwn-needed-files" "$RUN_DIR/needed-files"
while IFS= read -r pkg; do
  [[ "$pkg" != */* && -n "$pkg" && -f "/var/cache/pacman/pkg/$pkg" && -f "/var/cache/pacman/pkg/$pkg.sig" ]] || { echo "MISSING_LOCAL_ARCHIVE_OR_SIGNATURE: $pkg"; exit 1; }
  scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "/var/cache/pacman/pkg/$pkg" "/var/cache/pacman/pkg/$pkg.sig" "$GUEST_USER@127.0.0.1:/tmp/"
done < "$RUN_DIR/needed-files"
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy LC_ALL=C; sudo cp /tmp/*.pkg.tar.zst /tmp/*.pkg.tar.zst.sig /var/cache/pacman/pkg/; cd /tmp/pwn-exact/pwn4rchy; python3 tests/manual/confirm-package-pty.py ./install.sh --custom profile-identity; pacman -Q krb5 impacket; "$HOME/.local/bin/pwn" selections --json; ./install.sh --custom profile-identity --dry-run > /tmp/pwn-repeat.txt; cat /tmp/pwn-repeat.txt; grep -Fx "Packages pending: none" /tmp/pwn-repeat.txt; echo OFFLINE_PROFILE_IDENTITY_EXACT_CANDIDATE_OK'

#!/usr/bin/env bash
set -euo pipefail
: "${OMARCHY_ISO_CHECKOUT:?Set the Omarchy ISO checkout}"
: "${PWN_PACKAGE:?Set the candidate development archive}"
: "${PWN_PROFILE_PARENT_DISK:?Set a stopped Omarchy VM disk}"
: "${PWN_PROFILE_PARENT_OVMF:?Set its matching stopped VM firmware variables}"
: "${PWN_WAYVNC_CACHE:?Set the directory holding cached VM package archives}"
source "$OMARCHY_ISO_CHECKOUT/test/integration.d/base-test.sh"
qemu-img create -f qcow2 -F qcow2 -b "$PWN_PROFILE_PARENT_DISK" "$RUN_DIR/run.qcow2" >/dev/null
cp "$PWN_PROFILE_PARENT_OVMF" "$RUN_DIR/OVMF_VARS.4m.fd"
ACTIVE_OVMF="$RUN_DIR/OVMF_VARS.4m.fd"
start_vm "$RUN_DIR/run.qcow2" "$RUN_DIR/serial.log"
wait_for_ssh 300 failure-remote-loopback-boot
scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_PACKAGE" "$GUEST_USER@127.0.0.1:/tmp/pwn-remote.tar.gz"
for package in aml-1.0.0-1-x86_64 neatvnc-1.0.3-1-x86_64 wayvnc-0.10.2-1-x86_64; do
  for suffix in pkg.tar.zst pkg.tar.zst.sig; do
    scp -i "$SSH_KEY" -P "$SSH_PORT" "${GUEST_SSH_OPTS[@]}" "$PWN_WAYVNC_CACHE/$package.$suffix" "$GUEST_USER@127.0.0.1:/tmp/"
  done
done
ssh_guest 'set -eu; export OMARCHY_PATH=/usr/share/omarchy; mkdir /tmp/pwn-remote; tar -xzf /tmp/pwn-remote.tar.gz -C /tmp/pwn-remote; cd /tmp/pwn-remote/pwn4rchy; ./install.sh --desktop-only --no-keybinding --no-bar >/tmp/pwn-remote-desktop.log; sudo pacman -U --noconfirm /tmp/aml-1.0.0-1-x86_64.pkg.tar.zst /tmp/neatvnc-1.0.3-1-x86_64.pkg.tar.zst /tmp/wayvnc-0.10.2-1-x86_64.pkg.tar.zst; sudo nft add table inet pwn_remote_only; sudo nft add chain inet pwn_remote_only output "{ type filter hook output priority -5; policy accept; }"; sudo nft add rule inet pwn_remote_only output ct state new ip daddr != 127.0.0.0/8 drop; sudo nft add rule inet pwn_remote_only output ct state new ip6 daddr != ::1 drop; python3 tests/manual/remote-loopback-fixture-vm.py'

#!/usr/bin/env bash
set -euo pipefail
export OMARCHY_PATH=/usr/share/omarchy
pacman -Q bind
if ss -H -lun 'sport = :53' | rg -q '127\.0\.0\.1:53([[:space:]]|$)'; then
  echo 'LOOPBACK_DNS_PORT_IN_USE' >&2
  exit 1
fi
sudo nft add table inet pwn_dns_vm
sudo nft add chain inet pwn_dns_vm output '{ type filter hook output priority -5; policy accept; }'
sudo nft add rule inet pwn_dns_vm output ct state new ip daddr != 127.0.0.0/8 drop
sudo nft add rule inet pwn_dns_vm output ct state new ip6 daddr != ::1 drop
sudo cp -a /etc/resolv.conf /tmp/pwn-dns/original-resolv.conf
restore_dns() {
  sudo rm -f /etc/resolv.conf
  sudo mv /tmp/pwn-dns/original-resolv.conf /etc/resolv.conf
}
trap restore_dns EXIT
sudo rm /etc/resolv.conf
printf 'nameserver 127.0.0.1\n' | sudo tee /etc/resolv.conf >/dev/null
sudo timeout 20s python3 tests/manual/dns-fixture-vm.py >/tmp/pwn-dns-fixture.log 2>&1 &
server=$!
for _ in $(seq 1 50); do
  if grep -q SYNTHETIC_DNS_LISTENING /tmp/pwn-dns-fixture.log; then break; fi
  if ! kill -0 "$server" 2>/dev/null; then cat /tmp/pwn-dns-fixture.log; exit 1; fi
  sleep 0.1
done
if ! grep -q SYNTHETIC_DNS_LISTENING /tmp/pwn-dns-fixture.log; then cat /tmp/pwn-dns-fixture.log; exit 1; fi
"$HOME/.local/bin/pwn" launch dns example.test | tee /tmp/pwn-dns-result.log
grep -q '192\.0\.2\.42' /tmp/pwn-dns-result.log
wait "$server"
cat /tmp/pwn-dns-fixture.log
echo SYNTHETIC_DNS_LAUNCH_OK

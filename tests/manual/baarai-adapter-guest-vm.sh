#!/usr/bin/env bash
# Disposable Omarchy VM only. Builds and starts ARTEX; no real credentials.
set -euo pipefail
export OMARCHY_PATH=/usr/share/omarchy
pwn="$HOME/.local/bin/pwn"
root="$HOME/.local/share/pwn4rchy/optional/artex"
if systemctl is-active --quiet docker.service; then
  echo 'Docker was already active; refusing.' >&2
  exit 1
fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
if [[ -e "$root" || -L "$root" ]]; then
  echo 'ARTEX fixture destination exists; refusing.' >&2
  exit 1
fi
mkdir -p "$root/source"
printf 'legacy-fixture\n' > "$root/installed-revision"
printf 'legacy-fixture-data\n' > "$root/source/personal-data"
before=$(sha256sum "$root/source/personal-data")
cleanup() {
  status=$?
  if [[ -f "$root/baarai/compose.yml" && -f "$root/baarai/artex.env" ]]; then
    sudo docker compose -p pwn4rchy-baarai --project-directory "$root/baarai" --env-file "$root/baarai/artex.env" -f "$root/baarai/compose.yml" down --remove-orphans > /tmp/pwn-baarai-adapter-cleanup.log 2>&1 || true
  fi
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'CLEANUP_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
"$pwn" install artex --dry-run | grep -q 'BaaRai v0.7.1'
script -qefc "$pwn install artex" /dev/null
[[ $(cat "$root/baarai/installed-revision") == 6479ed70f339057118e32b93df238850eed658b7 ]]
[[ $(stat -c '%a' "$root/baarai/artex.env") == 600 ]]
[[ $(sha256sum "$root/source/personal-data") == "$before" ]]
sudo docker compose -p pwn4rchy-baarai --project-directory "$root/baarai" --env-file "$root/baarai/artex.env" -f "$root/baarai/compose.yml" ps --format json > /tmp/pwn-baarai-before-start.json
[[ ! -s /tmp/pwn-baarai-before-start.json ]]
echo 'PWN_INSTALL_BUILT_BAARAI_NO_START_AND_PRESERVED_OLD_OK'
script -qefc "$pwn artex start" /dev/null
for _ in $(seq 1 90); do
  if curl --silent --fail http://127.0.0.1:18788/api/health > /tmp/pwn-baarai-health.json; then
    echo 'PWN_ARTEX_START_HEALTH_OK'
    script -qefc "$pwn artex stop" /dev/null
    [[ $(sha256sum "$root/source/personal-data") == "$before" ]]
    echo 'PWN_ARTEX_STOP_PRESERVES_OLD_OK'
    exit 0
  fi
  sleep 2
done
echo 'PWN_ARTEX_HEALTH_TIMEOUT' >&2
exit 1

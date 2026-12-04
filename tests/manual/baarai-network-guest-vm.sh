#!/usr/bin/env bash
# Disposable VM only: starts Docker and contacts public dependency endpoints.
set -euo pipefail
if systemctl is-active --quiet docker.service; then
  echo 'Docker was already active; refusing.' >&2
  exit 1
fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
work=$(mktemp -d /tmp/baarai-net-XXXXXX)
cleanup(){
  status=$?
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  echo "CLEANUP_DOCKER=$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
cat > "$work/Dockerfile" <<'DOCKER'
FROM python:3.12-slim-bookworm@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df
RUN python3 -c 'import socket,urllib.request; hosts=["pypi.org", "publicsuffix.org", "galaxy.ansible.com"]; [(print("DNS", h, socket.getaddrinfo(h, 443)[0][4][0], flush=True)) for h in hosts]; urls=["https://pypi.org/simple/", "https://publicsuffix.org/list/public_suffix_list.dat", "https://galaxy.ansible.com/api/"]; [(print("HTTP", u, urllib.request.urlopen(urllib.request.Request(u,method="HEAD"),timeout=15).status,flush=True)) for u in urls]'
DOCKER
sudo docker build --progress plain --no-cache -f "$work/Dockerfile" "$work"
echo BUILDER_NETWORK_OK

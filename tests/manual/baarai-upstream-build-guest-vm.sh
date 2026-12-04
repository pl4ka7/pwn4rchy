#!/usr/bin/env bash
# Disposable VM only. Downloads and builds upstream images and starts services.
set -euo pipefail
if systemctl is-active --quiet docker.service; then
  echo 'Docker was already active; refusing to alter an existing daemon.' >&2
  exit 1
fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
printf '%s  %s\n' 7016ac800d4e3324e5702bd40898114b275118c3fdfd31bbd04942fad295edbf /tmp/pwn-baarai-v071-source.tar | sha256sum --check --status
work=/tmp/pwn-baarai-lab
umask 077
mkdir "$work"
mkdir "$work/source"
tar -xf /tmp/pwn-baarai-v071-source.tar -C "$work/source"
cd "$work/source"
password=$(od -An -N24 -tx1 /dev/urandom | tr -d ' \n')
token=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
printf 'POSTGRES_PASSWORD=%s\nARTEX_RUNNER_TOKEN=%s\nARTEX_VERSION=v0.7.1\nARTEX_REVISION=6479ed70f339057118e32b93df238850eed658b7\nARTEX_HOST_WORKSPACE_ROOT=%s/data/tasks\nARTEX_HOST_AUDIT_ROOT=%s/data/egress-audit\nARTEX_EGRESS_NET=pwn-baarai-lab-egress\n' "$password" "$token" "$PWD" "$PWD" > .env
unset password token
export COMPOSE_PROJECT_NAME=pwn-baarai-lab
cleanup() {
  status=$?
  sudo docker compose -p pwn-baarai-lab down --remove-orphans > /tmp/pwn-baarai-cleanup.log 2>&1 || true
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'CLEANUP_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
sudo docker compose -p pwn-baarai-lab config --quiet
echo 'COMPOSE_CONFIG_OK'
sudo docker compose -p pwn-baarai-lab build artex artex-runner
sudo docker compose -p pwn-baarai-lab --profile build-only build artex-worker artex-egress-proxy
echo 'FOUR_IMAGES_BUILT'
sudo docker compose -p pwn-baarai-lab up -d --no-build
for _ in $(seq 1 90); do
  if curl --silent --fail http://127.0.0.1:8787/api/health > /tmp/pwn-baarai-health.json; then
    echo 'ARTEX_HEALTH_OK'
    sudo docker compose -p pwn-baarai-lab ps --format json > /tmp/pwn-baarai-compose-ps.json
    exit 0
  fi
  sleep 2
done
echo 'ARTEX_HEALTH_TIMEOUT' >&2
sudo docker compose -p pwn-baarai-lab ps >&2
exit 1

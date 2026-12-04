#!/usr/bin/env bash
set -euo pipefail
root="$HOME/.local/share/pwn4rchy/optional/artex/baarai"
if systemctl is-active --quiet docker.service; then echo 'Docker already active; refusing.' >&2; exit 1; fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
cleanup() {
  status=$?
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'FIXTURE_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
compose=(sudo docker compose -p pwn4rchy-baarai --project-directory "$root" --env-file "$root/artex.env" -f "$root/compose.yml")
echo 'COMPOSE_PS_SERVICES_RUNNING_BEGIN'
"${compose[@]}" ps --services --filter status=running
echo 'COMPOSE_PS_SERVICES_RUNNING_END'
echo 'COMPOSE_PS_JSON_BEGIN'
"${compose[@]}" ps --format json
echo 'COMPOSE_PS_JSON_END'
echo 'DOCKER_PROJECT_RUNNING_BEGIN'
sudo docker ps --filter label=com.docker.compose.project=pwn4rchy-baarai --format '{{.Label "com.docker.compose.service"}}'
echo 'DOCKER_PROJECT_RUNNING_END'

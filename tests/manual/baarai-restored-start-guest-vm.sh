#!/usr/bin/env bash
# Disposable VM only. Restores synthetic BaaRai data to a separate volume.
set -euo pipefail
root="$HOME/.local/share/pwn4rchy/optional/artex/baarai"
pwn="$HOME/.local/bin/pwn"
[[ -f "$root/installed-revision" && $(cat "$root/installed-revision") == 6479ed70f339057118e32b93df238850eed658b7 ]]
if systemctl is-active --quiet docker.service; then echo 'Docker already active; refusing.' >&2; exit 1; fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
case_dir=$(mktemp -d /tmp/pwn-baarai-restored-start-XXXXXX)
project="pwn-artex-restore-$$"
volume="pwn-artex-restore-$$"
network="pwn-artex-restore-egress-$$"
original_started=false
restore_started=false
volume_owned=false
moved=()
original=(sudo docker compose -p pwn4rchy-baarai --project-directory "$root" --env-file "$root/artex.env" -f "$root/compose.yml")
restore=()
cleanup() {
  status=$?
  if [[ $restore_started == true ]]; then "${restore[@]}" down --remove-orphans >/dev/null 2>&1 || status=1; fi
  if [[ $volume_owned == true ]]; then
    sudo docker volume rm "$volume" >/dev/null 2>&1 || true
    if sudo docker volume inspect "$volume" >/dev/null 2>&1; then echo 'Fixture volume remains.' >&2; status=1; fi
  fi
  if [[ $original_started == true ]]; then "${original[@]}" stop postgres >/dev/null 2>&1 || status=1; fi
  for item in "${moved[@]}"; do
    if [[ -e "$root/$item" || -L "$root/$item" ]]; then sudo mv "$root/$item" "$case_dir/restored-$item" || status=1; fi
    sudo mv "$case_dir/original/$item" "$root/$item" || status=1
  done
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'FIXTURE_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
[[ -z $(sudo docker ps -q --filter label=com.docker.compose.project=pwn4rchy-baarai) ]]
[[ -z $(sudo docker ps -q --filter label=artex.managed_by=artex-runner) ]]
if sudo docker volume inspect "$volume" >/dev/null 2>&1 || sudo docker network inspect "$network" >/dev/null 2>&1; then
  echo 'Fixture volume or network already exists; refusing.' >&2; exit 1
fi
original_started=true
"${original[@]}" up -d --no-build --pull never postgres >/dev/null
ready=false
for _ in $(seq 1 60); do
  if "${original[@]}" exec -T postgres pg_isready -U artex -d artex >/dev/null 2>&1; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
"${original[@]}" exec -T postgres psql -U artex -d artex -v ON_ERROR_STOP=1 -c \
  "CREATE TABLE pwn_restore_fixture (value text); INSERT INTO pwn_restore_fixture VALUES ('synthetic-data');" >/dev/null
"${original[@]}" stop postgres >/dev/null
original_started=false
backup="$case_dir/backup.tar.gz"
script -qefc "$pwn artex backup $backup" /dev/null
[[ -f $backup && $(stat -c '%a' "$backup") == 600 ]]
mkdir "$case_dir/original" "$case_dir/extracted"
sudo tar -xzf "$backup" -C "$case_dir/extracted"
for item in data keys skills artex.env compose.yml installed-revision; do
  sudo mv "$root/$item" "$case_dir/original/$item"
  moved+=("$item")
  sudo mv "$case_dir/extracted/$item" "$root/$item"
done
sudo chown "$(id -u):$(id -g)" "$root/artex.env" "$root/compose.yml" "$root/installed-revision"
cat > "$case_dir/override.yml" <<EOF
networks:
  default:
    internal: true
  runner-net:
    internal: true
  egress-net:
    name: $network
    internal: true
volumes:
  pgdata:
    name: $volume
EOF
restore=(sudo docker compose -p "$project" --project-directory "$root" --env-file "$root/artex.env" -f "$root/compose.yml" -f "$case_dir/override.yml")
restore_started=true
volume_owned=true
"${restore[@]}" up -d --no-build --pull never postgres >/dev/null
ready=false
for _ in $(seq 1 60); do
  if "${restore[@]}" exec -T postgres pg_isready -U artex -d artex >/dev/null 2>&1; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
"${restore[@]}" exec -T postgres pg_restore --no-owner --no-acl -U artex -d artex < "$case_dir/extracted/database.dump"
"${restore[@]}" up -d --no-build --pull never artex >/dev/null
ready=false
for _ in $(seq 1 90); do
  if "${restore[@]}" exec -T artex curl --silent --fail http://127.0.0.1:8787/api/health >/dev/null; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
value=$("${restore[@]}" exec -T postgres psql -U artex -d artex -At -c 'SELECT value FROM pwn_restore_fixture' | tr -d '\r')
[[ $value == synthetic-data ]]
sudo cmp "$case_dir/original/keys/secret.key" "$root/keys/secret.key"
echo 'PWN_BACKUP_RESTORED_ARTEX_HEALTH_DATABASE_AND_KEY_OK'

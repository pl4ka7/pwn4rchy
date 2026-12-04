#!/usr/bin/env bash
# Disposable VM only: isolated synthetic PostgreSQL and data; no real ARTEX data.
set -euo pipefail
if systemctl is-active --quiet docker.service; then
  echo 'Docker already active; refusing to alter its state.' >&2
  exit 1
fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
case_dir=$(mktemp -d /tmp/pwn-baarai-recovery-XXXXXX)
suffix="$$"
source_container="pwn-backup-src-$suffix"
target_container="pwn-backup-dst-$suffix"
source_volume="pwn-backup-src-$suffix"
target_volume="pwn-backup-dst-$suffix"
created_containers=()
created_volumes=()
image='postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d'
cleanup() {
  status=$?
  if ((${#created_containers[@]})); then sudo docker rm -f "${created_containers[@]}" >/dev/null 2>&1 || true; fi
  if ((${#created_volumes[@]})); then sudo docker volume rm "${created_volumes[@]}" >/dev/null 2>&1 || true; fi
  for item in "${created_containers[@]}"; do
    if sudo docker inspect "$item" >/dev/null 2>&1; then echo "Fixture container remains: $item" >&2; status=1; fi
  done
  for item in "${created_volumes[@]}"; do
    if sudo docker volume inspect "$item" >/dev/null 2>&1; then echo "Fixture volume remains: $item" >&2; status=1; fi
  done
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'FIXTURE_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
sudo docker image inspect "$image" >/dev/null
for pair in "$source_container:$source_volume" "$target_container:$target_volume"; do
  container=${pair%%:*}
  volume=${pair#*:}
  if sudo docker inspect "$container" >/dev/null 2>&1 || sudo docker volume inspect "$volume" >/dev/null 2>&1; then
    echo "Fixture name already exists: $container" >&2
    exit 1
  fi
  sudo docker volume create "$volume" >/dev/null
  created_volumes+=("$volume")
  created_containers+=("$container")
  sudo docker run -d --pull never --network none --name "$container" \
    -e POSTGRES_USER=artex -e POSTGRES_DB=artex -e POSTGRES_PASSWORD=synthetic-fixture \
    -v "$volume:/var/lib/postgresql/data" "$image" >/dev/null
  ready=false
  for _ in $(seq 1 60); do
    if sudo docker exec "$container" pg_isready -U artex -d artex >/dev/null 2>&1; then ready=true; break; fi
    sleep 1
  done
  [[ $ready == true ]] || { echo "Fixture PostgreSQL not ready: $container" >&2; exit 1; }
done
sudo docker exec "$source_container" psql -U artex -d artex -v ON_ERROR_STOP=1 -c \
  "CREATE TABLE pwn_backup_fixture (value text); INSERT INTO pwn_backup_fixture VALUES ('synthetic-data');" >/dev/null
mkdir -p "$case_dir/original/data" "$case_dir/original/keys" "$case_dir/original/skills" "$case_dir/restored"
printf 'synthetic-task\n' > "$case_dir/original/data/task.txt"
printf 'synthetic-key\n' > "$case_dir/original/keys/secret.key"
printf 'synthetic-skill\n' > "$case_dir/original/skills/skill.txt"
chmod 600 "$case_dir/original/keys/secret.key"
sudo docker exec "$source_container" pg_dump -U artex -d artex | gzip > "$case_dir/db.sql.gz"
gzip -t "$case_dir/db.sql.gz"
tar -czf "$case_dir/files.tar.gz" -C "$case_dir/original" data keys skills
gzip -dc "$case_dir/db.sql.gz" | sudo docker exec -i "$target_container" psql -U artex -d artex -v ON_ERROR_STOP=1 >/dev/null
tar -xzf "$case_dir/files.tar.gz" -C "$case_dir/restored"
[[ $(sudo docker exec "$target_container" psql -U artex -d artex -At -c 'SELECT value FROM pwn_backup_fixture') == synthetic-data ]]
for path in data/task.txt keys/secret.key skills/skill.txt; do cmp "$case_dir/original/$path" "$case_dir/restored/$path"; done
[[ $(stat -c '%a' "$case_dir/restored/keys/secret.key") == 600 ]]
echo 'SYNTHETIC_POSTGRES_DUMP_RESTORE_AND_FILES_OK'

#!/usr/bin/env bash
# Disposable VM only. Uses the earlier synthetic BaaRai deployment and data.
set -euo pipefail
root="$HOME/.local/share/pwn4rchy/optional/artex/baarai"
image='postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d'
[[ -f "$root/installed-revision" && $(cat "$root/installed-revision") == 6479ed70f339057118e32b93df238850eed658b7 ]]
if systemctl is-active --quiet docker.service; then echo 'Docker already active; refusing.' >&2; exit 1; fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
case_dir=$(mktemp -d /tmp/pwn-baarai-deployment-recovery-XXXXXX)
fixture="pwn-artex-restore-$$"
volume="pwn-artex-restore-$$"
target_owned=false
volume_owned=false
source_started=false
compose=(sudo docker compose -p pwn4rchy-baarai --project-directory "$root" --env-file "$root/artex.env" -f "$root/compose.yml")
cleanup() {
  status=$?
  if [[ $target_owned == true ]]; then sudo docker rm -f "$fixture" >/dev/null 2>&1 || true; fi
  if [[ $volume_owned == true ]]; then sudo docker volume rm "$volume" >/dev/null 2>&1 || true; fi
  if [[ $target_owned == true ]] && sudo docker inspect "$fixture" >/dev/null 2>&1; then status=1; fi
  if [[ $volume_owned == true ]] && sudo docker volume inspect "$volume" >/dev/null 2>&1; then status=1; fi
  if [[ $source_started == true ]]; then "${compose[@]}" stop postgres >/dev/null 2>&1 || status=1; fi
  sudo systemctl stop docker.service >/dev/null 2>&1 || true
  if [[ $socket_was_active == false ]]; then sudo systemctl stop docker.socket >/dev/null 2>&1 || true; fi
  printf 'FIXTURE_DOCKER=%s\n' "$(systemctl is-active docker.service || true)"
  exit "$status"
}
trap cleanup EXIT
sudo systemctl start docker.service
sudo docker image inspect "$image" >/dev/null
[[ -z $(sudo docker ps -q --filter label=com.docker.compose.project=pwn4rchy-baarai) ]]
if sudo docker inspect "$fixture" >/dev/null 2>&1 || sudo docker volume inspect "$volume" >/dev/null 2>&1; then
  echo 'Fixture container or volume already exists; refusing.' >&2
  exit 1
fi
source_started=true
"${compose[@]}" up -d --no-build postgres >/dev/null
ready=false
for _ in $(seq 1 60); do
  if "${compose[@]}" exec -T postgres pg_isready -U artex -d artex >/dev/null 2>&1; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
running=$("${compose[@]}" ps --status running --services)
[[ $running == postgres ]]
"${compose[@]}" exec -T postgres pg_dump -U artex -d artex | gzip > "$case_dir/db.sql.gz"
gzip -t "$case_dir/db.sql.gz"
sudo tar -czf "$case_dir/files.tar.gz" -C "$root" data keys skills artex.env installed-revision
sudo chown "$(id -u):$(id -g)" "$case_dir/files.tar.gz"
chmod 600 "$case_dir/db.sql.gz" "$case_dir/files.tar.gz"
sudo docker volume create "$volume" >/dev/null
volume_owned=true
target_owned=true
sudo docker run -d --pull never --network none --name "$fixture" \
  -e POSTGRES_USER=artex -e POSTGRES_DB=artex -e POSTGRES_PASSWORD=synthetic-fixture \
  -v "$volume:/var/lib/postgresql/data" "$image" >/dev/null
ready=false
for _ in $(seq 1 60); do
  if sudo docker exec "$fixture" pg_isready -U artex -d artex >/dev/null 2>&1; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
gzip -dc "$case_dir/db.sql.gz" | sudo docker exec -i "$fixture" psql -U artex -d artex -v ON_ERROR_STOP=1 >/dev/null
query="SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'"
original=$("${compose[@]}" exec -T postgres psql -U artex -d artex -At -c "$query" | tr -d '\r')
restored=$(sudo docker exec "$fixture" psql -U artex -d artex -At -c "$query" | tr -d '\r')
[[ $original =~ ^[0-9]+$ && $original -gt 0 && $original == "$restored" ]]
mkdir "$case_dir/restored"
tar -xzf "$case_dir/files.tar.gz" -C "$case_dir/restored"
cmp "$root/installed-revision" "$case_dir/restored/installed-revision"
cmp "$root/artex.env" "$case_dir/restored/artex.env"
sudo diff -qr "$root/data" "$case_dir/restored/data" >/dev/null
sudo diff -qr "$root/keys" "$case_dir/restored/keys" >/dev/null
sudo diff -qr "$root/skills" "$case_dir/restored/skills" >/dev/null
printf 'BAARAI_DEPLOYMENT_DATABASE_TABLES_RESTORED=%s\n' "$original"
echo 'BAARAI_DEPLOYMENT_FILES_MATCH_OK'

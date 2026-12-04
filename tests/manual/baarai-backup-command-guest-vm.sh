#!/usr/bin/env bash
# Disposable VM only. Uses the earlier synthetic BaaRai deployment.
set -euo pipefail
root="$HOME/.local/share/pwn4rchy/optional/artex/baarai"
pwn="$HOME/.local/bin/pwn"
image='postgres:16-alpine@sha256:f2f98726820d0342055351c6e9d36e705f5bfffb3dd53ff556325114b08afb6d'
[[ -f "$root/installed-revision" && $(cat "$root/installed-revision") == 6479ed70f339057118e32b93df238850eed658b7 ]]
if systemctl is-active --quiet docker.service; then echo 'Docker already active; refusing.' >&2; exit 1; fi
socket_was_active=false
if systemctl is-active --quiet docker.socket; then socket_was_active=true; fi
case_dir=$(mktemp -d /tmp/pwn-baarai-command-backup-XXXXXX)
fixture="pwn-artex-command-restore-$$"
volume="pwn-artex-command-restore-$$"
target_owned=false
volume_owned=false
dirty_created=false
partial_modified=false
compose=(sudo docker compose -p pwn4rchy-baarai --project-directory "$root" --env-file "$root/artex.env" -f "$root/compose.yml")
cleanup() {
  status=$?
  if [[ $partial_modified == true ]]; then cp -p "$case_dir/git-config-before" "$root/source/.git/config"; fi
  if [[ $dirty_created == true && -f "$root/source/.pwn-backup-fixture" ]] && \
     [[ $(cat "$root/source/.pwn-backup-fixture") == synthetic-personal-file ]]; then
    rm "$root/source/.pwn-backup-fixture"
  fi
  if [[ $target_owned == true ]]; then sudo docker rm -f "$fixture" >/dev/null 2>&1 || true; fi
  if [[ $volume_owned == true ]]; then sudo docker volume rm "$volume" >/dev/null 2>&1 || true; fi
  if [[ $target_owned == true ]] && sudo docker inspect "$fixture" >/dev/null 2>&1; then status=1; fi
  if [[ $volume_owned == true ]] && sudo docker volume inspect "$volume" >/dev/null 2>&1; then status=1; fi
  "${compose[@]}" stop postgres >/dev/null 2>&1 || true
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
  echo 'Fixture container or volume already exists; refusing.' >&2; exit 1
fi
backup="$case_dir/backup.tar.gz"
if git -C "$root/source" config --local --includes --get-regexp '^(remote\..*\.promisor|extensions\.partialclone)$' >/dev/null 2>&1; then
  echo 'Fixture source was already a partial clone; refusing.' >&2; exit 1
fi
cp -p "$root/source/.git/config" "$case_dir/git-config-before"
partial_modified=true
git -C "$root/source" config --local remote.origin.promisor true
if script -qefc "$pwn artex backup $backup" /dev/null > /tmp/pwn-artex-backup-partial.log 2>&1; then
  echo 'Partial clone was unexpectedly accepted.' >&2; exit 1
fi
grep -q 'partial Git clone' /tmp/pwn-artex-backup-partial.log
[[ ! -e $backup ]]
cp -p "$case_dir/git-config-before" "$root/source/.git/config"
partial_modified=false
echo 'PWN_BACKUP_REJECTS_PARTIAL_CLONE_OK'
[[ ! -e "$root/source/.pwn-backup-fixture" && ! -L "$root/source/.pwn-backup-fixture" ]]
printf 'synthetic-personal-file\n' > "$root/source/.pwn-backup-fixture"
dirty_created=true
if script -qefc "$pwn artex backup $backup" /dev/null > /tmp/pwn-artex-backup-dirty.log 2>&1; then
  echo 'Modified source was unexpectedly accepted.' >&2; exit 1
fi
grep -q 'source has local changes' /tmp/pwn-artex-backup-dirty.log
[[ $(cat "$root/source/.pwn-backup-fixture") == synthetic-personal-file && ! -e $backup ]]
rm "$root/source/.pwn-backup-fixture"
dirty_created=false
echo 'PWN_BACKUP_PRESERVES_MODIFIED_SOURCE_OK'
script -qefc "$pwn artex backup $backup" /dev/null
[[ -f $backup && $(stat -c '%a' "$backup") == 600 ]]
[[ -z $("${compose[@]}" ps --status running --services) ]]
before=$(sha256sum "$backup")
if script -qefc "$pwn artex backup $backup" /dev/null >/tmp/pwn-artex-backup-existing.log 2>&1; then
  echo 'Existing backup was unexpectedly accepted.' >&2; exit 1
fi
grep -q 'already exists' /tmp/pwn-artex-backup-existing.log
[[ $(sha256sum "$backup") == "$before" ]]
mkdir "$case_dir/restored"
tar -xzf "$backup" -C "$case_dir/restored"
cmp "$root/artex.env" "$case_dir/restored/artex.env"
cmp "$root/installed-revision" "$case_dir/restored/installed-revision"
sudo diff -qr "$root/data" "$case_dir/restored/data" >/dev/null
sudo diff -qr "$root/keys" "$case_dir/restored/keys" >/dev/null
sudo diff -qr "$root/skills" "$case_dir/restored/skills" >/dev/null
sudo docker volume create "$volume" >/dev/null
volume_owned=true
target_owned=true
sudo docker run -d --pull never --network none --name "$fixture" \
  -e POSTGRES_USER=artex -e POSTGRES_DB=artex -e POSTGRES_PASSWORD=synthetic-fixture \
  -v "$volume:/var/lib/postgresql/data" "$image" >/dev/null
ready=false
for _ in $(seq 1 60); do
  if sudo docker exec "$fixture" psql -U artex -d artex -At -c 'SELECT 1' >/dev/null 2>&1; then ready=true; break; fi
  sleep 1
done
[[ $ready == true ]]
sudo docker exec -i "$fixture" pg_restore --no-owner --no-acl -U artex -d artex \
  < "$case_dir/restored/database.dump"
tables=$(sudo docker exec "$fixture" psql -U artex -d artex -At -c \
  "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE'" | tr -d '\r')
[[ $tables =~ ^[0-9]+$ && $tables -gt 0 ]]
printf 'PWN_BACKUP_RESTORED_TABLES=%s\n' "$tables"
echo 'PWN_BACKUP_FILES_DATABASE_AND_NO_OVERWRITE_OK'

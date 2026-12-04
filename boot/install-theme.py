"""Install the separate Plymouth splash on supported Limine systems."""

import argparse
import ctypes
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import uuid

ESP = Path("/boot")
SOURCE = Path(__file__).resolve().parent / "pwn4rchy"
LEGACY_MANIFEST = Path(__file__).resolve().parent / "legacy-pwn4rchy-v1.json"
LEGACY_MANIFEST_SHA256 = "a7e3366578654dcfd508f073add2910c1a2ad04b54eab3ee9654b2c45fe3028f"
LEGACY_MANIFEST_V2 = Path(__file__).resolve().parent / "legacy-pwn4rchy-v2.json"
LEGACY_MANIFEST_V2_SHA256 = "858738157eab1041e68a3367215b8d288b0a0f9410d8c5aab43ba85212448898"
LEGACY_MANIFEST_V3 = Path(__file__).resolve().parent / "legacy-pwn4rchy-v3.json"
LEGACY_MANIFEST_V3_SHA256 = "aba319d4332899a7b3ed3ed57cf5bb5975fcf0c94cbb5d02fd09c24444030bf3"
DEST = Path("/usr/share/plymouth/themes/pwn4rchy")
CONFIG = Path("/etc/plymouth/plymouthd.conf")
BACKUPS = Path("/var/lib/pwn4rchy-boot")
ASSETS = {"pwn4rchy.plymouth", "pwn4rchy.script", "logo.png", "bullet.png", "entry.png",
          "lock.png", "progress_bar.png", "progress_box.png",
          *(f"reveal-{i}.png" for i in range(1, 20))}
ENV = {"PATH": "/usr/bin:/usr/sbin", "LC_ALL": "C"}


class BootError(Exception):
    pass


def cmd(*args, capture=False):
    return subprocess.run(args, check=True, env=ENV, text=True, capture_output=capture).stdout


def require_supported_platform():
    if os.uname().machine != "x86_64" or not Path("/sys/firmware/efi").is_dir():
        raise BootError("Boot integration supports x86_64 UEFI Omarchy with Limine.")


def preflight(write=False):
    require_supported_platform()
    if Path("/var/lib/pacman/db.lck").exists():
        raise BootError("Pacman has an active transaction.")
    for program in ("efibootmgr", "findmnt", "lsblk", "plymouth-set-default-theme",
                    "mkinitcpio", "lsinitcpio", "limine-mkinitcpio", "tar"):
        if not shutil.which(program, path=ENV["PATH"]):
            raise BootError(f"Required boot command unavailable: {program}")
    if not Path("/usr/lib/plymouth/script.so").is_file():
        raise BootError("The Plymouth script module is unavailable.")
    if "splash" not in Path("/proc/cmdline").read_text().split():
        raise BootError("The active kernel command line has no splash argument.")
    if not (Path("/usr/lib/modules") / os.uname().release / "modules.builtin").is_file():
        raise BootError("The running kernel's modules are unavailable. Boot into the installed kernel first.")
    mount = json.loads(cmd("findmnt", "-J", "-M", str(ESP), "-o", "TARGET,SOURCE,FSTYPE,OPTIONS",
                           capture=True))["filesystems"][0]
    if mount["fstype"] != "vfat" or mount["target"] != str(ESP):
        raise BootError("Expected a separately mounted FAT EFI System Partition at /boot.")
    partuuid = cmd("lsblk", "-dnro", "PARTUUID", mount["source"], capture=True).strip()
    output = cmd("efibootmgr", "-v", capture=True)
    current = re.search(r"^BootCurrent:\s*([0-9a-f]{4})$", output, re.M | re.I)
    if not current:
        raise BootError("Cannot determine the current UEFI boot entry.")
    entry = next((line.casefold() for line in output.splitlines()
                  if line.startswith(f"Boot{current[1]}")), "")
    if not partuuid or partuuid.casefold() not in entry or "\\efi\\limine\\limine_x64.efi" not in entry:
        raise BootError("The current UEFI entry does not identify Limine on the mounted /boot partition.")
    options = set(mount["options"].split(","))
    print(f"UEFI Limine /boot ({mount['source']}, {partuuid}), {'writable' if 'rw' in options else 'read-only'}.")
    if write and "rw" not in options:
        raise BootError("The EFI partition is read-only.")
    if write and not (ESP / "limine.conf").is_file():
        raise BootError("The active Limine configuration is missing from /boot.")
    defaults = Path("/etc/default/limine").read_text()
    esp_settings = re.findall(r"(?m)^[ \t]*(?:export[ \t]+)?ESP_PATH[ \t]*=[^\n]*", defaults)
    if len(esp_settings) != 1 or not re.fullmatch(
        r"""[ \t]*(?:export[ \t]+)?ESP_PATH=(?:"/boot"|'/boot'|/boot)[ \t]*(?:\#.*)?""", esp_settings[0]
    ):
        raise BootError("Expected an explicit ESP_PATH=/boot in /etc/default/limine.")
    if write and os.statvfs(ESP).f_bavail * os.statvfs(ESP).f_frsize < 128 * 1024**2:
        raise BootError("The EFI partition has less than 128 MiB free.")
    return partuuid


def check_assets():
    if {file.name for file in SOURCE.iterdir()} != ASSETS:
        raise BootError("The splash asset set is incomplete or contains extra files.")
    for name in ASSETS:
        file = SOURCE / name
        if file.is_symlink() or not file.is_file() or not 0 < file.stat().st_size < 8 * 1024**2:
            raise BootError(f"Invalid splash asset: {file}")
        if file.suffix == ".png":
            with file.open("rb") as stream:
                if stream.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise BootError(f"Invalid PNG asset: {file}")


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def asset_hashes(path):
    if path.is_symlink() or not path.is_dir() or {p.name for p in path.iterdir()} != ASSETS:
        raise BootError(f"Theme directory is missing or changed: {path}")
    if any((path / name).is_symlink() or not (path / name).is_file() for name in ASSETS):
        raise BootError(f"Theme directory contains unsupported files: {path}")
    return {name: hash_file(path / name) for name in ASSETS}


def asset_metadata(path):
    asset_hashes(path)  # Reject changed paths and unsupported entries first.
    def permissions(item):
        info = item.stat(follow_symlinks=False)
        return [info.st_mode, info.st_uid, info.st_gid]
    return {"directory": permissions(path),
            "files": {name: permissions(path / name) for name in sorted(ASSETS)}}


def config_fingerprint():
    if CONFIG.is_symlink() or (CONFIG.exists() and not CONFIG.is_file()):
        raise BootError(f"Unsupported Plymouth configuration path: {CONFIG}")
    if not CONFIG.exists():
        return None
    info = CONFIG.stat()
    return [hash_file(CONFIG), info.st_mode, info.st_uid, info.st_gid]


def exchange_directories(first, second):
    """Atomically exchange two directories on the same filesystem."""
    libc = ctypes.CDLL(None, use_errno=True)
    try:
        exchange = libc.renameat2
    except AttributeError as exc:
        raise BootError("Atomic directory exchange is unavailable; migration was not applied.") from exc
    exchange.argtypes = (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint)
    exchange.restype = ctypes.c_int
    if exchange(-100, os.fsencode(first), -100, os.fsencode(second), 2) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error), str(first))
    fsync_dir(first.parent)


def restore_migration(migration):
    """Restore the previous directory, refusing any unrecorded changes."""
    if not isinstance(migration, dict):
        raise BootError("Invalid migration metadata; manual review required.")
    name = migration.get("stage")
    if not isinstance(name, str) or not re.fullmatch(r"\.pwn4rchy-migrate-[0-9a-f]{32}", name):
        raise BootError("Invalid migration backup path; manual review required.")
    prior, replacement = migration.get("previous"), migration.get("replacement")
    for mapping in (prior, replacement):
        if not isinstance(mapping, dict) or set(mapping) != ASSETS or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) for value in mapping.values()
        ):
            raise BootError("Invalid migration asset fingerprints; manual review required.")
    stage = DEST.parent / name
    actual, saved = asset_hashes(DEST), asset_hashes(stage)
    actual_meta, saved_meta = asset_metadata(DEST), asset_metadata(stage)
    prior_meta, replacement_meta = migration.get("previous_metadata"), migration.get("replacement_metadata")
    if not isinstance(prior_meta, dict) or not isinstance(replacement_meta, dict):
        raise BootError("Invalid migration metadata; manual review required.")
    if actual == prior and saved == replacement and actual_meta == prior_meta and saved_meta == replacement_meta:
        return  # The exchange has not happened, or rollback already swapped it back.
    if actual != replacement or saved != prior or actual_meta != replacement_meta or saved_meta != prior_meta:
        raise BootError("Theme files changed after migration; manual review required before rollback.")
    exchange_directories(DEST, stage)


def efi_hashes():
    """Fingerprint regular files on the ESP; never follow links or submounts."""
    device = ESP.stat().st_dev
    files = {}
    for path in sorted(ESP.rglob("*")):
        if path.is_symlink() or path.lstat().st_dev != device:
            raise BootError(f"Unsupported link or mount on EFI partition: {path}")
        if path.is_file():
            files[path.relative_to(ESP).as_posix()] = hash_file(path)
        elif not path.is_dir():
            raise BootError(f"Unsupported EFI entry: {path}")
    return files


def efi_matches_for_rollback(expected):
    """Allow the bootloader's existing random seed to rotate, never restore it."""
    if not isinstance(expected, dict):
        return False
    current = efi_hashes()
    if set(current) != set(expected):
        return False
    return all(current[name] == value for name, value in expected.items()
               if name != "loader/random-seed")


def pending_boot_transactions():
    for metadata in BACKUPS.glob("*/status.json"):
        data = json.loads(metadata.read_text())
        if data.get("status") == "pending":
            yield metadata.parent


def theme_state():
    """Classify a staged theme by exact content without changing it."""
    if not DEST.exists() and not DEST.is_symlink():
        return "missing"
    if DEST.is_symlink() or not DEST.is_dir() or {p.name for p in DEST.iterdir()} != ASSETS:
        return "unrecognized"
    if any((DEST / name).is_symlink() or not (DEST / name).is_file() for name in ASSETS):
        return "unrecognized"
    present = {name: hash_file(DEST / name) for name in ASSETS}
    if all(present[name] == hash_file(SOURCE / name) for name in ASSETS):
        return "current"
    known = []
    for manifest, expected_hash in ((LEGACY_MANIFEST, LEGACY_MANIFEST_SHA256),
                                    (LEGACY_MANIFEST_V2, LEGACY_MANIFEST_V2_SHA256),
                                    (LEGACY_MANIFEST_V3, LEGACY_MANIFEST_V3_SHA256)):
        if not manifest.is_file() or hash_file(manifest) != expected_hash:
            raise BootError("Legacy Plymouth fingerprint manifest is missing or invalid.")
        legacy = json.loads(manifest.read_text())
        if not isinstance(legacy, dict) or set(legacy) != ASSETS or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for value in legacy.values()
        ):
            raise BootError("Legacy Plymouth fingerprint manifest has invalid entries.")
        known.append(legacy)
    return "previous-known" if present in known else "unrecognized"


def state(directory, status, partition, theme, archive_hash, migration=None, fresh=None):
    path = directory / "status.json"
    temporary = path.with_suffix(".new")
    with temporary.open("w") as stream:
        record = {"status": status, "partuuid": partition, "theme": theme, "sha256": archive_hash}
        if migration is not None:
            record["migration"] = migration
        if fresh is not None:
            record["fresh"] = fresh
        json.dump(record, stream)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)
    fsync_dir(directory)


def restore_config(directory):
    original = directory / "plymouthd.conf"
    if original.exists():
        shutil.copy2(original, CONFIG)
    else:
        CONFIG.unlink(missing_ok=True)


def validate_image(directory, theme):
    image = directory / "test-initramfs.img"
    try:
        cmd("mkinitcpio", "--nopost", "--kernel", os.uname().release, "--generate", str(image))
        contents = cmd("lsinitcpio", "--list", str(image), capture=True)
        required = ASSETS if theme == "pwn4rchy" else {f"{theme}.plymouth"}
        absent = {name for name in required
                  if f"usr/share/plymouth/themes/{theme}/{name}" not in contents}
        if absent:
            raise BootError(f"Generated initramfs is missing Plymouth assets: {', '.join(sorted(absent))}")
    finally:
        image.unlink(missing_ok=True)


def staged_theme():
    status = theme_state()
    if status == "current":
        return
    if status == "previous-known":
        raise BootError("A known previous Pwn4rchy boot theme requires the migration workflow; no theme files were changed.")
    if status != "missing":
        raise BootError(f"An existing or modified theme owns {DEST}.")
    with tempfile.TemporaryDirectory(prefix=".pwn4rchy-", dir=DEST.parent) as private:
        stage = Path(private) / "theme"
        stage.mkdir(mode=0o755)
        for name in sorted(ASSETS):
            asset = stage / name
            shutil.copyfile(SOURCE / name, asset, follow_symlinks=False)
            if asset.is_symlink() or not asset.is_file():
                raise BootError(f"Invalid staged asset: {name}")
            asset.chmod(0o644)
        stage.rename(DEST)


def migrate_previous(partition, current):
    """Migrate an exactly recognized theme while preserving an atomic rollback."""
    if theme_state() != "previous-known":
        raise BootError("Previous theme changed before migration; no changes were made.")
    if CONFIG.is_symlink() or (CONFIG.exists() and not CONFIG.is_file()):
        raise BootError(f"Unsupported Plymouth configuration path: {CONFIG}")
    previous = asset_hashes(DEST)
    previous_metadata = asset_metadata(DEST)
    config_before = config_fingerprint()
    stage = DEST.parent / (".pwn4rchy-migrate-" + uuid.uuid4().hex)
    stage.mkdir(mode=0o755)
    journal_ready = False
    try:
        for name in sorted(ASSETS):
            target = stage / name
            shutil.copyfile(SOURCE / name, target, follow_symlinks=False)
            target.chmod(0o644)
            with target.open("rb") as stream:
                os.fsync(stream.fileno())
        replacement = asset_hashes(stage)
        replacement_metadata = asset_metadata(stage)
        if replacement != asset_hashes(SOURCE) or theme_state() != "previous-known":
            raise BootError("Theme files changed during staging; no migration was applied.")
        fsync_dir(stage)
        fsync_dir(DEST.parent)
        directory = BACKUPS / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"
        directory.mkdir(mode=0o700)
        fsync_dir(BACKUPS)
        if CONFIG.is_file():
            backup_config = directory / "plymouthd.conf"
            shutil.copy2(CONFIG, backup_config)
            with backup_config.open("rb") as stream:
                os.fsync(stream.fileno())
        before_efi = efi_hashes()
        archive = directory / "esp.tar"
        cmd("tar", "--create", "--one-file-system", "--file", str(archive), "--directory", str(ESP), ".")
        with archive.open("rb") as stream:
            os.fsync(stream.fileno())
        archive_hash = hash_file(archive)
        if efi_hashes() != before_efi:
            raise BootError("EFI files changed during backup; migration was not applied.")
        migration = {"stage": stage.name, "previous": previous, "replacement": replacement,
                     "efi_before": before_efi, "config_before": config_before,
                     "previous_metadata": previous_metadata, "replacement_metadata": replacement_metadata}
        journal_ready = True
        state(directory, "pending", partition, current, archive_hash, migration)
        print(f"Recovery backup: {directory}; previous theme retained at {stage}", flush=True)
        rebuilding = False
        try:
            if cmd("plymouth-set-default-theme", capture=True).strip() != current or config_fingerprint() != config_before:
                raise BootError("The Plymouth configuration changed before migration.")
            exchange_directories(DEST, stage)
            # Check both sides immediately; any unexpected change stops recovery.
            if (asset_hashes(DEST) != replacement or asset_hashes(stage) != previous or
                    asset_metadata(DEST) != replacement_metadata or asset_metadata(stage) != previous_metadata):
                raise BootError("Theme changed during exchange; review the recovery backup.")
            cmd("plymouth-set-default-theme", "pwn4rchy")
            validate_image(directory, "pwn4rchy")
            rebuilding = True
            cmd("limine-mkinitcpio")
            if cmd("plymouth-set-default-theme", capture=True).strip() != "pwn4rchy":
                raise BootError("The Plymouth selection changed during migration.")
            migration["efi_after"] = efi_hashes()
            migration["config_after"] = config_fingerprint()
        except (Exception, KeyboardInterrupt):
            if rebuilding and (hash_file(archive) != archive_hash or preflight(write=True) != partition):
                raise BootError(f"Automatic recovery could not verify the backup or ESP. Review {directory}.")
            restore_migration(migration)
            restore_config(directory)
            if rebuilding:
                cmd("tar", "--extract", "--exclude=./loader/random-seed", "--file", str(archive), "--directory", str(ESP),
                    "--no-same-owner", "--no-same-permissions")
                cmd("sync", "-f", str(ESP))
                print("Existing EFI backup files were restored; files newly created by the failed rebuild "
                      "may remain. Review the EFI partition before retrying.", file=sys.stderr)
            state(directory, "restored", partition, current, archive_hash, migration)
            raise
        state(directory, "applied", partition, current, archive_hash, migration)
        print("Previous Pwn4rchy Plymouth theme migrated. Reboot validation is pending.")
    finally:
        if not journal_ready and stage.exists():
            shutil.rmtree(stage)


def apply(partition):
    current = cmd("plymouth-set-default-theme", capture=True).strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", current):
        raise BootError("Cannot determine the existing Plymouth theme.")
    if theme_state() == "previous-known":
        migrate_previous(partition, current)
        return
    if current == "pwn4rchy":
        staged_theme()
        print("Pwn4rchy is already selected. Previous boot backup retained.")
        return
    if CONFIG.is_symlink() or (CONFIG.exists() and not CONFIG.is_file()):
        raise BootError(f"Unsupported Plymouth configuration path: {CONFIG}")
    staged_theme()
    fresh = {"config_before": config_fingerprint(), "efi_before": efi_hashes()}
    directory = BACKUPS / f"{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:8]}"
    directory.mkdir(mode=0o700)
    if CONFIG.is_file():
        shutil.copy2(CONFIG, directory / "plymouthd.conf")
    archive = directory / "esp.tar"
    cmd("tar", "--create", "--one-file-system", "--file", str(archive), "--directory", str(ESP), ".")
    archive_hash = hash_file(archive)
    if config_fingerprint() != fresh["config_before"] or efi_hashes() != fresh["efi_before"]:
        raise BootError(f"Configuration or EFI files changed during backup; review {directory}.")
    state(directory, "pending", partition, current, archive_hash, fresh=fresh)
    print(f"Recovery backup: {directory}", flush=True)
    rebuilding = False
    try:
        cmd("plymouth-set-default-theme", "pwn4rchy")
        validate_image(directory, "pwn4rchy")
        rebuilding = True
        cmd("limine-mkinitcpio")
        if cmd("plymouth-set-default-theme", capture=True).strip() != "pwn4rchy":
            raise BootError("The installed Plymouth theme could not be verified.")
    except (Exception, KeyboardInterrupt):
        restore_config(directory)
        if rebuilding:
            if hash_file(archive) != archive_hash or preflight(write=True) != partition:
                raise BootError(f"Automatic recovery could not verify the backup or ESP. Review {directory}.")
            cmd("tar", "--extract", "--exclude=./loader/random-seed", "--file", str(archive), "--directory", str(ESP),
                "--no-same-owner", "--no-same-permissions")
            cmd("sync", "-f", str(ESP))
            print("Existing EFI backup files were restored; files newly created by the failed rebuild "
                  "may remain. Review the EFI partition before retrying.", file=sys.stderr)
        state(directory, "restored", partition, current, archive_hash)
        raise
    fresh["config_after"] = config_fingerprint()
    fresh["efi_after"] = efi_hashes()
    state(directory, "applied", partition, current, archive_hash, fresh=fresh)
    print("Pwn4rchy Plymouth selected and the Limine rebuild completed. Reboot validation is pending.")


def rollback(partition):
    for directory in sorted(BACKUPS.iterdir(), reverse=True):
        metadata = directory / "status.json"
        if not metadata.is_file():
            continue
        data = json.loads(metadata.read_text())
        if data["status"] not in {"pending", "applied"}:
            continue
        if data["partuuid"] != partition or hash_file(directory / "esp.tar") != data["sha256"]:
            raise BootError(f"The boot backup or partition does not match: {directory}")
        current = cmd("plymouth-set-default-theme", capture=True).strip()
        if current not in {data["theme"], "pwn4rchy"}:
            raise BootError(f"Plymouth now uses a different theme: {current}. Review {directory}.")
        migration = data.get("migration")
        if migration is not None:
            if not isinstance(migration, dict):
                raise BootError("Invalid migration metadata; manual review required.")
            expected_efi = migration.get("efi_after") if data["status"] == "applied" else migration.get("efi_before")
            if not efi_matches_for_rollback(expected_efi):
                raise BootError(f"EFI files changed after migration or during interruption. Review {directory} before rollback.")
            config_key = "config_after" if data["status"] == "applied" else "config_before"
            if config_key not in migration or config_fingerprint() != migration[config_key]:
                raise BootError(f"Plymouth configuration changed after migration. Review {directory} before rollback.")
            restore_migration(migration)
        else:
            fresh = data.get("fresh")
            if not isinstance(fresh, dict):
                raise BootError(f"Boot transaction lacks safe rollback fingerprints. Review {directory} manually.")
            suffix = "after" if data["status"] == "applied" else "before"
            if not efi_matches_for_rollback(fresh.get("efi_" + suffix)):
                raise BootError(f"EFI files changed after installation or during interruption. Review {directory} before rollback.")
            key = "config_" + suffix
            if key not in fresh or config_fingerprint() != fresh[key]:
                raise BootError(f"Plymouth configuration changed after installation. Review {directory} before rollback.")
        restore_config(directory)
        validate_image(directory, data["theme"])
        cmd("limine-mkinitcpio")
        state(directory, "restored", partition, data["theme"], data["sha256"], migration)
        print(f"Restored {data['theme']} and rebuilt with Limine.")
        return
    raise BootError("No Pwn4rchy boot installation to roll back.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "apply", "rollback"))
    args = parser.parse_args()
    try:
        if args.action == "check":
            check_assets()
            preflight()
            print("Current Plymouth selection:", cmd("plymouth-set-default-theme", capture=True).strip())
            status = theme_state()
            print("Pwn4rchy theme files:", status)
            if status == "previous-known":
                print("Previous Pwn4rchy boot theme detected; apply can migrate it after backup and verification.")
            elif status == "unrecognized":
                print("Existing theme files are not recognized; they will be preserved.")
            return 0
        if os.geteuid() != 0:
            raise BootError("Use pwn boot apply --confirm or pwn boot rollback from a terminal.")
        # Reject unsupported firmware/architecture before creating state or a lock.
        # The full preflight still runs under the lock immediately afterwards.
        require_supported_platform()
        BACKUPS.mkdir(mode=0o700, exist_ok=True)
        if BACKUPS.is_symlink() or BACKUPS.stat().st_uid != 0 or BACKUPS.stat().st_mode & 0o077:
            raise BootError(f"Unexpected permissions on {BACKUPS}")
        with (BACKUPS / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            partition = preflight(write=True)
            if args.action == "apply":
                pending = list(pending_boot_transactions())
                if pending:
                    raise BootError(f"An interrupted boot transaction requires rollback or review: {pending[0]}")
                check_assets()
                apply(partition)
            else:
                rollback(partition)
        return 0
    except (BootError, OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Plymouth: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())

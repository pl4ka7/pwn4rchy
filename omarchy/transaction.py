"""Per-user file transactions with recovery across interrupted installs."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import stat
import tempfile

from common import PwnError, STATE, atomic_write, json_bytes


def read_file(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise PwnError(f"Expected a regular file: {path}")
    if not path.exists():
        return None, None
    return path.read_bytes(), stat.S_IMODE(path.stat().st_mode)


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def signature(data, mode):
    return [digest(data), mode]


def signature_at(path):
    return signature(*read_file(path))


@dataclass(frozen=True)
class Change:
    path: Path
    before: bytes | None
    before_mode: int | None
    after: bytes
    mode: int


class FilePlan:
    def __init__(self):
        self.changes = {}

    def add(self, path, data, mode=None, *, preserve=False, prior=None):
        before, existing_mode = read_file(path) if prior is None else prior
        if preserve and before is not None:
            return
        desired_mode = mode or existing_mode or 0o644
        if before != data or existing_mode != desired_mode:
            self.changes[path] = Change(path, before, existing_mode, data, desired_mode)

    def apply(self):
        if not self.changes:
            print("Desktop overlays are already current.")
            return
        history = STATE / "transactions"
        history.mkdir(parents=True, exist_ok=True, mode=0o700)
        if any(journal["status"] == "pending" for _, journal in journals()):
            raise PwnError("An interrupted desktop transaction is pending. Run pwn rollback.")
        journal_dir = Path(tempfile.mkdtemp(dir=history, prefix="desktop-"))
        entries = []
        for i, change in enumerate(self.changes.values()):
            if change.before is not None:
                atomic_write(journal_dir / str(i), change.before, 0o600)
            entries.append({
                "path": str(change.path),
                "before": signature(change.before, change.before_mode),
                "after": signature(change.after, change.mode),
            })
        journal = {"status": "pending", "entries": entries}
        metadata = journal_dir / "journal.json"
        atomic_write(metadata, json_bytes(journal), 0o600)
        print(f"Desktop transaction: {journal_dir}", flush=True)
        try:
            for change in self.changes.values():
                if read_file(change.path) != (change.before, change.before_mode):
                    raise PwnError(f"File changed during provisioning: {change.path}")
                atomic_write(change.path, change.after, change.mode)
        except BaseException:
            restore(journal_dir, journal)
            raise
        journal["status"] = "applied"
        atomic_write(metadata, json_bytes(journal), 0o600)


def journals():
    files = (STATE / "transactions").glob("desktop-*/journal.json")
    for path in sorted(files, key=lambda file: file.stat().st_mtime_ns, reverse=True):
        yield path.parent, json.loads(path.read_text())


def restore(directory, journal):
    actions = []
    for i, entry in enumerate(journal["entries"]):
        path = Path(entry["path"])
        current = signature_at(path)
        if current == entry["before"]:
            continue
        if current != entry["after"]:
            raise PwnError(
                f"Rollback found later edits: {path}. No files were restored in this attempt; "
                f"the installation may be partly applied. Review the backup at {directory}, "
                "resolve the conflict, then run pwn rollback again."
            )
        before_hash, mode = entry["before"]
        backup = (directory / str(i)).read_bytes() if before_hash else None
        if digest(backup) != before_hash:
            raise PwnError(f"Backup verification failed for {path}.")
        actions.append((path, backup, mode, entry['after']))
    for path, backup, mode, expected in reversed(actions):
        # Another process can change a file after the initial conflict scan.
        # Recheck just before touching it; earlier restores may have completed.
        if signature_at(path) != expected:
            raise PwnError(
                f"Rollback found a concurrent edit: {path}. The file was preserved; "
                f"some earlier files may have been restored. Review the backup at {directory}, "
                "resolve the conflict, then run pwn rollback again."
            )
        if backup is None:
            path.unlink()
        else:
            atomic_write(path, backup, mode)
    journal["status"] = "restored"
    atomic_write(directory / "journal.json", json_bytes(journal), 0o600)
    print(f"Restored: {directory}")


def rollback():
    for directory, journal in journals():
        if journal["status"] in {"pending", "applied"}:
            restore(directory, journal)
            return
    raise PwnError("No desktop transaction to roll back.")

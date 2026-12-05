from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3

from .profile import PROFILE, PAGE, digest, get_profile
from .identity import compatible_evidence


def now():
    return datetime.now(timezone.utc).isoformat()


def atomic_json(path, value):
    temporary = path.with_suffix(".json.tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2)
        handle.write("\n")
        handle.flush()
        os.fsync(handle.fileno())
    temporary.replace(path)


@contextmanager
def capture_lock(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "capture.lock").open("a+b") as handle:
        if handle.seek(0, 2) == 0:
            handle.write(b"\0")
            handle.flush()
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise ValueError("Another process is using this capture directory") from None
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == "nt":
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class Capture:
    def __init__(self, directory, region=None, address=None, evidence=None, resume=False, profile=PROFILE):
        selected = get_profile(profile, evidence)
        self.directory = Path(directory)
        self.path = self.directory / "capture.json"
        if self.path.exists():
            if region is not None and not resume:
                raise ValueError("Capture exists; use --resume or a new output directory")
            self.meta = json.loads(self.path.read_text(encoding="utf-8"))
        else:
            if resume or region is None:
                raise ValueError("No capture manifest to resume or verify")
            if region not in ("nor", "nand") or address is None or evidence is None:
                raise ValueError("Missing capture identity")
            if (self.directory / "pages.sqlite3").exists():
                raise ValueError("Unidentified page database; choose a new output directory")
            salt = secrets.token_hex(16)
            self.meta = {"format": "cmf-wp2-capture" if profile == PROFILE else "cmf-watch-capture",
                         "schemaVersion": 1, "profile": profile,
                         "region": region, "pageBytes": PAGE,
                         "sizeBytes": selected.nor_bytes if region == "nor" else selected.nand_bytes,
                         "salt": salt, "deviceBinding": self.binding(address, salt),
                         "evidence": evidence, "started": now(), "sessions": [],
                         "runtimeLogRestoreRequired": False, "status": "incomplete"}
            atomic_json(self.path, self.meta)
        m = self.meta
        selected = get_profile(m.get("profile"), m.get("evidence"))
        expected_format = "cmf-wp2-capture" if selected.name == PROFILE else "cmf-watch-capture"
        if (m.get("format") != expected_format or m.get("schemaVersion") != 1 or
                m.get("pageBytes") != PAGE or
                m.get("region") not in ("nor", "nand") or
                m.get("sizeBytes") != (selected.nor_bytes if m["region"] == "nor" else selected.nand_bytes)):
            raise ValueError("Unsupported capture manifest")
        if region is not None and (m["region"] != region or m["deviceBinding"] != self.binding(address, m["salt"]) or
                                   not compatible_evidence(m["evidence"], evidence)):
            raise ValueError("Capture belongs to another device, firmware layout or region")
        if region is not None and m["profile"] != profile:
            raise ValueError("Capture belongs to another device, firmware layout or region")
        database = self.directory / "pages.sqlite3"
        if (resume or region is None) and not database.is_file():
            raise ValueError("Missing capture page database")
        self.db = sqlite3.connect(database)
        self.db.execute("CREATE TABLE IF NOT EXISTS pages (offset INTEGER PRIMARY KEY, data BLOB NOT NULL, sha256 TEXT NOT NULL)")
        self.db.commit()

    @staticmethod
    def binding(address, salt):
        return hashlib.sha256((salt + address.strip().lower()).encode()).hexdigest()

    def save(self):
        atomic_json(self.path, self.meta)

    def close(self):
        self.db.close()

    def offsets(self):
        return {row[0] for row in self.db.execute("SELECT offset FROM pages")}

    def page(self, offset):
        row = self.db.execute("SELECT data,sha256 FROM pages WHERE offset=?", (offset,)).fetchone()
        if row is None or len(row[0]) != PAGE or digest(row[0]) != row[1]:
            raise ValueError(f"Missing or corrupt saved page at {offset:#x}")
        return row[0]

    def put(self, offset, data):
        if offset % PAGE or not 0 <= offset < self.meta["sizeBytes"] or len(data) != PAGE:
            raise ValueError("Invalid capture page")
        self.db.execute("INSERT INTO pages VALUES (?,?,?)", (offset, data, digest(data)))
        self.db.commit()

    def verify(self, complete=False):
        offsets = self.offsets()
        if any(offset % PAGE or not 0 <= offset < self.meta["sizeBytes"] for offset in offsets):
            raise ValueError("Page database has out-of-range offsets")
        for offset in sorted(offsets):
            self.page(offset)
        if complete and len(offsets) != self.meta["sizeBytes"] // PAGE:
            raise ValueError("Capture is incomplete")
        return offsets

    def finish(self):
        self.verify(complete=True)
        target = self.directory / (self.meta["region"] + ".bin")
        temporary = target.with_suffix(".bin.tmp")
        hasher = hashlib.sha256()
        with temporary.open("wb") as handle:
            for offset in range(0, self.meta["sizeBytes"], PAGE):
                data = self.page(offset)
                handle.write(data)
                hasher.update(data)
            handle.flush()
            os.fsync(handle.fileno())
        temporary.replace(target)
        self.meta.update(status="complete", sha256=hasher.hexdigest(), completed=now())
        self.save()
        return {"region": self.meta["region"], "bytes": self.meta["sizeBytes"],
                "sha256": self.meta["sha256"], "file": str(target),
                "captureIsAtomic": False}

    def verify_export(self):
        self.verify(complete=True)
        saved = hashlib.sha256()
        for offset in range(0, self.meta["sizeBytes"], PAGE):
            saved.update(self.page(offset))
        if saved.hexdigest() != self.meta.get("sha256"):
            raise ValueError("Page database does not match capture manifest")
        target = self.directory / (self.meta["region"] + ".bin")
        with target.open("rb") as handle:
            checksum = hashlib.file_digest(handle, "sha256").hexdigest()
        if target.stat().st_size != self.meta["sizeBytes"] or checksum != self.meta.get("sha256"):
            raise ValueError("Exported dump does not match capture manifest")
        return {"status": "verified", "region": self.meta["region"], "bytes": target.stat().st_size,
                "sha256": checksum, "runtimeLogRestoreRequired": self.meta["runtimeLogRestoreRequired"]}

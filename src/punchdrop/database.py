import json
import re
import secrets
import threading
from pathlib import Path
from typing import Any, Literal

import iroh
import keyring
from sqlcipher3 import dbapi2 as sqlite

from punchdrop.models import DeviceKind, Settings, TransferDirection

DEFAULT_DB_PATH = Path.home() / ".punchdrop" / "punchdrop.db"
SERVICE_NAME = "PunchDrop"
DB_KEY_NAME = "Database_Key"

# Tracks database structure changes.
SCHEMA_VERSION = 1

# Allowed transfer history statuses.
HistoryStatus = Literal["complete", "failed", "rejected"]

# Allowed device types and transfer directions.
KINDS: tuple[DeviceKind, ...] = ("phone", "laptop", "desktop", "unknown")
DIRECTIONS: tuple[TransferDirection, ...] = ("send", "receive")
STATUSES: tuple[HistoryStatus, ...] = ("complete", "failed", "rejected")

# Makes sure the encryption key is exactly 64 hexadecimal characters.
_KEY_PATTERN = re.compile(r"[0-9a-fA-F]{64}")


class StorageError(Exception):
    """The database could not be opened or the data was rejected."""


# Fallback to shorten device IDs when no nickname is available.
def short_id(full_id: str) -> str:
    return f"{full_id[:8]}…{full_id[-4:]}"


def get_db_key() -> str:
    """Return the database key, creating it in the keychain on first use."""
    stored = keyring.get_password(SERVICE_NAME, DB_KEY_NAME)
    if stored is not None:
        return stored
    key = secrets.token_hex(32)
    keyring.set_password(SERVICE_NAME, DB_KEY_NAME, key)
    return key


# Generates the current UTC timestamp.
NOW = "(strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))"

# Creates the tables used to store devices, transfers, and settings.
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS trusted_connections (
    device_id   TEXT PRIMARY KEY,
    nickname    TEXT NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'unknown'
                CHECK (kind IN ('phone', 'laptop', 'desktop', 'unknown')),
    auto_accept INTEGER NOT NULL DEFAULT 0 CHECK (auto_accept IN (0, 1)),
    created_at  TEXT NOT NULL DEFAULT {NOW}
);

CREATE TABLE IF NOT EXISTS blocked_devices (
    device_id  TEXT PRIMARY KEY,
    nickname   TEXT,
    kind       TEXT NOT NULL DEFAULT 'unknown'
               CHECK (kind IN ('phone', 'laptop', 'desktop', 'unknown')),
    blocked_at TEXT NOT NULL DEFAULT {NOW}
);

CREATE TABLE IF NOT EXISTS transfers (
    transfer_id TEXT PRIMARY KEY,
    peer_id     TEXT NOT NULL,
    peer_name   TEXT NOT NULL,
    file_name   TEXT NOT NULL,
    size        INTEGER NOT NULL CHECK (size >= 0),
    direction   TEXT NOT NULL CHECK (direction IN ('send', 'receive')),
    status      TEXT NOT NULL CHECK (status IN ('complete', 'failed', 'rejected')),
    error       TEXT,
    created_at  TEXT NOT NULL DEFAULT {NOW}
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Storage:
    def __init__(self, path: Path | str | None = None, key: str | None = None) -> None:
        self._lock = threading.RLock()
        path = str(path if path is not None else DEFAULT_DB_PATH)

        # Create the database folder if it doesn't already exist.
        if path != ":memory:":
            Path(path).parent.mkdir(mode=0o700, parents=True, exist_ok=True)

        key = key if key is not None else get_db_key()

        # Only allow encryption keys containing 64 hexadecimal characters.
        if not _KEY_PATTERN.fullmatch(key):
            raise StorageError("The database key must be 64 hex characters.")

        # Allows database access across threads; the lock protects each operation.
        self._db = sqlite.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite.Row

        try:
            _ = self._db.execute(f"PRAGMA key = \"x'{key}'\"")

            # A wrong key fails when the database is first read.
            _ = self._db.execute("SELECT count(*) FROM sqlite_master")
            self._migrate()
        except sqlite.DatabaseError as error:
            self._db.close()
            raise StorageError(
                "Could not open the database."
            ) from error

    # Checks the database version and creates tables if needed.
    def _migrate(self) -> None:
        version: int = self._db.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            self._db.executescript(SCHEMA)
        self._db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        self._db.commit()

    def close(self) -> None:
        with self._lock:
            self._db.close()

    def __enter__(self) -> "Storage":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    # Helpers for retrieving multiple rows or a single row as dictionaries.
    def _all(self, sql: str, params: tuple[object, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(row) for row in self._db.execute(sql, params).fetchall()]

    def _one(self, sql: str, params: tuple[object, ...] = ()) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(sql, params).fetchone()
        return dict(row) if row else None

    # Trusted connections

    def save_connection(
        self, device_id: str, nickname: str, kind: DeviceKind | None = None
    ) -> None:
        """
        Insert a trusted device, or update it if already saved.
        - New device, no kind given: saved as "unknown".
        - Existing device, no kind given: keeps whatever kind it had.
        - Any device, kind given: the kind is set to what was passed.

        auto_accept is never changed here. Trusting a device also lifts any old
        block on it.
        """
        device_id = _require_id(device_id)
        _require(kind is None or kind in KINDS, f"Unknown device kind: {kind!r}")
        name = nickname.strip() or short_id(device_id)

        with self._lock, self._db as db:
            # Update the existing device instead of creating a duplicate.
            _ = db.execute(
                "INSERT INTO trusted_connections (device_id, nickname, kind) "
                "VALUES (?, ?, COALESCE(?, 'unknown')) "
                "ON CONFLICT(device_id) DO UPDATE SET "
                "nickname = excluded.nickname, kind = COALESCE(?, kind)",
                (device_id, name, kind, kind),
            )

            # A trusted device should no longer be in the blocked list.
            _ = db.execute(
                "DELETE FROM blocked_devices WHERE device_id = ?", (device_id,)
            )

    def list_connections(self) -> list[dict[str, Any]]:
        rows = self._all("SELECT * FROM trusted_connections ORDER BY created_at, rowid")
        return [_trusted(row) for row in rows]

    def get_connection(self, device_id: str) -> dict[str, Any] | None:
        row = self._one(
            "SELECT * FROM trusted_connections WHERE device_id = ?", (device_id,)
        )
        return _trusted(row) if row else None

    def is_trusted(self, device_id: str) -> bool:
        return self.get_connection(device_id) is not None

    def rename_connection(self, device_id: str, nickname: str) -> bool:
        """Change a nickname (blank -> short ID). False if the device is unknown."""
        name = nickname.strip() or short_id(device_id)
        with self._lock, self._db as db:
            cursor = db.execute(
                "UPDATE trusted_connections SET nickname = ? WHERE device_id = ?",
                (name, device_id),
            )
            return cursor.rowcount > 0

    def set_auto_accept(self, device_id: str, enabled: bool) -> bool:
        """Turn auto-accept on or off for one device. False if it isn't trusted."""
        with self._lock, self._db as db:
            cursor = db.execute(
                "UPDATE trusted_connections SET auto_accept = ? WHERE device_id = ?",
                (1 if enabled else 0, device_id),
            )
            return cursor.rowcount > 0

    def delete_connection(self, device_id: str) -> bool:
        """Remove a trusted device. Transfer history is left alone."""
        with self._lock, self._db as db:
            cursor = db.execute(
                "DELETE FROM trusted_connections WHERE device_id = ?", (device_id,)
            )
            return cursor.rowcount > 0

    # Blocked devices

    def block_device(
        self,
        device_id: str,
        nickname: str | None = None,
        kind: DeviceKind | None = None,
    ) -> None:
        """
        Block a device, if it was trusted, it moves from
        trusted_connections to blocked_devices (nickname and kind carry over) in
        one transaction. Past transfers stay in the history.
        """
        device_id = _require_id(device_id)
        _require(kind is None or kind in KINDS, f"Unknown device kind: {kind!r}")

        with self._lock, self._db as db:
            # Get the device's saved information before removing it from trusted devices.
            row = db.execute(
                "SELECT nickname, kind FROM trusted_connections WHERE device_id = ?",
                (device_id,),
            ).fetchone()

            if row:
                nickname = nickname or row["nickname"]
                kind = kind or row["kind"]

            # Add the device to the blocked list, avoiding duplicate entries.
            _ = db.execute(
                "INSERT INTO blocked_devices (device_id, nickname, kind) "
                "VALUES (?, ?, COALESCE(?, 'unknown')) ON CONFLICT(device_id) DO NOTHING",
                (device_id, nickname, kind),
            )

            _ = db.execute(
                "DELETE FROM trusted_connections WHERE device_id = ?", (device_id,)
            )

    def unblock_device(self, device_id: str) -> bool:
        """Unblock. The device is NOT trusted again; it must be re-added."""
        with self._lock, self._db as db:
            cursor = db.execute(
                "DELETE FROM blocked_devices WHERE device_id = ?", (device_id,)
            )
            return cursor.rowcount > 0

    def list_blocked(self) -> list[dict[str, Any]]:
        return self._all(
            "SELECT * FROM blocked_devices ORDER BY blocked_at DESC, rowid DESC"
        )

    def is_blocked(self, device_id: str) -> bool:
        row = self._one("SELECT 1 FROM blocked_devices WHERE device_id = ?", (device_id,))
        return row is not None

    # Transfer history

    def add_transfer(
        self,
        transfer_id: str,
        peer_id: str,
        peer_name: str,
        file_name: str,
        size: int,
        direction: TransferDirection,
        status: HistoryStatus,
        error: str | None = None,
    ) -> None:
        """
        Record a finished transfer. transfer_id is
        the app's own id, and saving the same id twice just updates its status.
        peer_name is a copy of the nickname at the time, so history stays
        readable after the connection is deleted.
        """
        _require(direction in DIRECTIONS, f"Unknown direction: {direction!r}")
        _require(status in STATUSES, f"Unknown status: {status!r}")
        _require(size >= 0, "Size cannot be negative")
        _require(bool(transfer_id.strip()), "Transfer ID cannot be blank")
        peer_id = _require_id(peer_id)
        name = peer_name.strip() or short_id(peer_id)

        with self._lock, self._db as db:
            # If this transfer ID already exists, update its status and error.
            _ = db.execute(
                "INSERT INTO transfers (transfer_id, peer_id, peer_name, file_name, "
                "size, direction, status, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(transfer_id) DO UPDATE SET "
                "status = excluded.status, error = excluded.error",
                (transfer_id, peer_id, name, file_name, size, direction, status, error),
            )

    def list_transfers(self, limit: int | None = None) -> list[dict[str, Any]]:
        """Newest first."""
        sql = "SELECT * FROM transfers ORDER BY created_at DESC, rowid DESC"
        if limit is None:
            return self._all(sql)
        return self._all(sql + " LIMIT ?", (max(0, limit),))

    def delete_transfer(self, transfer_id: str) -> bool:
        """Remove one history entry. Connections and files are not touched."""
        with self._lock, self._db as db:
            cursor = db.execute(
                "DELETE FROM transfers WHERE transfer_id = ?", (transfer_id,)
            )
            return cursor.rowcount > 0

    # Settings

    def get_settings(self) -> Settings:
        """Saved settings, or the user's Downloads folder if none were saved."""
        saved = {
            row["key"]: json.loads(row["value"])
            for row in self._all("SELECT key, value FROM settings")
        }
        default_dir = str(Path.home() / "Downloads")
        return Settings(save_dir=saved.get("save_dir", default_dir))

    def update_settings(self, save_dir: str | None = None) -> Settings:
        """Save whichever values are given and return all settings."""
        updates: dict[str, str] = {}
        if save_dir is not None:
            _require(bool(save_dir.strip()), "Save folder cannot be blank")
            updates["save_dir"] = save_dir.strip()

        with self._lock, self._db as db:
            for key, value in updates.items():
                _ = db.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value)),
                )
        return self.get_settings()


# Converts the database's 0/1 auto_accept value into a Python True/False.
def _trusted(row: dict[str, Any]) -> dict[str, Any]:
    row["auto_accept"] = bool(row["auto_accept"])
    return row


# Raises an error when a validation condition is not met.
def _require(condition: bool, message: str) -> None:
    if not condition:
        raise StorageError(message)


# Cleans and validates a device ID using Iroh.
def _require_id(device_id: str) -> str:
    device_id = device_id.strip()

    try:
        iroh.EndpointId.from_string(device_id)
    except iroh.IrohError as error:
        raise StorageError("Invalid device ID") from error

    return device_id
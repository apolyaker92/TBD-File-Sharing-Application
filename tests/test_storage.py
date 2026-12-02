import tempfile
import unittest
from pathlib import Path

from punchdrop.database import Storage, StorageError


class TestStorage(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.key = "a" * 64

        self.storage = Storage(self.db_path, self.key)
        self.addCleanup(self.storage.close)

    def add_transfer(self, transfer_id="transfer-1", **kwargs):
        defaults = {
            "peer_id": "a" * 64,
            "peer_name": "Laptop",
            "file_name": "test.txt",
            "size": 100,
            "direction": "send",
            "status": "complete",
        }
        defaults.update(kwargs)

        self.storage.add_transfer(transfer_id, **defaults)

    # Database initialization

    def test_creates_database_and_tables(self):
        tables = {
            row["name"]
            for row in self.storage._db.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }

        self.assertTrue(self.db_path.exists())
        self.assertTrue({
            "trusted_connections",
            "blocked_devices",
            "transfers",
            "settings",
        }.issubset(tables))

    def test_schema_version(self):
        version = self.storage._db.execute(
            "PRAGMA user_version"
        ).fetchone()[0]

        self.assertEqual(version, 1)

    def test_reopens_database(self):
        self.storage.save_connection("a" * 64, "Laptop", "laptop")
        self.storage.close()

        reopened = Storage(self.db_path, self.key)
        self.addCleanup(reopened.close)

        self.assertTrue(reopened.is_trusted("a" * 64))

    def test_rejects_wrong_encryption_key(self):
        self.storage.close()

        with self.assertRaises(StorageError):
            Storage(self.db_path, "b" * 64)

    def test_in_memory_database(self):
        storage = Storage(":memory:", self.key)
        self.addCleanup(storage.close)

        self.assertEqual(storage.list_connections(), [])

    # Trusted connections

    def test_save_and_get_connection(self):
        self.storage.save_connection("a" * 64, "Laptop", "laptop")

        connection = self.storage.get_connection("a" * 64)

        self.assertEqual(connection["nickname"], "Laptop")
        self.assertEqual(connection["kind"], "laptop")

    def test_connection_without_nickname(self):
        device_id = "a" * 64
        self.storage.save_connection(device_id, "")

        connection = self.storage.get_connection(device_id)

        self.assertEqual(
            connection["nickname"],
            f"{device_id[:8]}…{device_id[-4:]}",
        )

    def test_rename_connection(self):
        self.storage.save_connection("a" * 64, "Old Name")
        self.storage.rename_connection("a" * 64, "New Name")

        self.assertEqual(
            self.storage.get_connection("a" * 64)["nickname"],
            "New Name",
        )

    def test_auto_accept(self):
        self.storage.save_connection("a" * 64, "Laptop")
        self.storage.set_auto_accept("a" * 64, True)

        self.assertTrue(
            self.storage.get_connection("a" * 64)["auto_accept"]
        )

    def test_delete_connection(self):
        self.storage.save_connection("a" * 64, "Laptop")
        self.storage.delete_connection("a" * 64)

        self.assertFalse(self.storage.is_trusted("a" * 64))

    # Blocked devices

    def test_block_device(self):
        self.storage.block_device("a" * 64, "Laptop", "laptop")

        self.assertTrue(self.storage.is_blocked("a" * 64))

    def test_blocking_trusted_device_moves_it_to_blocked(self):
        self.storage.save_connection("a" * 64, "Laptop", "laptop")
        self.storage.block_device("a" * 64)

        self.assertFalse(self.storage.is_trusted("a" * 64))
        self.assertTrue(self.storage.is_blocked("a" * 64))
        self.assertEqual(self.storage.list_blocked()[0]["nickname"], "Laptop")

    def test_unblock_device(self):
        self.storage.block_device("a" * 64)
        self.storage.unblock_device("a" * 64)

        self.assertFalse(self.storage.is_blocked("a" * 64))
        self.assertFalse(self.storage.is_trusted("a" * 64))

    # Transfer history

    def test_add_and_list_transfer(self):
        self.add_transfer()

        transfers = self.storage.list_transfers()

        self.assertEqual(len(transfers), 1)
        self.assertEqual(transfers[0]["file_name"], "test.txt")

    def test_transfers_are_newest_first(self):
        self.add_transfer("first")
        self.add_transfer("second")

        transfers = self.storage.list_transfers()

        self.assertEqual(transfers[0]["transfer_id"], "second")

    def test_update_existing_transfer(self):
        self.add_transfer(status="failed")
        self.add_transfer(status="complete")

        transfers = self.storage.list_transfers()

        self.assertEqual(len(transfers), 1)
        self.assertEqual(transfers[0]["status"], "complete")

    def test_delete_transfer(self):
        self.add_transfer()
        self.storage.delete_transfer("transfer-1")

        self.assertEqual(self.storage.list_transfers(), [])

    # Settings

    def test_default_settings(self):
        self.assertEqual(
            self.storage.get_settings()["save_dir"],
            str(Path.home() / "Downloads"),
        )

    def test_update_settings(self):
        self.storage.update_settings(save_dir="MyFiles")

        self.assertEqual(
            self.storage.get_settings()["save_dir"],
            "MyFiles",
        )

    # Validation

    def test_rejects_invalid_device_information(self):
        with self.assertRaises(StorageError):
            self.storage.save_connection("invalid-id", "Laptop")

        with self.assertRaises(StorageError):
            self.storage.save_connection("a" * 64, "Laptop", "tablet")

    def test_rejects_invalid_transfer_information(self):
        with self.assertRaises(StorageError):
            self.add_transfer(direction="upload")

        with self.assertRaises(StorageError):
            self.add_transfer(status="pending")

        with self.assertRaises(StorageError):
            self.add_transfer(size=-1)

    def test_rejects_empty_save_directory(self):
        with self.assertRaises(StorageError):
            self.storage.update_settings(save_dir="   ")


if __name__ == "__main__":
    unittest.main()
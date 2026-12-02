import tempfile
import time
import unittest
from pathlib import Path

import iroh

from punchdrop.api import Api, EventSender
from punchdrop.node import Node
from punchdrop.database import Storage

TIMEOUT = 30


def start_app(save_dir: Path) -> tuple[Api, Node]:
    key = iroh.SecretKey.generate()
    node = Node(key)
    storage = Storage(":memory:", "a" * 64)
    api = Api(key, node, EventSender(), storage)
    storage.update_settings(save_dir=str(save_dir)) # pyright: ignore[reportPrivateUsage]
    node.start()
    assert node.wait_until_ready(TIMEOUT)
    return api, node


def wait_until_done(api: Api, count: int) -> list[str]:
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        statuses = [t["status"] for t in api.list_transfers()]
        if len(statuses) == count and all(
            s in ("complete", "failed") for s in statuses
        ):
            return statuses
        time.sleep(0.1)
    raise TimeoutError([t["status"] for t in api.list_transfers()])


class TestSendBetweenApps(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.outbox = root / "outbox"
        self.outbox.mkdir()
        self.inbox = root / "inbox"
        self.alice, alice_node = start_app(root / "alice-downloads")
        self.bob, bob_node = start_app(self.inbox)
        self.addCleanup(alice_node.stop)
        self.addCleanup(bob_node.stop)
        self.bob_id = self.bob.get_device()["id"]
        ticket = self.bob.get_device()["ticket"]
        assert ticket is not None
        result = self.alice.verify_device(ticket)
        assert result["ok"], result
        self.alice_id = self.alice.get_device()["id"]

    def test_files_arrive_and_both_sides_see_progress(self):
        _ = self.bob.save_connection(self.alice_id, "Alice")
        _ = self.bob.set_auto_accept(self.alice_id, True)
        a = self.outbox / "a.txt"
        b = self.outbox / "b.bin"
        _ = a.write_bytes(b"hello")
        _ = b.write_bytes(bytes(range(256)) * 1000)

        _ = self.alice.send_files(self.bob_id, [str(a), str(b)])

        self.assertEqual(wait_until_done(self.alice, 2), ["complete", "complete"])
        self.assertEqual(wait_until_done(self.bob, 2), ["complete", "complete"])
        self.assertEqual((self.inbox / "a.txt").read_bytes(), b"hello")
        self.assertEqual((self.inbox / "b.bin").read_bytes(), b.read_bytes())
        received = {t["file_name"]: t for t in self.bob.list_transfers()}
        self.assertEqual(received["b.bin"]["bytes_transferred"], 256_000)
        self.assertEqual(received["b.bin"]["direction"], "receive")

    def test_contacts_without_auto_accept_are_declined(self):
        _ = self.bob.save_connection(self.alice_id, "Alice")
        self.assert_declined()

    def test_strangers_are_declined(self):
        self.assert_declined()

    def assert_declined(self):
        a = self.outbox / "a.txt"
        _ = a.write_bytes(b"hello")

        _ = self.alice.send_files(self.bob_id, [str(a)])

        self.assertEqual(wait_until_done(self.alice, 1), ["failed"])
        self.assertEqual(
            self.alice.list_transfers()[0]["error"], "Declined by the other device"
        )
        self.assertFalse(self.inbox.exists())


if __name__ == "__main__":
    unittest.main()

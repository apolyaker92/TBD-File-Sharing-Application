import tempfile
import time
import unittest
from pathlib import Path

import iroh

from punchdrop.api import Api, EventSender
from punchdrop.database import Storage
from punchdrop.node import Node

TIMEOUT = 30


def start_app(save_dir: Path) -> tuple[Api, Node]:
    key = iroh.SecretKey.generate()
    node = Node(key)
    storage = Storage(":memory:", "a" * 64)
    api = Api(key, node, EventSender(), storage)
    storage.update_settings(save_dir=str(save_dir))  # pyright: ignore[reportPrivateUsage]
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


def wait_for(check, what: str):
    deadline = time.monotonic() + TIMEOUT
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.1)
    raise TimeoutError(what)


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
        self.alice_id = self.alice.get_device()["id"]

    def request(self):
        """Alice adds Bob, and Bob gets her request."""
        ticket = self.bob.get_device()["ticket"]
        assert ticket is not None
        result = self.alice.add_connection(ticket, "Bob")
        assert result["ok"], result
        wait_for(lambda: self.bob.list_requests(), "Bob never got the request")

    def connect(self):
        """Alice adds Bob and Bob accepts, so they trust each other."""
        self.request()
        self.bob.accept_request(self.alice_id)
        wait_for(
            lambda: not self.alice.list_connections()[0]["pending"],
            "Alice never heard that Bob accepted",
        )

    def test_request_and_accept_connect_both_apps(self):
        self.request()
        [request] = self.bob.list_requests()
        self.assertEqual(request["id"], self.alice_id)
        self.assertEqual(request["name"], self.alice.get_device()["name"])
        [waiting] = self.alice.list_connections()
        self.assertTrue(waiting["pending"])

        self.bob.accept_request(self.alice_id)
        wait_for(
            lambda: not self.alice.list_connections()[0]["pending"],
            "Alice never heard that Bob accepted",
        )
        [alice_side] = self.alice.list_connections()
        [bob_side] = self.bob.list_connections()
        self.assertEqual(alice_side["name"], "Bob")
        self.assertNotEqual(alice_side["kind"], "unknown")
        self.assertFalse(bob_side["pending"])
        self.assertEqual(self.bob.list_requests(), [])

    def test_trusted_devices_reconnect_after_dropping(self):
        self.connect()
        self.alice._node.disconnect(self.bob_id)  # pyright: ignore[reportPrivateUsage]
        wait_for(
            lambda: not self.alice.list_connections()[0]["online"],
            "Alice never noticed the drop",
        )
        self.alice._retry()  # pyright: ignore[reportPrivateUsage]
        wait_for(
            lambda: self.alice.list_connections()[0]["online"],
            "Alice never reconnected",
        )

    def test_blocked_request_stays_pending(self):
        self.request()
        self.bob.block_device(self.alice_id)
        time.sleep(1)
        [waiting] = self.alice.list_connections()
        self.assertTrue(waiting["pending"])
        self.assertEqual(self.bob.list_requests(), [])
        self.assertEqual(self.bob.list_blocked()[0]["id"], self.alice_id)

    def test_files_arrive_and_both_sides_see_progress(self):
        self.connect()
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

    def test_contacts_without_auto_accept_are_asked(self):
        self.connect()
        request = self.send_and_wait_for_prompt()
        self.assertEqual(request["files"], ["a.txt"])
        self.bob.answer_transfer(request["id"], True)
        self.assertEqual(wait_until_done(self.alice, 1), ["complete"])
        self.assertEqual((self.inbox / "a.txt").read_bytes(), b"hello")

    def test_declining_the_prompt(self):
        self.connect()
        request = self.send_and_wait_for_prompt()
        self.bob.answer_transfer(request["id"], False)
        self.assert_declined()

    def test_devices_that_were_not_accepted_are_declined(self):
        self.request()
        self.send_a()
        self.assert_declined()

    def send_a(self):
        a = self.outbox / "a.txt"
        _ = a.write_bytes(b"hello")
        _ = self.alice.send_files(self.bob_id, [str(a)])

    def send_and_wait_for_prompt(self):
        self.send_a()
        wait_for(lambda: self.bob.list_transfer_requests(), "Bob was never asked")
        return self.bob.list_transfer_requests()[0]

    def assert_declined(self):
        self.assertEqual(wait_until_done(self.alice, 1), ["failed"])
        self.assertEqual(
            self.alice.list_transfers()[0]["error"], "Declined by the other device"
        )
        self.assertFalse(self.inbox.exists())


if __name__ == "__main__":
    unittest.main()

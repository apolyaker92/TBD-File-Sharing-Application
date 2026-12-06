import asyncio
import json
import threading
import time
import unittest
from unittest import mock

import iroh
import pyperclip

import punchdrop.api as api_module
from punchdrop import transfer
from punchdrop.api import (
    FOLDER_DIALOG,
    MAX_STRANGERS,
    Api,
    EventSender,
    describe_status,
    short_id,
)
from punchdrop.database import Storage
from punchdrop.node import PeerConnected


class FakeNode:
    def __init__(self, status="online", reachable=True):
        self.status = status
        self.reachable = reachable
        self.connected = set()
        self.submitted = []
        self.disconnected = []

    def ticket(self):
        return "endpointfake" if self.status == "online" else None

    def connected_ids(self):
        return list(self.connected)

    def is_connected(self, device_id):
        return device_id in self.connected

    def path(self, device_id):
        return (
            "direct via 192.168.1.5:1234, 3 ms" if device_id in self.connected else None
        )

    def submit(self, coro):
        # Record what would run on the node's loop, without running it.
        self.submitted.append(coro.cr_code.co_name)
        coro.close()

    def disconnect(self, device_id):
        self.disconnected.append(device_id)


class FakeSend:
    def __init__(self):
        self.data = b""
        self.finished = False
        self.reset_called = False

    async def write_all(self, data):
        self.data += data

    async def finish(self):
        self.finished = True

    async def reset(self, _code):
        self.reset_called = True


class FakeRecv:
    async def stop(self, _code):
        pass


class FakeStream:
    def __init__(self):
        self.sent = FakeSend()

    def send(self):
        return self.sent

    def recv(self):
        return FakeRecv()


class FakeWindow:
    def __init__(self):
        self.scripts = []
        self.evaluated = threading.Event()
        self.dialogs = []
        self.chosen = None

    def evaluate_js(self, script):
        self.scripts.append(script)
        self.evaluated.set()

    def create_file_dialog(self, dialog_type, directory="", allow_multiple=False):
        self.dialogs.append((dialog_type, directory))
        return self.chosen


class TestApi(unittest.TestCase):
    def setUp(self):
        self.key = iroh.SecretKey.generate()
        self.node = FakeNode()
        self.events = EventSender()
        self.storage = Storage(":memory:", "a" * 64)
        self.addCleanup(self.storage.close)
        self.api = Api(self.key, self.node, self.events, self.storage)
        self.other_id = str(iroh.SecretKey.generate().public())

    def test_get_device_uses_our_key(self):
        device = self.api.get_device()
        self.assertEqual(device["id"], str(self.key.public()))
        self.assertEqual(device["short_id"], short_id(device["id"]))
        self.assertEqual(device["status"], "online")
        self.assertFalse(device["name"].endswith(".local"))

    def test_short_id_format(self):
        self.assertEqual(short_id("abcdefgh" + "0" * 52 + "wxyz"), "abcdefgh…wxyz")

    def test_starts_with_no_connections(self):
        self.assertEqual(self.api.list_connections(), [])

    def add(self, nickname="Cole", device_id=None):
        result = self.api.add_connection(device_id or self.other_id, nickname)
        assert result["ok"], result
        return result["connections"]

    def receive_trust(self, name="Cole's PC", kind="laptop", device_id=None):
        """Another device tells us it trusts us. Returns what we wrote back."""
        stream = FakeStream()
        message = {"type": "trust", "version": 1, "name": name, "kind": kind}
        asyncio.run(self.api._on_trust(device_id or self.other_id, stream, message))
        return stream.sent

    def test_add_saves_a_pending_device_and_sends_the_request(self):
        [connection] = self.add("  Cole's laptop \n")
        self.assertEqual(connection["name"], "Cole's laptop")
        self.assertTrue(connection["pending"])
        self.assertEqual(
            connection["status"], "Request will be sent when the device is online"
        )
        self.assertEqual(self.node.submitted, ["_introduce"])

    def test_add_accepts_ticket(self):
        addr = iroh.EndpointAddr(iroh.EndpointId.from_string(self.other_id), None, [])
        ticket = str(iroh.EndpointTicket.from_addr(addr))
        [connection] = self.add(device_id=ticket)
        self.assertEqual(connection["id"], self.other_id)

    def test_add_rejects_garbage(self):
        for text in ("pd1q7f3a", "", "endpointnotreal"):
            self.assertEqual(
                self.api.add_connection(text, "x"), {"ok": False, "reason": "invalid"}
            )
        self.assertEqual(self.api.list_connections(), [])

    def test_add_rejects_own_id(self):
        self.assertEqual(
            self.api.add_connection(str(self.key.public()), "me"),
            {"ok": False, "reason": "self"},
        )

    def test_add_without_nickname_uses_short_id(self):
        [connection] = self.add("   ")
        self.assertEqual(connection["name"], short_id(self.other_id))

    def test_adding_twice_does_not_duplicate(self):
        self.add("Cole")
        connections = self.add("Cole's laptop")
        self.assertEqual(len(connections), 1)
        self.assertEqual(connections[0]["name"], "Cole's laptop")

    def test_request_from_a_new_device_waits_for_an_answer(self):
        reply = self.receive_trust()
        self.assertIn(b'"ok"', reply.data)
        self.assertEqual(self.api.list_connections(), [])
        [request] = self.api.list_requests()
        self.assertEqual(request["name"], "Cole's PC")
        self.assertEqual(request["kind"], "laptop")

    def test_accepting_a_request_connects_both_ways(self):
        self.receive_trust()
        self.api.accept_request(self.other_id)
        self.assertEqual(self.api.list_requests(), [])
        [connection] = self.api.list_connections()
        self.assertFalse(connection["pending"])
        self.assertEqual(connection["name"], "Cole's PC")
        self.assertEqual(connection["kind"], "laptop")
        self.assertEqual(self.node.submitted, ["_introduce"])

    def test_adding_a_device_that_already_asked_connects_both_ways(self):
        self.receive_trust()
        [connection] = self.add("")
        self.assertFalse(connection["pending"])
        self.assertEqual(connection["name"], "Cole's PC")
        self.assertEqual(self.api.list_requests(), [])

    def test_answer_to_our_request_completes_the_connection(self):
        self.add("Cole")
        self.receive_trust(name="Cole's PC", kind="desktop")
        [connection] = self.api.list_connections()
        self.assertFalse(connection["pending"])
        self.assertEqual(connection["name"], "Cole")  # the nickname we chose stays
        self.assertEqual(connection["kind"], "desktop")
        self.assertEqual(self.api.list_requests(), [])

    def test_answer_fills_in_a_missing_nickname(self):
        self.add("")
        self.receive_trust(name="Cole's PC")
        [connection] = self.api.list_connections()
        self.assertEqual(connection["name"], "Cole's PC")

    def test_mutual_connection_shows_live_status(self):
        self.add("Cole")
        self.receive_trust()
        self.node.connected.add(self.other_id)
        [connection] = self.api.list_connections()
        self.assertTrue(connection["online"])
        self.assertEqual(connection["status"], "Direct connection")

    def test_disconnected_contact_shows_offline(self):
        self.add("Cole")
        self.receive_trust()
        [connection] = self.api.list_connections()
        self.assertFalse(connection["online"])
        self.assertEqual(connection["status"], "Not connected")

    def test_blocking_a_request(self):
        self.receive_trust()
        self.api.block_device(self.other_id)
        self.assertEqual(self.api.list_requests(), [])
        [blocked] = self.api.list_blocked()
        self.assertEqual(blocked["id"], self.other_id)
        self.assertEqual(blocked["name"], "Cole's PC")
        self.assertEqual(self.node.disconnected, [self.other_id])
        self.assertFalse(self.node.allow(self.other_id))

    def test_blocked_devices_get_no_answer(self):
        self.api.block_device(self.other_id)
        with self.assertRaises(transfer.TransferError):
            self.receive_trust()
        self.assertEqual(self.api.list_requests(), [])

    def watch_events(self):
        window = FakeWindow()
        self.events.window = window
        return window

    def event_names(self, window):
        # Events are sent on their own threads; give them a moment to land.
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            time.sleep(0.05)
        return [
            json.loads(s[s.index("detail: ") + 8 : s.rindex("}))")].strip())["name"]
            for s in window.scripts
        ]

    def test_repeated_requests_only_notify_once(self):
        window = self.watch_events()
        self.receive_trust()
        self.receive_trust(name="Renamed")
        names = self.event_names(window)
        self.assertEqual(names.count("connection_request"), 1)
        self.assertEqual(self.api.list_requests()[0]["name"], "Renamed")

    def test_request_toast_uses_the_saved_name(self):
        window = self.watch_events()
        self.receive_trust(name="")
        [script] = [s for s in window.scripts if "connection_request" in s]
        self.assertIn('"name": ' + json.dumps(short_id(self.other_id)), script)

    def test_strangers_coming_and_going_are_not_sent_to_the_screen(self):
        window = self.watch_events()
        self.api._on_node_event(PeerConnected(self.other_id, "direct", True))
        self.assertNotIn("peer_connected", self.event_names(window))

    def test_only_a_limited_number_of_strangers_can_connect(self):
        strangers = [
            str(iroh.SecretKey.generate().public()) for _ in range(MAX_STRANGERS)
        ]
        self.node.connected.update(strangers)
        newcomer = str(iroh.SecretKey.generate().public())
        self.assertFalse(self.api._allow(newcomer))
        # Devices we trust or that already asked still get in.
        self.add("Cole")
        self.assertTrue(self.api._allow(self.other_id))

    def test_waiting_requests_do_not_skip_the_stranger_limit(self):
        self.receive_trust()  # leaves a request
        strangers = [
            str(iroh.SecretKey.generate().public()) for _ in range(MAX_STRANGERS)
        ]
        self.node.connected.update(strangers)
        self.assertFalse(self.api._allow(self.other_id))

    def test_strangers_get_one_stream_at_a_time(self):
        stream = FakeStream()
        self.api._busy_strangers.add(self.other_id)
        asyncio.run(self.api._on_stream(self.other_id, stream))
        self.assertTrue(stream.sent.reset_called)

    def test_request_names_lose_invisible_characters(self):
        self.receive_trust(name="Cole\u202e's PC\u200b")
        self.assertEqual(self.api.list_requests()[0]["name"], "Cole's PC")

    def test_unblocking(self):
        self.api.block_device(self.other_id)
        self.api.unblock_device(self.other_id)
        self.assertEqual(self.api.list_blocked(), [])
        self.assertTrue(self.node.allow(self.other_id))

    def test_remove_connection(self):
        _ = self.add("Cole")
        self.assertEqual(self.api.remove_connection(self.other_id), [])
        self.assertEqual(self.api.list_connections(), [])

    def test_removed_contacts_can_no_longer_send(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        _ = self.add("Cole")
        _ = self.api.set_auto_accept(self.other_id, True)
        _ = self.api.remove_connection(self.other_id)
        self.assertFalse(self.should_accept(self.other_id, offer))

    def test_auto_accept_is_off_for_new_contacts(self):
        [connection] = self.add("Cole")
        self.assertFalse(connection["auto_accept"])

    def test_auto_accept_is_per_contact_and_survives_a_rename(self):
        _ = self.add("Cole")
        [connection] = self.api.set_auto_accept(self.other_id, True)
        self.assertTrue(connection["auto_accept"])
        [connection] = self.add("Cole's laptop")
        self.assertTrue(connection["auto_accept"])

    def should_accept(self, device_id, offer, answer=None):
        """Run _should_accept, answering the prompt with `answer` if it asks."""

        async def run():
            task = asyncio.create_task(self.api._should_accept(device_id, offer))
            await asyncio.sleep(0)
            for request in self.api.list_transfer_requests():
                self.api.answer_transfer(request["id"], answer)
            return await task

        return asyncio.run(run())

    def test_auto_accept_contacts_send_without_asking(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        _ = self.add("Cole")
        _ = self.api.set_auto_accept(self.other_id, True)
        self.assertTrue(self.should_accept(self.other_id, offer))

    def test_strangers_are_refused_without_asking(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        stranger = str(iroh.SecretKey.generate().public())
        self.assertFalse(self.should_accept(stranger, offer, answer=True))

    def test_other_contacts_are_asked(self):
        offer = transfer.Offer(
            [transfer.FileOffer("a.txt", 1), transfer.FileOffer("b.txt", 2)]
        )
        _ = self.add("Cole")
        seen = []

        async def run():
            task = asyncio.create_task(self.api._should_accept(self.other_id, offer))
            await asyncio.sleep(0)
            seen.extend(self.api.list_transfer_requests())
            self.api.answer_transfer(seen[0]["id"], True)
            return await task

        self.assertTrue(asyncio.run(run()))
        self.assertEqual(seen[0]["peer_name"], "Cole")
        self.assertEqual(seen[0]["peer_short_id"], short_id(self.other_id))
        self.assertEqual(seen[0]["files"], ["a.txt", "b.txt"])
        self.assertEqual(seen[0]["total_bytes"], 3)
        self.assertEqual(self.api.list_transfer_requests(), [])
        self.assertFalse(self.should_accept(self.other_id, offer, answer=False))

    def test_unanswered_requests_are_declined(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        _ = self.add("Cole")
        with mock.patch.object(api_module, "ASK_TIMEOUT", 0.05):
            self.assertFalse(asyncio.run(self.api._should_accept(self.other_id, offer)))
        self.assertEqual(self.api.list_transfer_requests(), [])

    def test_retry_reconnects_to_trusted_devices_that_are_offline(self):
        _ = self.add("Cole")
        self.receive_trust()  # Cole accepted, so we trust each other
        _ = self.api._storage.set_notified(self.other_id)
        self.node.submitted.clear()
        self.api._retry()
        self.assertEqual(self.node.submitted, ["_reconnect"])
        # Nothing to do once it is connected.
        self.node.connected.add(self.other_id)
        self.node.submitted.clear()
        self.api._retry()
        self.assertEqual(self.node.submitted, [])

    def test_retry_resends_requests_that_were_not_delivered(self):
        _ = self.add("Cole")
        self.node.submitted.clear()
        self.api._retry()
        self.assertEqual(self.node.submitted, ["_introduce"])

    def test_answering_twice_is_harmless(self):
        self.api.answer_transfer("no-such-request", True)

    def test_copy_text_uses_the_clipboard(self):
        with mock.patch.object(pyperclip, "copy") as copy:
            self.assertTrue(self.api.copy_text(self.other_id))
        copy.assert_called_once_with(self.other_id)

    def test_copy_text_without_clipboard(self):
        with mock.patch.object(
            pyperclip, "copy", side_effect=pyperclip.PyperclipException
        ):
            self.assertFalse(self.api.copy_text(self.other_id))

    def test_events_include_short_id_and_contact_name(self):
        self.add("Cole's laptop")
        self.events.window = None
        window = FakeWindow()
        self.events.window = window
        self.api._on_node_event(
            PeerConnected(self.other_id, "direct via 1.2.3.4:5, 1 ms", True)
        )
        self.assertTrue(window.evaluated.wait(5))
        [script] = window.scripts
        detail = json.loads(
            script[script.index("detail: ") + 8 : script.rindex("}))")].strip()
        )
        self.assertEqual(detail["short_id"], short_id(self.other_id))
        self.assertEqual(detail["contact_name"], "Cole's laptop")
        self.assertEqual(detail["name"], "peer_connected")

    def test_picking_a_save_folder(self):
        window = FakeWindow()
        self.events.window = window
        default = self.api.get_settings()["save_dir"]
        # Cancelling the dialog keeps the folder.
        self.assertEqual(self.api.pick_save_folder()["save_dir"], default)
        self.assertEqual(window.dialogs, [(FOLDER_DIALOG, default)])
        window.chosen = ["/tmp/inbox"]
        self.assertEqual(self.api.pick_save_folder()["save_dir"], "/tmp/inbox")
        self.assertEqual(self.api.get_settings()["save_dir"], "/tmp/inbox")

    def test_events_are_dropped_without_a_window(self):
        self.api._on_node_event(PeerConnected(self.other_id, "direct", True))

    def test_public_methods_are_the_frontend_api(self):
        public = sorted(name for name in vars(Api) if not name.startswith("_"))
        self.assertEqual(
            public,
            [
                "accept_request",
                "add_connection",
                "answer_transfer",
                "block_device",
                "copy_text",
                "get_device",
                "get_settings",
                "list_blocked",
                "list_connections",
                "list_requests",
                "list_transfer_requests",
                "list_transfers",
                "pick_files",
                "pick_save_folder",
                "remove_connection",
                "send_files",
                "set_auto_accept",
                "set_titlebar_theme",
                "unblock_device",
            ],
        )

    def test_describe_status(self):
        self.assertEqual(
            describe_status("direct via 1.2.3.4:5, 1 ms"), "Direct connection"
        )
        self.assertEqual(describe_status("relayed via relay, 40 ms"), "Using relay")
        self.assertEqual(describe_status(None), "Connected")


if __name__ == "__main__":
    unittest.main()

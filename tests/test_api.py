import json
import threading
import unittest
from unittest import mock

import iroh
import pyperclip

from punchdrop import transfer
from punchdrop.api import Api, EventSender, describe_status, short_id
from punchdrop.node import PeerConnected
from punchdrop.database import Storage


class FakeNode:
    def __init__(self, status="online", reachable=True):
        self.status = status
        self.reachable = reachable
        self.connected = set()
        self.dialed = []

    def ticket(self):
        return "endpointfake" if self.status == "online" else None

    def is_connected(self, device_id):
        return device_id in self.connected

    def path(self, device_id):
        return (
            "direct via 192.168.1.5:1234, 3 ms" if device_id in self.connected else None
        )

    def connect(self, addr):
        self.dialed.append(str(addr.id()))
        if not self.reachable:
            raise TimeoutError()
        self.connected.add(str(addr.id()))
        return self.path(str(addr.id()))


class FakeWindow:
    def __init__(self):
        self.scripts = []
        self.evaluated = threading.Event()

    def evaluate_js(self, script):
        self.scripts.append(script)
        self.evaluated.set()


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

    def test_verify_connects_with_public_key_id(self):
        result = self.api.verify_device(f"  {self.other_id}\n")
        self.assertTrue(result["ok"])
        self.assertEqual(result["id"], self.other_id)
        self.assertEqual(result["status"], "Direct connection")
        self.assertEqual(self.node.dialed, [self.other_id])

    def test_verify_accepts_ticket(self):
        addr = iroh.EndpointAddr(iroh.EndpointId.from_string(self.other_id), None, [])
        ticket = str(iroh.EndpointTicket.from_addr(addr))
        result = self.api.verify_device(ticket)
        self.assertTrue(result["ok"])
        self.assertEqual(result["id"], self.other_id)

    def test_verify_rejects_garbage_without_dialing(self):
        for text in ("pd1q7f3a", "", "endpointnotreal"):
            self.assertEqual(
                self.api.verify_device(text), {"ok": False, "reason": "invalid"}
            )
        self.assertEqual(self.node.dialed, [])

    def test_verify_rejects_own_id(self):
        self.assertEqual(
            self.api.verify_device(str(self.key.public())),
            {"ok": False, "reason": "self"},
        )

    def test_verify_reports_unreachable(self):
        self.node.reachable = False
        self.assertEqual(
            self.api.verify_device(self.other_id),
            {"ok": False, "reason": "unreachable"},
        )

    def test_verify_waits_for_network(self):
        self.node.status = "starting"
        self.assertEqual(
            self.api.verify_device(self.other_id), {"ok": False, "reason": "offline"}
        )
        self.assertEqual(self.node.dialed, [])

    def test_saved_connection_shows_live_status(self):
        self.api.verify_device(self.other_id)
        [connection] = self.api.save_connection(self.other_id, "Cole's laptop")
        self.assertEqual(connection["name"], "Cole's laptop")
        self.assertTrue(connection["online"])
        self.assertEqual(connection["status"], "Direct connection")

    def test_disconnected_contact_shows_offline(self):
        self.api.verify_device(self.other_id)
        self.api.save_connection(self.other_id, "Cole's laptop")
        self.node.connected.clear()
        [connection] = self.api.list_connections()
        self.assertFalse(connection["online"])
        self.assertEqual(connection["status"], "Not connected")

    def test_save_connection_without_nickname_uses_short_id(self):
        [connection] = self.api.save_connection(self.other_id, "   ")
        self.assertEqual(connection["name"], short_id(self.other_id))

    def test_verify_remembers_existing_nickname(self):
        self.api.save_connection(self.other_id, "Cole's laptop")
        self.assertEqual(
            self.api.verify_device(self.other_id)["existing_name"], "Cole's laptop"
        )

    def test_saving_twice_does_not_duplicate(self):
        self.api.save_connection(self.other_id, "Cole")
        connections = self.api.save_connection(self.other_id, "Cole's laptop")
        self.assertEqual(len(connections), 1)
        self.assertEqual(connections[0]["name"], "Cole's laptop")

    def test_remove_connection(self):
        _ = self.api.save_connection(self.other_id, "Cole")
        self.assertEqual(self.api.remove_connection(self.other_id), [])
        self.assertEqual(self.api.list_connections(), [])

    def test_removed_contacts_can_no_longer_send(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        _ = self.api.save_connection(self.other_id, "Cole")
        _ = self.api.set_auto_accept(self.other_id, True)
        _ = self.api.remove_connection(self.other_id)
        self.assertFalse(self.api._should_accept(self.other_id, offer))

    def test_auto_accept_is_off_for_new_contacts(self):
        [connection] = self.api.save_connection(self.other_id, "Cole")
        self.assertFalse(connection["auto_accept"])

    def test_auto_accept_is_per_contact_and_survives_a_rename(self):
        _ = self.api.save_connection(self.other_id, "Cole")
        [connection] = self.api.set_auto_accept(self.other_id, True)
        self.assertTrue(connection["auto_accept"])
        [connection] = self.api.save_connection(self.other_id, "Cole's laptop")
        self.assertTrue(connection["auto_accept"])

    def test_only_auto_accept_contacts_can_send(self):
        offer = transfer.Offer([transfer.FileOffer("a.txt", 1)])
        stranger = str(iroh.SecretKey.generate().public())
        _ = self.api.save_connection(self.other_id, "Cole")
        self.assertFalse(self.api._should_accept(self.other_id, offer))
        _ = self.api.set_auto_accept(self.other_id, True)
        self.assertTrue(self.api._should_accept(self.other_id, offer))
        self.assertFalse(self.api._should_accept(stranger, offer))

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
        self.api.save_connection(self.other_id, "Cole's laptop")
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

    def test_events_are_dropped_without_a_window(self):
        self.api._on_node_event(PeerConnected(self.other_id, "direct", True))

    def test_public_methods_are_the_frontend_api(self):
        public = sorted(name for name in vars(Api) if not name.startswith("_"))
        self.assertEqual(
            public,
            [
                "copy_text",
                "get_device",
                "get_settings",
                "list_connections",
                "list_transfers",
                "pick_files",
                "remove_connection",
                "save_connection",
                "send_files",
                "set_auto_accept",
                "set_titlebar_theme",
                "verify_device",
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

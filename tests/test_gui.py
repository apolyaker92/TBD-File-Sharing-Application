import json
import unittest
from unittest import mock

import iroh

from punchdrop import gui
from punchdrop.node import PeerConnected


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


class TestApi(unittest.TestCase):
    def setUp(self):
        self.key = iroh.SecretKey.generate()
        self.node = FakeNode()
        self.api = gui.Api(self.key, self.node)
        self.other_id = str(iroh.SecretKey.generate().public())

    def test_get_device_uses_our_key(self):
        device = self.api.get_device()
        self.assertEqual(device["id"], str(self.key.public()))
        self.assertEqual(device["short_id"], gui.short_id(device["id"]))
        self.assertEqual(device["status"], "online")
        self.assertFalse(device["name"].endswith(".local"))

    def test_short_id_format(self):
        self.assertEqual(gui.short_id("abcdefgh" + "0" * 52 + "wxyz"), "abcdefgh…wxyz")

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
        self.assertEqual(connection["name"], gui.short_id(self.other_id))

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

    def test_toggle_auto_accept(self):
        self.assertTrue(self.api.get_settings()["auto_accept"])
        self.assertFalse(self.api.set_auto_accept(False)["auto_accept"])
        self.assertFalse(self.api.get_settings()["auto_accept"])

    def test_copy_text_sends_value_to_clipboard_command(self):
        with (
            mock.patch.object(gui, "clipboard_command", return_value=["pbcopy"]),
            mock.patch.object(gui.subprocess, "run") as run,
        ):
            self.assertTrue(self.api.copy_text(self.other_id))
        run.assert_called_once()
        self.assertEqual(run.call_args.args[0], ["pbcopy"])
        self.assertEqual(run.call_args.kwargs["input"], self.other_id.encode())

    def test_copy_text_without_clipboard_tool(self):
        with mock.patch.object(gui, "clipboard_command", return_value=None):
            self.assertFalse(self.api.copy_text(self.other_id))

    def test_copy_text_reports_failure(self):
        with (
            mock.patch.object(gui, "clipboard_command", return_value=["pbcopy"]),
            mock.patch.object(gui.subprocess, "run", side_effect=OSError),
        ):
            self.assertFalse(self.api.copy_text(self.other_id))

    def test_events_include_short_id_and_contact_name(self):
        self.api.save_connection(self.other_id, "Cole's laptop")
        self.api._attach_window(object())
        with (
            mock.patch.object(self.api, "_evaluate") as evaluate,
            mock.patch.object(
                gui.threading,
                "Thread",
                side_effect=lambda target, args, daemon: mock.Mock(
                    start=lambda: target(*args)
                ),
            ),
        ):
            self.api._on_node_event(
                PeerConnected(self.other_id, "direct via 1.2.3.4:5, 1 ms", True)
            )
        script = evaluate.call_args.args[0]
        detail = json.loads(
            script[script.index("detail: ") + 8 : script.rindex("}))")].strip()
        )
        self.assertEqual(detail["short_id"], gui.short_id(self.other_id))
        self.assertEqual(detail["contact_name"], "Cole's laptop")
        self.assertEqual(detail["name"], "peer_connected")

    def test_describe_status(self):
        self.assertEqual(
            gui.describe_status("direct via 1.2.3.4:5, 1 ms"), "Direct connection"
        )
        self.assertEqual(gui.describe_status("relayed via relay, 40 ms"), "Using relay")
        self.assertEqual(gui.describe_status(None), "Connected")


if __name__ == "__main__":
    unittest.main()

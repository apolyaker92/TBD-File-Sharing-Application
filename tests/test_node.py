import queue
import unittest

import iroh

from tbd_file_sharing.node import Node

TIMEOUT = 30


def start_node():
    events = queue.Queue()
    node = Node(iroh.SecretKey.generate(), on_event=lambda name, payload: events.put((name, payload)))
    node.start()
    return node, events


def wait_for(events, name):
    while True:
        event_name, payload = events.get(timeout=TIMEOUT)
        if event_name == name:
            return payload


class TestNode(unittest.TestCase):
    def setUp(self):
        self.a, self.a_events = start_node()
        self.b, self.b_events = start_node()
        self.assertTrue(self.a.wait_until_ready(TIMEOUT))
        self.assertTrue(self.b.wait_until_ready(TIMEOUT))
        self.addCleanup(self.a.stop)
        self.addCleanup(self.b.stop)
        self.a_id = str(self.a.endpoint.id())
        self.b_id = str(self.b.endpoint.id())

    def test_reports_online_with_ticket(self):
        self.assertEqual(self.a.status, "online")
        self.assertTrue(self.a.ticket().startswith("endpoint"))
        self.assertEqual(wait_for(self.a_events, "node_status"), {"status": "online"})

    def test_connect_by_id_only(self):
        addr = iroh.EndpointAddr(iroh.EndpointId.from_string(self.a_id), None, [])
        path = self.b.connect(addr)
        self.assertTrue(path.startswith(("direct", "relayed")), path)
        self.assertTrue(self.b.is_connected(self.a_id))

    def test_both_sides_see_the_connection(self):
        self.b.connect(iroh.EndpointTicket.from_string(self.a.ticket()).endpoint_addr())
        outgoing = wait_for(self.b_events, "peer_connected")
        incoming = wait_for(self.a_events, "peer_connected")
        self.assertEqual(outgoing["id"], self.a_id)
        self.assertFalse(outgoing["incoming"])
        self.assertEqual(incoming["id"], self.b_id)
        self.assertTrue(incoming["incoming"])
        self.assertTrue(self.a.is_connected(self.b_id))

    def test_disconnect_is_reported_when_peer_closes(self):
        self.b.connect(iroh.EndpointTicket.from_string(self.a.ticket()).endpoint_addr())
        wait_for(self.a_events, "peer_connected")
        self.b.stop()
        self.assertEqual(wait_for(self.a_events, "peer_disconnected")["id"], self.b_id)
        self.assertFalse(self.a.is_connected(self.b_id))

    def test_unreachable_device_raises(self):
        stranger = iroh.SecretKey.generate().public()
        with self.assertRaises(Exception):
            self.b.connect(iroh.EndpointAddr(stranger, None, []))
        self.assertFalse(self.b.is_connected(str(stranger)))


if __name__ == "__main__":
    unittest.main()

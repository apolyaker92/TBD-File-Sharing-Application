import asyncio
import unittest

import iroh

from punchdrop import network

TIMEOUT = 30


class TestNetwork(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.key = iroh.SecretKey.generate()
        self.endpoint = await asyncio.wait_for(network.bind_endpoint(self.key), TIMEOUT)

    async def asyncTearDown(self):
        await self.endpoint.close()

    async def connect_other(self):
        other = await asyncio.wait_for(
            network.bind_endpoint(iroh.SecretKey.generate()), TIMEOUT
        )
        self.addAsyncCleanup(other.close)
        ticket = network.create_ticket(self.endpoint)
        conn, server_conn = await asyncio.wait_for(
            asyncio.gather(
                network.connect(other, ticket), network.accept(self.endpoint)
            ),
            TIMEOUT,
        )
        return other, conn, server_conn

    async def test_endpoint_uses_our_key(self):
        self.assertEqual(str(self.endpoint.id()), str(self.key.public()))

    async def test_ticket_is_a_string(self):
        ticket = network.create_ticket(self.endpoint)
        self.assertIsInstance(ticket, str)
        self.assertTrue(ticket.startswith("endpoint"))

    async def test_ticket_round_trips_to_our_id(self):
        ticket = network.create_ticket(self.endpoint)
        addr = iroh.EndpointTicket.from_string(ticket).endpoint_addr()
        self.assertEqual(str(addr.id()), str(self.key.public()))

    async def test_ticket_includes_a_relay(self):
        ticket = network.create_ticket(self.endpoint)
        addr = iroh.EndpointTicket.from_string(ticket).endpoint_addr()
        self.assertIsNotNone(addr.relay_url())

    async def test_another_device_can_connect_with_ticket(self):
        other, conn, server_conn = await self.connect_other()
        self.assertEqual(str(conn.remote_id()), str(self.key.public()))
        self.assertEqual(str(server_conn.remote_id()), str(other.id()))

    async def test_wrong_alpn_is_refused(self):
        other = await asyncio.wait_for(
            network.bind_endpoint(iroh.SecretKey.generate()), TIMEOUT
        )
        self.addAsyncCleanup(other.close)
        addr = iroh.EndpointTicket.from_string(
            network.create_ticket(self.endpoint)
        ).endpoint_addr()
        server = asyncio.ensure_future(network.accept(self.endpoint))
        with self.assertRaises(iroh.IrohError):
            await asyncio.wait_for(other.connect(addr, b"not/our/app"), TIMEOUT)
        server.cancel()

    async def test_bad_ticket_is_rejected(self):
        with self.assertRaises(iroh.IrohError):
            await network.connect(self.endpoint, "not-a-ticket")

    async def test_accept_returns_none_after_close(self):
        await self.endpoint.close()
        self.assertIsNone(
            await asyncio.wait_for(network.accept(self.endpoint), TIMEOUT)
        )

    async def test_describe_path_reports_kind(self):
        _, conn, _ = await self.connect_other()
        description = network.describe_path(conn)
        self.assertTrue(description.startswith(("direct", "relayed")), description)

    async def test_same_machine_finds_direct_path(self):
        _, conn, _ = await self.connect_other()
        description = await network.wait_for_direct_path(conn)
        self.assertTrue(description.startswith("direct"), description)


if __name__ == "__main__":
    unittest.main()

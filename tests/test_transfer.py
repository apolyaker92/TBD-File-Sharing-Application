import asyncio
import os
import tempfile
import unittest
from pathlib import Path

import iroh

from punchdrop import network, transfer

TIMEOUT = 30


class TestSafeName(unittest.TestCase):
    def test_keeps_a_plain_name(self):
        self.assertEqual(transfer.safe_name("photo.jpg"), "photo.jpg")

    def test_drops_folders(self):
        self.assertEqual(transfer.safe_name("../../etc/passwd"), "passwd")
        self.assertEqual(transfer.safe_name("C:\\Users\\me\\photo.jpg"), "photo.jpg")

    def test_replaces_characters_windows_refuses(self):
        self.assertEqual(transfer.safe_name('a:b?"c.txt'), "a_b__c.txt")

    def test_never_returns_an_empty_or_dot_name(self):
        for name in ("", ".", "..", "folder/", "   "):
            self.assertEqual(transfer.safe_name(name), "file")


class TestParseOffer(unittest.TestCase):
    def offer(self, **changes: object) -> transfer.Message:
        message: transfer.Message = {
            "type": "offer",
            "version": transfer.PROTOCOL_VERSION,
            "files": [{"name": "a.txt", "size": 3}],
        }
        message.update(changes)
        return message

    def test_reads_files(self):
        offer = transfer.parse_offer(self.offer())
        self.assertEqual(offer.files, [transfer.FileOffer("a.txt", 3)])

    def test_ignores_unknown_fields(self):
        offer = transfer.parse_offer(self.offer(device="phone"))
        self.assertEqual(offer.total_size, 3)

    def test_rejects_other_versions(self):
        with self.assertRaises(transfer.TransferError):
            _ = transfer.parse_offer(self.offer(version=99))

    def test_rejects_bad_sizes(self):
        for size in (-1, "3", True, transfer.MAX_FILE_SIZE + 1):
            with self.assertRaises(transfer.TransferError):
                _ = transfer.parse_offer(
                    self.offer(files=[{"name": "a", "size": size}])
                )

    def test_rejects_an_empty_offer(self):
        with self.assertRaises(transfer.TransferError):
            _ = transfer.parse_offer(self.offer(files=[]))


class TestTransfer(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sender = await asyncio.wait_for(
            network.bind_endpoint(iroh.SecretKey.generate()), TIMEOUT
        )
        self.receiver = await asyncio.wait_for(
            network.bind_endpoint(iroh.SecretKey.generate()), TIMEOUT
        )
        self.conn, self.server_conn = await asyncio.wait_for(
            asyncio.gather(
                network.connect(self.sender, network.create_ticket(self.receiver)),
                network.accept(self.receiver),
            ),
            TIMEOUT,
        )
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.outbox = Path(folder.name) / "outbox"
        self.inbox = Path(folder.name) / "inbox"
        self.outbox.mkdir()

    async def asyncTearDown(self):
        await self.sender.close()
        await self.receiver.close()

    def make_file(self, name: str, size: int) -> Path:
        path = self.outbox / name
        _ = path.write_bytes(os.urandom(size))
        return path

    async def run_transfer(self, paths: list[Path], accept: bool = True):
        assert self.server_conn is not None
        server_conn = self.server_conn

        async def receive() -> list[Path]:
            stream = await server_conn.accept_bi()
            return await transfer.receive_files(
                stream, self.inbox, lambda _offer: accept, lambda _i, _n: None
            )

        progress: list[tuple[int, int]] = []
        results = await asyncio.wait_for(
            asyncio.gather(
                transfer.send_files(
                    self.conn, paths, lambda i, n: progress.append((i, n))
                ),
                receive(),
                return_exceptions=True,
            ),
            TIMEOUT,
        )
        return results, progress

    async def test_sends_files_intact(self):
        paths = [
            self.make_file("small.txt", 10),
            self.make_file("big.bin", 3 * transfer.CHUNK_SIZE + 123),
            self.make_file("empty.txt", 0),
        ]
        (sent, saved), progress = await self.run_transfer(paths)
        self.assertIsNone(sent)
        self.assertEqual([p.name for p in saved], ["small.txt", "big.bin", "empty.txt"])
        for path in paths:
            self.assertEqual((self.inbox / path.name).read_bytes(), path.read_bytes())
        self.assertIn((1, paths[1].stat().st_size), progress)
        self.assertEqual(list(self.inbox.glob("*.part")), [])

    async def test_rejection_reaches_the_sender(self):
        (sent, saved), _ = await self.run_transfer(
            [self.make_file("a.txt", 5)], accept=False
        )
        self.assertIsInstance(sent, transfer.TransferRejected)
        self.assertEqual(saved, [])
        self.assertFalse(self.inbox.exists())

    async def test_never_overwrites_an_existing_file(self):
        self.inbox.mkdir()
        _ = (self.inbox / "a.txt").write_bytes(b"keep me")
        (sent, saved), _ = await self.run_transfer([self.make_file("a.txt", 5)])
        self.assertIsInstance(sent, Exception)
        self.assertIsInstance(saved, transfer.TransferError)
        self.assertEqual((self.inbox / "a.txt").read_bytes(), b"keep me")

    async def test_never_deletes_an_existing_part_file(self):
        self.inbox.mkdir()
        _ = (self.inbox / "a.txt.part").write_bytes(b"not ours")
        (sent, saved), _ = await self.run_transfer([self.make_file("a.txt", 5)])
        self.assertIsInstance(sent, Exception)
        self.assertIsInstance(saved, FileExistsError)
        self.assertEqual((self.inbox / "a.txt.part").read_bytes(), b"not ours")
        self.assertFalse((self.inbox / "a.txt").exists())


if __name__ == "__main__":
    unittest.main()

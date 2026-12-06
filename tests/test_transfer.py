import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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


class TestCleaning(unittest.TestCase):
    def test_windows_device_names_are_renamed(self):
        for name in ("CON", "con.txt", "NUL.tar.gz", "COM1.log", "lpt9"):
            self.assertTrue(transfer.safe_name(name).startswith("_"), name)
        self.assertEqual(transfer.safe_name("console.txt"), "console.txt")

    def test_invisible_characters_are_dropped_from_file_names(self):
        # U+202E flips the text, so "photo\u202egpj.exe" looks like "photoexe.jpg".
        self.assertEqual(transfer.safe_name("photo\u202egpj.exe"), "photogpj.exe")

    def test_trust_names_lose_invisible_characters(self):
        message = {"type": "trust", "name": "Cole\u202e's\u200b  PC"}
        self.assertEqual(transfer.parse_trust(message)[0], "Cole's PC")


class TestTimeout(unittest.IsolatedAsyncioTestCase):
    async def test_a_silent_device_fails_the_step(self):
        with mock.patch.object(transfer, "IDLE_TIMEOUT", 0.05):
            with self.assertRaises(transfer.TransferError):
                await transfer.within_timeout(asyncio.sleep(5))


class TestParseTrust(unittest.TestCase):
    def test_reads_name_and_kind(self):
        message = {"type": "trust", "name": "  Cole's PC ", "kind": "laptop"}
        self.assertEqual(transfer.parse_trust(message), ("Cole's PC", "laptop"))

    def test_bad_fields_become_safe_defaults(self):
        message = {"type": "trust", "name": 42, "kind": "toaster"}
        self.assertEqual(transfer.parse_trust(message), ("", "unknown"))

    def test_long_names_are_cut(self):
        name, _ = transfer.parse_trust({"type": "trust", "name": "x" * 500})
        self.assertEqual(len(name), transfer.MAX_NAME_LENGTH)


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

        async def decide(_offer: transfer.Offer) -> bool:
            return accept

        async def receive() -> list[Path]:
            stream = await server_conn.accept_bi()
            offer = transfer.parse_offer(await transfer.read_message(stream.recv()))
            return await transfer.receive_files(
                stream, offer, self.inbox, decide, lambda _i, _n: None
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

    async def test_trust_message_round_trip(self):
        assert self.server_conn is not None
        server_conn = self.server_conn

        async def answer() -> tuple[str, str]:
            stream = await server_conn.accept_bi()
            result = transfer.parse_trust(await transfer.read_message(stream.recv()))
            await transfer.write_message(stream.send(), {"type": "ok"})
            await stream.send().finish()
            return result

        _, received = await asyncio.wait_for(
            asyncio.gather(
                transfer.send_trust(self.conn, "Cole's PC", "desktop"), answer()
            ),
            TIMEOUT,
        )
        self.assertEqual(received, ("Cole's PC", "desktop"))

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

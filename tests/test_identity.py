import unittest
from unittest import mock

import iroh

from punchdrop import identity


class FakeKeyring:
    def __init__(self):
        self.store = {}

    def get_password(self, service, name):
        return self.store.get((service, name))

    def set_password(self, service, name, value):
        if not isinstance(value, str):
            raise TypeError("keyring only stores strings")
        self.store[(service, name)] = value


class TestGetPrivateKey(unittest.TestCase):
    def setUp(self):
        self.fake = FakeKeyring()
        patcher = mock.patch.object(identity, "keyring", self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_creates_key_when_missing(self):
        key = identity.get_private_key()
        self.assertIsInstance(key, iroh.SecretKey)
        self.assertIn((identity.SERVICE_NAME, identity.KEYNAME), self.fake.store)

    def test_stores_key_as_64_char_hex(self):
        identity.get_private_key()
        stored = self.fake.store[(identity.SERVICE_NAME, identity.KEYNAME)]
        self.assertEqual(len(stored), 64)
        bytes.fromhex(stored)

    def test_returns_same_key_every_time(self):
        first = identity.get_private_key()
        second = identity.get_private_key()
        self.assertEqual(str(first.public()), str(second.public()))

    def test_loads_existing_key(self):
        existing = iroh.SecretKey.generate()
        self.fake.store[(identity.SERVICE_NAME, identity.KEYNAME)] = (
            existing.to_bytes().hex()
        )
        self.assertEqual(
            str(identity.get_private_key().public()), str(existing.public())
        )


if __name__ == "__main__":
    unittest.main()

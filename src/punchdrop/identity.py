import iroh
import keyring

SERVICE_NAME = "PunchDrop"
KEYNAME = "Iroh-Private-Key"


def get_private_key() -> iroh.SecretKey:
    stored = keyring.get_password(SERVICE_NAME, KEYNAME)
    if stored is not None:
        return iroh.SecretKey.from_bytes(bytes.fromhex(stored))

    key = iroh.SecretKey.generate()
    keyring.set_password(SERVICE_NAME, KEYNAME, key.to_bytes().hex())

    return key

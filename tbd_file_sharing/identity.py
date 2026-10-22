import iroh
import keyring
SERVICE_NAME = "TBD-File-Sharing-Application"
KEYNAME = "Iroh-Private-Key"

def get_private_key() -> iroh.SecretKey:
    if keyring.get_password(SERVICE_NAME, KEYNAME) is None:
        keyring.set_password(SERVICE_NAME, KEYNAME, iroh.SecretKey.generate().to_bytes().hex())

    return iroh.SecretKey.from_bytes(bytes.fromhex(keyring.get_password(SERVICE_NAME, KEYNAME)))
# TBD: File Sharing Application

Peer-to-peer, privacy-first file sharing app with no backend. Everything below is still up for group discussion.

## Proposed Technologies

- [Tauri 2](https://v2.tauri.app/): cross-platform app framework (desktop and mobile)
- [Iroh](https://www.iroh.computer/): device identity, peer discovery, NAT hole punching, relay fallback
- [QUIC](https://datatracker.ietf.org/doc/html/rfc9000): encrypted transport used by Iroh
- [iroh-blobs](https://github.com/n0-computer/iroh-blobs): chunked, resumable file transfer verified with [BLAKE3](https://github.com/BLAKE3-team/BLAKE3)
- [SPAKE2](https://docs.rs/spake2): secure pairing with a short word code (also shown as a QR code)
- [keyring](https://docs.rs/keyring): store private keys in the OS keychain
- [libsodium](https://doc.libsodium.org/) or [age](https://age-encryption.org/): encrypt local user data

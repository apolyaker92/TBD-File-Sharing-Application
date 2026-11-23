# PunchDrop

Peer-to-peer, privacy-first file sharing for desktop. No server of our own: devices connect directly and everything is encrypted in transit.

**Status:** prototype. Devices can add each other and connect. Sending files is not built yet.

## Requirements

- [Python](https://www.python.org/downloads/) 3.10 or newer (check with `python3 --version`)
- [Node.js](https://nodejs.org/) 20.19 or newer
- Git

## Install

```bash
git clone https://github.com/apolyaker92/TBD-File-Sharing-Application.git
cd TBD-File-Sharing-Application
```

Create a virtual environment and install the Python side:

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .
```

Build the interface:

```bash
cd frontend
npm install
npm run build
cd ..
```

## Run

```bash
python -m tbd_file_sharing.app
```

To connect two devices: on the first, click **Share my ID** and send the ID to the other person. On the second, click **Add connection** and paste it.

### Working on the interface

Run the dev server and the app in two terminals, so changes show up without rebuilding:

```bash
cd frontend && npm run dev
```

```bash
python -m tbd_file_sharing.app --dev
```

## Tests

```bash
python -m unittest discover -s tests
```

## Built with

- [Iroh](https://www.iroh.computer/): device identity, direct encrypted connections (QUIC), relay fallback
- [pywebview](https://pywebview.flowrl.com/) + [React](https://react.dev/): desktop window and interface
- [keyring](https://pypi.org/project/keyring/): stores each device's private key in the OS keychain
- Planned: [BLAKE3](https://github.com/BLAKE3-team/BLAKE3) file verification, [SPAKE2](https://pypi.org/project/spake2/) short-code pairing, [SQLCipher](https://www.zetetic.net/sqlcipher/) encrypted storage

Open work is marked with `TODO:` in the code.

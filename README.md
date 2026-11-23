
**Status:** Devices can add each other and connect. Sending files is not built yet.

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.11+ for you if needed)
- [Node.js](https://nodejs.org/) 20.19 or newer
- Git

## Install

```bash
git clone https://github.com/apolyaker92/TBD-File-Sharing-Application.git
cd TBD-File-Sharing-Application
```

Install the required dependencies with uv:

```bash
uv sync
```

Build the interface:

```bash
npm --prefix frontend install
uv run poe build-ui
```

## Run

```bash
uv run punchdrop
```

To connect two devices: on the first, click **Share my ID** and send the ID to the other person. On the second, click **Add connection** and paste it.

### Working on the interface

Run the dev server and the app in two terminals, so changes show up without rebuilding:

```bash
cd frontend && npm run dev
```

```bash
uv run punchdrop --dev
```

## Tests, linting and formatting

```bash
uv run poe test    # unit tests
uv run poe lint    # ruff check + pylint
uv run poe format  # ruff format
```

## Built with

- [Iroh](https://www.iroh.computer/): device identity, direct encrypted connections (QUIC), relay fallback
- [pywebview](https://pywebview.flowrl.com/) + [React](https://react.dev/): desktop window and interface
- [keyring](https://pypi.org/project/keyring/): stores each device's private key in the OS keychain
- Planned: [BLAKE3](https://github.com/BLAKE3-team/BLAKE3) file verification, [SPAKE2](https://pypi.org/project/spake2/) short-code pairing, [SQLCipher](https://www.zetetic.net/sqlcipher/) encrypted storage

Open work is marked with `TODO:` in the code.

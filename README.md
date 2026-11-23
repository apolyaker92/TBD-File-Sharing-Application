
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
uv run poe lint    # ruff check + pylint + basedpyright + ensure that the generated types are up to date + frontend tsc + oxlint
uv run poe format  # ruff format
```

### Type-gen 

Typescript types are auto-generated from API models defined in the Python backend, represented as TypedDicts. Any time a change is made to one of the Python models, the TypeScript types must be regenerated using:

```bash
uv run poe gen-types
```

`uv run poe build-ui` regenerates them automatically before building.

## Built with

- [Iroh](https://www.iroh.computer/): device identity, direct encrypted connections (QUIC), relay fallback
- [pywebview](https://pywebview.flowrl.com/) + [React](https://react.dev/) + [shadcn/ui](https://ui.shadcn.com/): desktop window and interface
- [keyring](https://pypi.org/project/keyring/): stores each device's private key in the OS keychain
- Planned: [BLAKE3](https://github.com/BLAKE3-team/BLAKE3) file verification, [SPAKE2](https://pypi.org/project/spake2/) short-code pairing, [SQLCipher](https://www.zetetic.net/sqlcipher/) encrypted storage

Open work is marked with `TODO:` in the code.

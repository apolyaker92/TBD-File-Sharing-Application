# PunchDrop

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

### Configuration

No environment variables, accounts, secrets or sample data are needed. On first launch each device makes its own key and stores it in the OS keychain. Connections, connection requests, blocked devices, settings and transfer history are saved in an encrypted database at `~/.punchdrop/punchdrop.db`, whose key is also kept in the keychain. Received files go to `~/Downloads` by default; press **Change** under **Settings** to pick another folder.

Both computers need internet access: devices find each other through Iroh's public discovery and relay servers, then connect directly when they can.

Tested on macOS and Windows 11. Linux should work (it uses PyGObject for the window) but has not been tested.

### Try it

There is one kind of user: every device can both send and receive. You need two computers running PunchDrop.

1. On computer A, press **Copy my ID** and send the ID to computer B.
2. On computer B, open **Connections**, press **Add connection**, paste the ID and press **Send request**.
3. On computer A, press **Accept** on the request. Both devices now trust each other.
4. On computer B, drop a file on the **Send** page, pick computer A and press **Send**. Computer A gets an Accept/Decline prompt, or receives the file straight away if auto-accept is on for computer B.

### Development

Hot reloading is set up. Run the following command and changes to the frontend show up in real time:

```bash
uv run poe dev
```

If you already run the dev server yourself (`npm run dev` in `frontend/`), `uv run punchdrop --dev` starts just the app.

## Tests, linting and formatting

```bash
uv run poe test    # unit tests, plus integration tests that run two app instances over Iroh
uv run poe lint    # ruff check + basedpyright + ensure that the generated types are up to date + frontend tsc + oxlint + prettier
uv run poe format  # ruff format + prettier
```

The integration tests need internet access. `test_connect_by_id_only` looks a device up by ID through Iroh's public lookup service, which fails when both test devices run on the same Mac; it passes on Windows.

### Type-gen

Typescript types are auto-generated from API models defined in the Python backend, represented as TypedDicts. Any time a change is made to one of the Python models, the TypeScript types must be regenerated using:

```bash
uv run poe gen-types
```

`uv run poe build-ui` regenerates them automatically before building.

## Built with

- [Iroh](https://www.iroh.computer/): device identity, direct encrypted connections (QUIC), relay fallback
- [pywebview](https://pywebview.flowrl.com/) + [React](https://react.dev/) + [shadcn/ui](https://ui.shadcn.com/): desktop window and interface
- [keyring](https://pypi.org/project/keyring/): stores each device's private key and the database key in the OS keychain
- [SQLCipher](https://www.zetetic.net/sqlcipher/): encrypted storage for connections, requests, blocked devices, settings and transfer history
- Planned: [SPAKE2](https://pypi.org/project/spake2/) short-code pairing

Open work is marked with `TODO:` in the code.

import argparse
import socket
import sys
import time
from importlib import resources

import webview

from punchdrop import identity
from punchdrop.api import Api, EventSender
from punchdrop.node import Node

FRONTEND_INDEX = resources.files("punchdrop") / "web" / "index.html"
# Windows needs an .ico; macOS, GTK and Qt all read the SVG.
APP_ICON = (
    resources.files("punchdrop")
    / "assets"
    / ("icon.ico" if sys.platform == "win32" else "icon.svg")
)

DEV_PORT = 5173
DEV_SERVER = f"http://localhost:{DEV_PORT}"
DEV_SERVER_TIMEOUT = 30


def main() -> None:
    parser = argparse.ArgumentParser()
    _ = parser.add_argument(
        "--dev",
        action="store_true",
        help="load the frontend from the Vite dev server (`uv run poe dev` starts both)",
    )
    args = parser.parse_args()

    if not args.dev and not FRONTEND_INDEX.is_file():
        raise SystemExit(
            "Frontend not built. Run `uv run poe build-ui`, or start with --dev."
        )

    if args.dev:
        wait_for_dev_server()

    try:
        run(DEV_SERVER if args.dev else str(FRONTEND_INDEX), dev=args.dev)
    except KeyboardInterrupt:
        pass


def run(url: str, dev: bool) -> None:
    key = identity.get_private_key()
    node = Node(key)
    events = EventSender()
    api = Api(key, node, events)
    node.start()

    window = webview.create_window(  # pyright: ignore[reportUnknownMemberType]
        "PunchDrop", url, js_api=api, width=1100, height=720, min_size=(860, 560)
    )
    if window is None:
        raise SystemExit("Could not create the PunchDrop window.")

    events.window = window
    window.events.closed += node.stop
    webview.start(debug=dev, http_server=not dev, icon=str(APP_ICON))


if __name__ == "__main__":
    main()


def wait_for_dev_server() -> None:
    deadline = time.monotonic() + DEV_SERVER_TIMEOUT

    while True:
        try:
            with socket.create_connection(("localhost", DEV_PORT), timeout=0.2):
                return
        except OSError:
            if time.monotonic() > deadline:
                message = f"No dev server on port {DEV_PORT}. Run `uv run poe dev`, or `npm run dev` in frontend/."
                raise SystemExit(message) from None
            time.sleep(0.2)

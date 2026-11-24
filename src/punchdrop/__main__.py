import argparse
from importlib import resources

import webview

from punchdrop import identity
from punchdrop.api import Api, EventSender
from punchdrop.node import Node

FRONTEND_INDEX = resources.files("punchdrop") / "web" / "index.html"
DEV_SERVER = "http://localhost:5173"


def main() -> None:
    parser = argparse.ArgumentParser()
    _ = parser.add_argument(
        "--dev",
        action="store_true",
        help="load the Vite dev server instead of the built frontend",
    )
    args = parser.parse_args()

    if not args.dev and not FRONTEND_INDEX.is_file():
        raise SystemExit(
            "Frontend not built. Run `uv run poe build-ui`, or start with --dev."
        )

    key = identity.get_private_key()
    node = Node(key)
    events = EventSender()
    api = Api(key, node, events)
    node.start()

    url = DEV_SERVER if args.dev else str(FRONTEND_INDEX)
    window = webview.create_window(  # pyright: ignore[reportUnknownMemberType]
        "PunchDrop", url, js_api=api, width=1100, height=720, min_size=(860, 560)
    )
    if window is None:
        raise SystemExit("Could not create the PunchDrop window.")

    events.window = window
    window.events.closed += node.stop
    webview.start(debug=args.dev, http_server=not args.dev)


# The `punchdrop` command imports this module to call main(), so only run it directly
# for `python -m punchdrop`.
if __name__ == "__main__":
    main()

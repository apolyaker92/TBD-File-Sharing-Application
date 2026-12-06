import argparse
import importlib
import socket
import sys
import time
from importlib import resources
from pathlib import Path

import webview
from webview.dom import DOMEventHandler

from punchdrop import identity
from punchdrop.api import Api, EventSender, picked_file
from punchdrop.database import Storage, StorageError
from punchdrop.models import FilesDroppedEvent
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
    try:
        storage = Storage()
    except StorageError as error:
        raise SystemExit(str(error)) from None
    api = Api(key, node, events, storage)
    node.start()

    # Tall enough that the Send page fits under the Windows title bar without a scroll bar.
    window = webview.create_window(  # pyright: ignore[reportUnknownMemberType]
        "PunchDrop", url, js_api=api, width=1100, height=820, min_size=(860, 760)
    )
    if window is None:
        raise SystemExit("Could not create the PunchDrop window.")

    events.window = window

    def shutdown() -> None:
        # Stop the node first so nothing writes to the database after it closes.
        node.stop()
        storage.close()

    window.events.closed += shutdown
    window.events.loaded += lambda: watch_drops(window, events)
    if sys.platform == "darwin":
        window.events.before_show += hide_titlebar
    webview.start(debug=dev, http_server=not dev, icon=str(APP_ICON))


# Browsers hide where a dropped file lives, so read the paths here and pass them to the page.
# TODO: accept dropped folders.
def watch_drops(window: webview.Window, events: EventSender) -> None:
    def on_drop(event: dict[str, dict[str, list[dict[str, str]]]]) -> None:
        dropped = event.get("dataTransfer", {}).get("files", [])
        paths = [
            Path(f["pywebviewFullPath"]) for f in dropped if "pywebviewFullPath" in f
        ]
        files = [picked_file(path) for path in paths if path.is_file()]
        if files:
            events.send(FilesDroppedEvent(name="files_dropped", files=files))

    # pywebview types this as a plain Event, but DOM events accept a DOMEventHandler.
    window.dom.document.events.drop += DOMEventHandler(on_drop, prevent_default=True)  # pyright: ignore[reportOperatorIssue]


# Let the page run under the traffic lights instead of a separate grey title bar.
def hide_titlebar() -> None:
    appkit = importlib.import_module("AppKit")
    app_helper = importlib.import_module("PyObjCTools.AppHelper")

    def apply() -> None:
        native = appkit.NSApp.windows()[0]
        native.setStyleMask_(
            native.styleMask() | appkit.NSWindowStyleMaskFullSizeContentView
        )
        native.setTitlebarAppearsTransparent_(True)
        native.setTitleVisibility_(appkit.NSWindowTitleHidden)
        # pywebview paints the title bar a solid colour; clear it so the page shows through.
        titlebar = native.contentView().superview().subviews().lastObject()
        titlebar.setBackgroundColor_(appkit.NSColor.clearColor())

    app_helper.callAfter(apply)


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

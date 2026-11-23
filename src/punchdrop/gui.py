import argparse
import json
import platform
import shutil
import socket
import subprocess
import threading
from importlib import resources
from typing import TypedDict

import iroh
import webview

from punchdrop import identity
from punchdrop.models import (
    BackendEvent,
    Connection,
    Device,
    NodeStatusEvent,
    PeerConnectedEvent,
    PeerDisconnectedEvent,
    Settings,
    VerifyError,
    VerifyResult,
    VerifySuccess,
)
from punchdrop.node import (
    Node,
    NodeEvent,
    PeerConnected,
    PeerDisconnected,
    StatusChanged,
)

FRONTEND_INDEX = resources.files("punchdrop") / "web" / "index.html"
DEV_SERVER = "http://localhost:5173"


def short_id(full_id: str) -> str:
    return f"{full_id[:8]}…{full_id[-4:]}"


def parse_address(text: str) -> iroh.EndpointAddr:
    text = text.strip()
    if text.startswith("endpoint"):
        return iroh.EndpointTicket.from_string(text).endpoint_addr()
    return iroh.EndpointAddr(iroh.EndpointId.from_string(text), None, [])


def clipboard_command() -> list[str] | None:
    system = platform.system()
    if system == "Darwin":
        return ["pbcopy"]
    if system == "Windows":
        return ["clip"]
    if shutil.which("wl-copy"):
        return ["wl-copy"]
    if shutil.which("xclip"):
        return ["xclip", "-selection", "clipboard"]
    return None


def describe_status(path: str | None) -> str:
    path = path or ""
    if path.startswith("direct"):
        return "Direct connection"
    if path.startswith("relayed"):
        return "Using relay"
    return "Connected"


class Contact(TypedDict):
    name: str


class Api:
    _key: iroh.SecretKey
    _node: Node
    _contacts: dict[str, Contact]
    _settings: Settings
    _window: webview.Window | None

    def __init__(self, key: iroh.SecretKey, node: Node) -> None:
        self._key = key
        self._node = node
        node.on_event = self._on_node_event
        # TODO: save trusted devices and settings in SQLCipher so they survive a restart (TrustedConnection entity).
        self._contacts = {}
        self._settings = Settings(auto_accept=True, save_dir="Downloads")
        self._window = None

    def _attach_window(self, window: webview.Window) -> None:
        self._window = window

    def _contact_name(self, device_id: str) -> str | None:
        contact = self._contacts.get(device_id)
        return contact["name"] if contact else None

    def _on_node_event(self, event: NodeEvent) -> None:
        self._emit(self._backend_event(event))

    def _backend_event(self, event: NodeEvent) -> BackendEvent:
        match event:
            case StatusChanged(status=status):
                return NodeStatusEvent(name="node_status", status=status)
            case PeerConnected(device_id=device_id, path=path, incoming=incoming):
                return PeerConnectedEvent(
                    name="peer_connected",
                    id=device_id,
                    short_id=short_id(device_id),
                    contact_name=self._contact_name(device_id),
                    path=path,
                    incoming=incoming,
                )
            case PeerDisconnected(device_id=device_id):
                return PeerDisconnectedEvent(
                    name="peer_disconnected",
                    id=device_id,
                    short_id=short_id(device_id),
                    contact_name=self._contact_name(device_id),
                )

    def _emit(self, event: BackendEvent) -> None:
        if self._window is None:
            return
        detail = json.dumps(event)
        script = f"window.dispatchEvent(new CustomEvent('punchdrop', {{ detail: {detail} }}))"
        threading.Thread(target=self._evaluate, args=(script,), daemon=True).start()

    def _evaluate(self, script: str) -> None:
        if self._window is None:
            return
        try:
            _ = self._window.evaluate_js(script)
        except Exception:
            pass

    def get_device(self) -> Device:
        device_id = str(self._key.public())
        return Device(
            name=socket.gethostname().removesuffix(".local"),
            id=device_id,
            short_id=short_id(device_id),
            status=self._node.status,
            ticket=self._node.ticket(),
        )

    def list_connections(self) -> list[Connection]:
        connections: list[Connection] = []
        for device_id, contact in self._contacts.items():
            online = self._node.is_connected(device_id)
            status = (
                describe_status(self._node.path(device_id))
                if online
                else "Not connected"
            )
            connections.append(
                Connection(
                    id=device_id,
                    short_id=short_id(device_id),
                    name=contact["name"],
                    # TODO: learn the real device type (laptop, desktop, phone) from the other device.
                    kind="desktop",
                    online=online,
                    status=status,
                )
            )
        return connections

    def verify_device(self, text: str) -> VerifyResult:
        try:
            addr = parse_address(text)
        except iroh.IrohError:
            return VerifyError(ok=False, reason="invalid")
        device_id = str(addr.id())
        if device_id == str(self._key.public()):
            return VerifyError(ok=False, reason="self")
        if self._node.status != "online":
            return VerifyError(ok=False, reason="offline")
        try:
            path = self._node.connect(addr)
        except Exception:
            return VerifyError(ok=False, reason="unreachable")
        return VerifySuccess(
            ok=True,
            id=device_id,
            short_id=short_id(device_id),
            status=describe_status(path),
            existing_name=self._contact_name(device_id),
        )

    # TODO: add edit and delete for trusted devices, with confirmation (UC-02, UI-04 and UI-04b).
    def save_connection(self, device_id: str, nickname: str) -> list[Connection]:
        self._contacts[device_id] = Contact(
            name=nickname.strip() or short_id(device_id)
        )
        return self.list_connections()

    def copy_text(self, text: str) -> bool:
        command = clipboard_command()
        if command is None:
            return False
        try:
            _ = subprocess.run(command, input=str(text).encode(), check=True, timeout=5)
        except (OSError, subprocess.SubprocessError):
            return False
        return True

    def get_settings(self) -> Settings:
        return self._settings

    # TODO: actually auto-accept or prompt for incoming transfers based on this setting (UC-04, UC-05).
    # TODO: let the user pick the save folder and use it for received files.
    def set_auto_accept(self, enabled: bool) -> Settings:
        self._settings["auto_accept"] = bool(enabled)
        return self._settings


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
    api = Api(key, node)
    node.start()

    url = DEV_SERVER if args.dev else str(FRONTEND_INDEX)
    window = webview.create_window(  # pyright: ignore[reportUnknownMemberType]
        "PunchDrop", url, js_api=api, width=1100, height=720, min_size=(860, 560)
    )
    if window is None:
        raise SystemExit("Could not create the PunchDrop window.")

    api._attach_window(window)  # pyright: ignore[reportPrivateUsage]
    window.events.closed += node.stop
    webview.start(debug=args.dev, http_server=not args.dev)


if __name__ == "__main__":
    main()

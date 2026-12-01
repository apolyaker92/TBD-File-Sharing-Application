import json
import socket
import sys
import threading
from typing import Protocol, TypedDict, cast

import iroh
import pyperclip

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


def short_id(full_id: str) -> str:
    return f"{full_id[:8]}…{full_id[-4:]}"


def parse_address(text: str) -> iroh.EndpointAddr:
    text = text.strip()
    if text.startswith("endpoint"):
        return iroh.EndpointTicket.from_string(text).endpoint_addr()
    return iroh.EndpointAddr(iroh.EndpointId.from_string(text), None, [])


def describe_status(path: str | None) -> str:
    path = path or ""
    if path.startswith("direct"):
        return "Direct connection"
    if path.startswith("relayed"):
        return "Using relay"
    return "Connected"


class NativeHandle(Protocol):
    def ToInt64(self) -> int: ...


class NativeWindow(Protocol):
    Handle: NativeHandle


class Window(Protocol):
    def evaluate_js(self, script: str) -> object: ...


class EventSender:
    """
    Sends backend events to the frontend as `punchdrop` DOM events.

    Kept separate from `Api` because pywebview exposes every public method and
    attribute of `Api` to JavaScript; this lets `main` attach the window without
    reaching into `Api`'s private state.
    """

    window: Window | None

    def __init__(self) -> None:
        self.window = None

    def set_titlebar_theme(self, dark: bool) -> None:
        if self.window is None:
            raise RuntimeError("The PunchDrop window is not initialized.")
        if sys.platform != "win32":
            return
        native = cast(NativeWindow | None, getattr(self.window, "native", None))
        if native is None:
            raise RuntimeError("The native PunchDrop window is not initialized.")

        from punchdrop.titlebar import set_windows_titlebar_theme

        set_windows_titlebar_theme(native.Handle.ToInt64(), dark)

    def send(self, event: BackendEvent) -> None:
        if self.window is None:
            return
        detail = json.dumps(event)
        script = f"window.dispatchEvent(new CustomEvent('punchdrop', {{ detail: {detail} }}))"
        # evaluate_js blocks until the page responds, so keep it off the node's event loop.
        threading.Thread(
            target=self._evaluate, args=(self.window, script), daemon=True
        ).start()

    @staticmethod
    def _evaluate(window: Window, script: str) -> None:
        try:
            _ = window.evaluate_js(script)
        except Exception:
            pass


class Contact(TypedDict):
    name: str


class Api:
    """
    The methods the frontend calls through pywebview.

    Every public method becomes part of the frontend API and of the generated
    `BackendApi` TypeScript interface, so anything else must stay private.
    """

    _key: iroh.SecretKey
    _node: Node
    _events: EventSender
    _contacts: dict[str, Contact]
    _settings: Settings

    def __init__(self, key: iroh.SecretKey, node: Node, events: EventSender) -> None:
        self._key = key
        self._node = node
        self._events = events
        node.on_event = self._on_node_event
        # TODO: save trusted devices and settings in SQLCipher so they survive a restart (TrustedConnection entity).
        self._contacts = {}
        self._settings = Settings(auto_accept=True, save_dir="Downloads")

    def _contact_name(self, device_id: str) -> str | None:
        contact = self._contacts.get(device_id)
        return contact["name"] if contact else None

    def _on_node_event(self, event: NodeEvent) -> None:
        self._events.send(self._backend_event(event))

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

    def get_device(self) -> Device:
        device_id = str(self._key.public())
        return Device(
            name=socket.gethostname().removesuffix(".local"),
            id=device_id,
            short_id=short_id(device_id),
            status=self._node.status,
            ticket=self._node.ticket(),
        )

    def set_titlebar_theme(self, dark: bool) -> None:
        self._events.set_titlebar_theme(dark)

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
        try:
            pyperclip.copy(str(text))
        except pyperclip.PyperclipException:
            return False
        return True

    def get_settings(self) -> Settings:
        return self._settings

    # TODO: actually auto-accept or prompt for incoming transfers based on this setting (UC-04, UC-05).
    # TODO: let the user pick the save folder and use it for received files.
    def set_auto_accept(self, enabled: bool) -> Settings:
        self._settings["auto_accept"] = bool(enabled)
        return self._settings

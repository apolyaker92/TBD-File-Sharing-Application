import json
import socket
import sys
import threading
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, cast

import iroh
import pyperclip

from punchdrop import transfer
from punchdrop.models import (
    BackendEvent,
    Connection,
    Device,
    NodeStatusEvent,
    PeerConnectedEvent,
    PeerDisconnectedEvent,
    PickedFile,
    Settings,
    TransferDirection,
    TransferItem,
    TransferStatus,
    TransferUpdatedEvent,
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
from punchdrop.database import Storage, short_id

# Progress events go through evaluate_js, so send at most this often per transfer.
PROGRESS_INTERVAL = 0.1
OPEN_FILES_DIALOG = 10  # webview.FileDialog.OPEN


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


def picked_file(path: Path) -> PickedFile:
    return PickedFile(path=str(path), name=path.name, size=path.stat().st_size)


class NativeHandle(Protocol):
    def ToInt64(self) -> int: ...


class NativeWindow(Protocol):
    Handle: NativeHandle


class Window(Protocol):
    def evaluate_js(self, script: str) -> object: ...

    def create_file_dialog(
        self, dialog_type: int = ..., directory: str = ..., allow_multiple: bool = ...
    ) -> Sequence[str] | None: ...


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


class Api:
    """
    The methods the frontend calls through pywebview.

    Every public method becomes part of the frontend API and of the generated
    `BackendApi` TypeScript interface, so anything else must stay private.
    """

    _key: iroh.SecretKey
    _node: Node
    _events: EventSender
    _storage: Storage
    _transfers: dict[str, TransferItem]
    _peers: dict[str, str]
    _last_sent: dict[str, float]
    _lock: threading.Lock

    def __init__(
        self,
        key: iroh.SecretKey,
        node: Node,
        events: EventSender,
        storage: Storage,
    ) -> None:
        self._key = key
        self._node = node
        self._events = events
        self._storage = storage
        node.on_event = self._on_node_event
        node.on_stream = self._on_stream
        # Transfers running right now. Finished ones are also saved in storage.
        self._transfers = {}
        # Which device each transfer is with, needed when saving it to history.
        self._peers = {}
        self._last_sent = {}
        self._lock = threading.Lock()

    def _contact_name(self, device_id: str) -> str | None:
        contact = self._storage.get_connection(device_id)
        return contact["nickname"] if contact else None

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
        for contact in self._storage.list_connections():
            device_id = contact["device_id"]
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
                    name=contact["nickname"],
                    # TODO: learn the real device type (laptop, desktop, phone) from the other device.
                    kind=contact["kind"],
                    online=online,
                    status=status,
                    auto_accept=contact["auto_accept"],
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

    # TODO: rename a trusted device from the Manage screen (UC-02, UI-04).
    def save_connection(self, device_id: str, nickname: str) -> list[Connection]:
        self._storage.save_connection(device_id, nickname)
        return self.list_connections()

    def remove_connection(self, device_id: str) -> list[Connection]:
        self._storage.delete_connection(device_id)
        return self.list_connections()

    def set_auto_accept(self, device_id: str, enabled: bool) -> list[Connection]:
        _ = self._storage.set_auto_accept(device_id, bool(enabled))
        return self.list_connections()

    def copy_text(self, text: str) -> bool:
        try:
            pyperclip.copy(str(text))
        except pyperclip.PyperclipException:
            return False
        return True

    # TODO: let the user pick the save folder and use it for received files.
    def get_settings(self) -> Settings:
        return self._storage.get_settings()

    def pick_files(self) -> list[PickedFile]:
        window = self._events.window
        if window is None:
            return []
        chosen = window.create_file_dialog(OPEN_FILES_DIALOG, allow_multiple=True)
        return [picked_file(Path(path)) for path in chosen or []]

    def list_transfers(self) -> list[TransferItem]:
        with self._lock:
            running = [
                TransferItem(**item) for item in reversed(self._transfers.values())
            ]
        # History from earlier runs (and declined offers) comes after this run's.
        seen = {item["transfer_id"] for item in running}
        saved = [
            history_item(row)
            for row in self._storage.list_transfers()
            if row["transfer_id"] not in seen
        ]
        return running + saved

    # TODO: send to several devices at once, and let the user cancel a transfer.
    def send_files(self, device_id: str, paths: list[str]) -> None:
        files = [Path(path) for path in paths]
        ids = [
            self._add_transfer("send", device_id, file.name, file.stat().st_size)
            for file in files
        ]
        _ = self._node.submit(self._send(device_id, files, ids))

    async def _send(self, device_id: str, files: list[Path], ids: list[str]) -> None:
        try:
            conn = self._node.connection(device_id)
            if conn is None:
                raise transfer.TransferError("not connected")
            await transfer.send_files(
                conn, files, lambda index, done: self._progress(ids, index, done)
            )
        except Exception as error:
            self._finish(ids, "failed", describe_error(error))
        else:
            self._finish(ids, "complete")

    async def _on_stream(self, device_id: str, stream: iroh.BiStream) -> None:
        ids: list[str] = []

        def decide(offer: transfer.Offer) -> bool:
            if not self._should_accept(device_id, offer):
                self._record_rejected(device_id, offer)
                return False
            ids.extend(
                self._add_transfer("receive", device_id, file.name, file.size)
                for file in offer.files
            )
            return True

        try:
            _ = await transfer.receive_files(
                stream,
                Path.home() / self._storage.get_settings()["save_dir"],
                decide,
                lambda index, done: self._progress(ids, index, done),
            )
        except Exception as error:
            self._finish(ids, "failed", describe_error(error))
        else:
            self._finish(ids, "complete")

    def _should_accept(self, device_id: str, offer: transfer.Offer) -> bool:
        """Only contacts with auto-accept turned on can send files for now."""
        # TODO: ask the user instead of refusing everyone else (UC-04, UC-05), and cap the size of offer.
        _ = offer
        if self._storage.is_blocked(device_id):
            return False
        contact = self._storage.get_connection(device_id)
        return contact is not None and contact["auto_accept"]

    def _record_rejected(self, device_id: str, offer: transfer.Offer) -> None:
        """Keep declined offers in the history, except from blocked devices."""
        if self._storage.is_blocked(device_id):
            return  # a blocked device must not be able to fill the history
        name = self._contact_name(device_id) or short_id(device_id)
        for file in offer.files:
            self._storage.add_transfer(
                uuid.uuid4().hex,
                device_id,
                name,
                file.name,
                file.size,
                "receive",
                "rejected",
                "Declined",
            )

    def _add_transfer(
        self, direction: TransferDirection, device_id: str, file_name: str, size: int
    ) -> str:
        transfer_id = uuid.uuid4().hex
        item = TransferItem(
            transfer_id=transfer_id,
            direction=direction,
            peer_name=self._contact_name(device_id) or short_id(device_id),
            file_name=file_name,
            bytes_transferred=0,
            total_bytes=size,
            status="pending",
            error=None,
        )
        with self._lock:
            self._transfers[transfer_id] = item
            self._peers[transfer_id] = device_id
        self._publish(transfer_id)
        return transfer_id

    def _progress(self, ids: list[str], index: int, done: int) -> None:
        # Reaching file `index` means every file before it was confirmed.
        for earlier in ids[:index]:
            if self._transfers[earlier]["status"] != "complete":
                self._update(earlier, "complete")
        transfer_id = ids[index]
        item = self._transfers[transfer_id]
        first = item["status"] == "pending"
        item["bytes_transferred"] = done
        item["status"] = "in_progress"
        now = time.monotonic()
        if first or now - self._last_sent.get(transfer_id, 0) >= PROGRESS_INTERVAL:
            self._last_sent[transfer_id] = now
            self._publish(transfer_id)

    def _finish(
        self, ids: list[str], status: TransferStatus, error: str | None = None
    ) -> None:
        for transfer_id in ids:
            if self._transfers[transfer_id]["status"] != "complete":
                self._update(transfer_id, status, error)

    def _update(
        self, transfer_id: str, status: TransferStatus, error: str | None = None
    ) -> None:
        item = self._transfers[transfer_id]
        item["status"] = status
        item["error"] = error
        if status == "complete":
            item["bytes_transferred"] = item["total_bytes"]
        _ = self._last_sent.pop(transfer_id, None)
        self._save_history(transfer_id)
        self._publish(transfer_id)

    def _save_history(self, transfer_id: str) -> None:
        """Save a transfer once it has finished, so it survives a restart."""
        item = self._transfers[transfer_id]
        status = item["status"]
        if status == "pending" or status == "in_progress":
            return
        self._storage.add_transfer(
            transfer_id,
            self._peers[transfer_id],
            item["peer_name"],
            item["file_name"],
            item["total_bytes"],
            item["direction"],
            status,
            item["error"],
        )

    def _publish(self, transfer_id: str) -> None:
        item = TransferItem(**self._transfers[transfer_id])
        self._events.send(TransferUpdatedEvent(name="transfer_updated", transfer=item))


def history_item(row: dict[str, Any]) -> TransferItem:
    """Turn a saved history row into what the frontend shows."""
    complete = row["status"] == "complete"
    return TransferItem(
        transfer_id=row["transfer_id"],
        direction=row["direction"],
        peer_name=row["peer_name"],
        file_name=row["file_name"],
        bytes_transferred=row["size"] if complete else 0,
        total_bytes=row["size"],
        # The frontend has no "rejected" status; a declined offer shows as failed.
        status="complete" if complete else "failed",
        error=row["error"],
    )


def describe_error(error: Exception) -> str:
    if isinstance(error, transfer.TransferRejected):
        return "Declined by the other device"
    if isinstance(error, transfer.TransferError):
        return str(error)
    return "Connection lost"
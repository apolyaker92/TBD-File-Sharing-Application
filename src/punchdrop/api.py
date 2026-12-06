import asyncio
import json
import socket
import sys
import threading
import time
import uuid
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol, cast

import iroh
import pyperclip

from punchdrop import transfer
from punchdrop.database import RequestRow, Storage, TransferRow, short_id
from punchdrop.device_kind import this_device_kind
from punchdrop.models import (
    AddError,
    AddResult,
    AddSuccess,
    BackendEvent,
    BlockedDevice,
    Connection,
    ConnectionRequest,
    ConnectionRequestEvent,
    ConnectionsChangedEvent,
    Device,
    DeviceKind,
    NodeStatusEvent,
    PeerConnectedEvent,
    PeerDisconnectedEvent,
    PickedFile,
    Settings,
    TransferDirection,
    TransferItem,
    TransferRequest,
    TransferRequestsChangedEvent,
    TransferStatus,
    TransferUpdatedEvent,
)
from punchdrop.node import (
    Node,
    NodeEvent,
    PeerConnected,
    PeerDisconnected,
    StatusChanged,
)

# Progress events go through evaluate_js, so send at most this often per transfer.
PROGRESS_INTERVAL = 0.1
OPEN_FILES_DIALOG = 10  # webview.FileDialog.OPEN
FOLDER_DIALOG = 20  # webview.FileDialog.FOLDER
# How often to try again to reach devices that haven't got our request yet.
RETRY_INTERVAL = 30
# How long an incoming offer waits for the user before it is declined.
ASK_TIMEOUT = 60
# Most devices we don't know that can be connected at once, so a flood of
# made-up devices can't use up the app.
MAX_STRANGERS = 20


def device_name() -> str:
    return socket.gethostname().removesuffix(".local")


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
    _kind: DeviceKind
    _dialing: set[str]
    _retrying: bool
    _busy_strangers: set[str]
    _asking: dict[str, tuple[TransferRequest, "asyncio.Future[bool]"]]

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
        node.allow = self._allow
        # Transfers running right now. Finished ones are also saved in storage.
        self._transfers = {}
        # Which device each transfer is with, needed when saving it to history.
        self._peers = {}
        self._last_sent = {}
        self._lock = threading.Lock()
        self._kind = this_device_kind()
        # Devices we are connecting to right now, so we don't dial one twice.
        self._dialing = set()
        self._retrying = False
        # Unknown devices with a stream open to us right now.
        self._busy_strangers = set()
        # Incoming offers waiting for the user to accept or decline.
        self._asking = {}

    def _contact_name(self, device_id: str) -> str | None:
        contact = self._storage.get_connection(device_id)
        return contact["nickname"] if contact else None

    def _allow(self, device_id: str) -> bool:
        if self._storage.is_blocked(device_id):
            return False
        if self._storage.get_connection(device_id) is not None:
            return True
        strangers = [
            d
            for d in self._node.connected_ids()
            if self._storage.get_connection(d) is None
        ]
        return len(strangers) < MAX_STRANGERS

    def _on_node_event(self, event: NodeEvent) -> None:
        # Unknown devices coming and going don't change anything on screen.
        peer = isinstance(event, (PeerConnected, PeerDisconnected))
        if not peer or self._storage.get_connection(event.device_id) is not None:
            self._events.send(self._backend_event(event))
        if isinstance(event, StatusChanged) and event.status == "online":
            if not self._retrying:
                self._retrying = True
                _ = self._node.submit(self._retry_loop())
        if isinstance(event, PeerConnected):
            _ = self._node.submit(self._introduce(event.device_id))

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
            name=device_name(),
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
            if not contact["mutual"]:
                status = (
                    "Waiting for the device to accept"
                    if contact["notified"]
                    else "Request will be sent when the device is online"
                )
            elif online:
                status = describe_status(self._node.path(device_id))
            else:
                status = "Not connected"
            connections.append(
                Connection(
                    id=device_id,
                    short_id=short_id(device_id),
                    name=contact["nickname"],
                    kind=contact["kind"],
                    online=online,
                    status=status,
                    auto_accept=contact["auto_accept"],
                    pending=not contact["mutual"],
                )
            )
        return connections

    def add_connection(self, text: str, nickname: str) -> AddResult:
        """Trust a device and send it a request. It is sent later if the device is offline."""
        try:
            addr = parse_address(text)
        except iroh.IrohError:
            return AddError(ok=False, reason="invalid")
        device_id = str(addr.id())
        if device_id == str(self._key.public()):
            return AddError(ok=False, reason="self")
        self._trust(device_id, nickname, self._storage.get_request(device_id))
        _ = self._node.submit(self._introduce(device_id, addr))
        return AddSuccess(ok=True, connections=self.list_connections())

    def list_requests(self) -> list[ConnectionRequest]:
        return [
            ConnectionRequest(
                id=row["device_id"],
                short_id=short_id(row["device_id"]),
                name=row["name"],
                kind=row["kind"],
            )
            for row in self._storage.list_requests()
        ]

    def accept_request(self, device_id: str) -> None:
        request = self._storage.get_request(device_id)
        if request is None:
            return
        self._trust(device_id, "", request)
        _ = self._node.submit(self._introduce(device_id))

    def list_transfer_requests(self) -> list[TransferRequest]:
        with self._lock:
            return [request for request, _ in self._asking.values()]

    def answer_transfer(self, request_id: str, accept: bool) -> None:
        with self._lock:
            entry = self._asking.get(request_id)
        if entry is None:
            return  # already answered, or it timed out
        future = entry[1]

        def answer() -> None:
            if not future.done():
                future.set_result(accept)

        _ = future.get_loop().call_soon_threadsafe(answer)

    def block_device(self, device_id: str) -> None:
        """Block a device that sent a request (or a saved one) and hang up on it."""
        request = self._storage.get_request(device_id)
        self._storage.block_device(device_id, request["name"] if request else None)
        self._node.disconnect(device_id)

    def list_blocked(self) -> list[BlockedDevice]:
        return [
            BlockedDevice(
                id=row["device_id"],
                short_id=short_id(row["device_id"]),
                name=row["nickname"],
            )
            for row in self._storage.list_blocked()
        ]

    def unblock_device(self, device_id: str) -> None:
        _ = self._storage.unblock_device(device_id)

    def remove_connection(self, device_id: str) -> list[Connection]:
        _ = self._storage.delete_connection(device_id)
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

    def get_settings(self) -> Settings:
        return self._storage.get_settings()

    def pick_save_folder(self) -> Settings:
        """Let the user choose where received files are saved."""
        window = self._events.window
        if window is None:
            return self.get_settings()
        chosen = window.create_file_dialog(
            FOLDER_DIALOG, directory=self.get_settings()["save_dir"]
        )
        if not chosen:
            return self.get_settings()
        return self._storage.update_settings(save_dir=chosen[0])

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

    def _trust(self, device_id: str, nickname: str, request: RequestRow | None) -> None:
        """Save a device as trusted. If it already sent us a request, we're connected both ways."""
        contact = self._storage.get_connection(device_id)
        name = (
            nickname.strip()
            or (request["name"] if request else "")
            or (contact["nickname"] if contact else "")
        )
        self._storage.save_connection(
            device_id, name, request["kind"] if request else None
        )
        if request is not None:
            _ = self._storage.set_mutual(device_id)
            _ = self._storage.delete_request(device_id)

    async def _introduce(
        self, device_id: str, addr: iroh.EndpointAddr | None = None
    ) -> None:
        """Send a trusted device our side of the request, if it hasn't got it yet."""
        contact = self._storage.get_connection(device_id)
        if contact is None or contact["notified"] or device_id in self._dialing:
            return
        self._dialing.add(device_id)
        try:
            conn = await self._node.open(device_id, addr)
            await transfer.send_trust(conn, device_name(), self._kind)
        except Exception:
            return  # tried again when the device connects, or by _retry_loop
        finally:
            self._dialing.discard(device_id)
        _ = self._storage.set_notified(device_id)
        self._changed()

    async def _retry_loop(self) -> None:
        while True:
            self._retry()
            await asyncio.sleep(RETRY_INTERVAL)

    def _retry(self) -> None:
        """Resend requests that weren't delivered, and reconnect to trusted devices."""
        for contact in self._storage.list_connections():
            device_id = contact["device_id"]
            if not contact["notified"]:
                _ = self._node.submit(self._introduce(device_id))
            elif contact["mutual"] and not self._node.is_connected(device_id):
                _ = self._node.submit(self._reconnect(device_id))

    async def _reconnect(self, device_id: str) -> None:
        """Connect to a trusted device, so it shows as online."""
        if device_id in self._dialing:
            return
        self._dialing.add(device_id)
        try:
            _ = await self._node.open(device_id)
        except Exception:
            pass  # still offline; tried again by _retry_loop
        finally:
            self._dialing.discard(device_id)

    async def _on_stream(self, device_id: str, stream: iroh.BiStream) -> None:
        # A device we don't trust only ever needs one stream, to send its request.
        stranger = self._storage.get_connection(device_id) is None
        if stranger and device_id in self._busy_strangers:
            await transfer.abort(stream)
            return
        if stranger:
            self._busy_strangers.add(device_id)
        try:
            await self._handle_stream(device_id, stream)
        finally:
            self._busy_strangers.discard(device_id)

    async def _handle_stream(self, device_id: str, stream: iroh.BiStream) -> None:
        try:
            message = await transfer.read_message(stream.recv())
            if message.get("type") == "trust":
                await self._on_trust(device_id, stream, message)
                return
            offer = transfer.parse_offer(message)
        except Exception:
            await transfer.abort(stream)
            return
        await self._receive(device_id, stream, offer)

    async def _on_trust(
        self, device_id: str, stream: iroh.BiStream, message: transfer.Message
    ) -> None:
        """Another device trusts us: either it accepted our request, or it sent us one."""
        if self._storage.is_blocked(device_id):
            raise transfer.TransferError("blocked")  # hang up without telling it why
        name, kind = transfer.parse_trust(message)
        contact = self._storage.get_connection(device_id)
        if contact is not None:
            # Keep a nickname the user chose; replace the short ID placeholder.
            # Only updates: if the user just removed or blocked it, that wins.
            if contact["nickname"] == short_id(device_id):
                contact["nickname"] = name
            changed = self._storage.update_connection(
                device_id, contact["nickname"], kind
            )
            _ = self._storage.set_mutual(device_id)
        else:
            # A repeated request only updates the saved one, without telling the user again.
            changed = self._storage.add_request(device_id, name, kind)
            row = self._storage.get_request(device_id)
            if changed and row is not None:
                # Built from the saved row, which fills in a name if none was sent.
                request = ConnectionRequest(
                    id=device_id,
                    short_id=short_id(device_id),
                    name=row["name"],
                    kind=row["kind"],
                )
                self._events.send(
                    ConnectionRequestEvent(name="connection_request", request=request)
                )
        send = stream.send()
        await transfer.write_message(send, {"type": "ok"})
        await send.finish()
        if changed:
            self._changed()

    def _changed(self) -> None:
        self._events.send(ConnectionsChangedEvent(name="connections_changed"))

    async def _receive(
        self, device_id: str, stream: iroh.BiStream, offer: transfer.Offer
    ) -> None:
        ids: list[str] = []

        async def decide(offer: transfer.Offer) -> bool:
            if not await self._should_accept(device_id, offer):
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
                offer,
                Path.home() / self._storage.get_settings()["save_dir"],
                decide,
                lambda index, done: self._progress(ids, index, done),
            )
        except Exception as error:
            self._finish(ids, "failed", describe_error(error))
        else:
            self._finish(ids, "complete")

    async def _should_accept(self, device_id: str, offer: transfer.Offer) -> bool:
        """Accept contacts with auto-accept on, ask about other contacts, refuse everyone else."""
        if self._storage.is_blocked(device_id):
            return False
        contact = self._storage.get_connection(device_id)
        if contact is None:
            return False
        if contact["auto_accept"]:
            return True
        return await self._ask(device_id, contact["nickname"], offer)

    async def _ask(self, device_id: str, peer_name: str, offer: transfer.Offer) -> bool:
        """Show the offer to the user and wait for their answer (UC-04)."""
        request = TransferRequest(
            id=uuid.uuid4().hex,
            peer_name=peer_name,
            peer_short_id=short_id(device_id),
            files=[file.name for file in offer.files],
            total_bytes=sum(file.size for file in offer.files),
        )
        future: asyncio.Future[bool] = asyncio.get_running_loop().create_future()
        with self._lock:
            self._asking[request["id"]] = (request, future)
        self._transfer_requests_changed()
        try:
            return await asyncio.wait_for(future, ASK_TIMEOUT)
        except TimeoutError:
            return False
        finally:
            with self._lock:
                del self._asking[request["id"]]
            self._transfer_requests_changed()

    def _transfer_requests_changed(self) -> None:
        self._events.send(
            TransferRequestsChangedEvent(name="transfer_requests_changed")
        )

    def _record_rejected(self, device_id: str, offer: transfer.Offer) -> None:
        """Keep declined offers from saved devices in the history."""
        name = self._contact_name(device_id)
        if name is None:
            return  # strangers must not be able to fill the history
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


def history_item(row: TransferRow) -> TransferItem:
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

"""
Shared types between frontend and backend
"""

from typing import Literal, TypedDict

NodeStatus = Literal["starting", "online", "error", "stopped"]
DeviceKind = Literal["phone", "laptop", "desktop", "unknown"]
AddFailure = Literal["invalid", "self"]
TransferDirection = Literal["send", "receive"]
TransferStatus = Literal["pending", "in_progress", "complete", "failed"]


class Device(TypedDict):
    name: str
    id: str
    short_id: str
    status: NodeStatus
    ticket: str | None


class Connection(TypedDict):
    id: str
    short_id: str
    name: str
    kind: DeviceKind
    online: bool
    status: str
    auto_accept: bool
    # We added this device but it hasn't accepted yet.
    pending: bool


class ConnectionRequest(TypedDict):
    id: str
    short_id: str
    name: str
    kind: DeviceKind


class BlockedDevice(TypedDict):
    id: str
    short_id: str
    name: str | None


class Settings(TypedDict):
    save_dir: str


class AddSuccess(TypedDict):
    ok: Literal[True]
    connections: list[Connection]


class AddError(TypedDict):
    ok: Literal[False]
    reason: AddFailure


AddResult = AddSuccess | AddError


class PickedFile(TypedDict):
    path: str
    name: str
    size: int


class TransferItem(TypedDict):
    transfer_id: str
    direction: TransferDirection
    peer_name: str
    file_name: str
    bytes_transferred: int
    total_bytes: int
    status: TransferStatus
    error: str | None


class TransferRequest(TypedDict):
    """Files a saved device wants to send, waiting for the user to accept or decline."""

    id: str
    peer_name: str
    peer_short_id: str
    files: list[str]
    total_bytes: int


class NodeStatusEvent(TypedDict):
    name: Literal["node_status"]
    status: NodeStatus


class PeerFields(TypedDict):
    id: str
    short_id: str
    contact_name: str | None


class PeerConnectedEvent(PeerFields):
    name: Literal["peer_connected"]
    path: str
    incoming: bool


class PeerDisconnectedEvent(PeerFields):
    name: Literal["peer_disconnected"]


class ConnectionRequestEvent(TypedDict):
    name: Literal["connection_request"]
    request: ConnectionRequest


class ConnectionsChangedEvent(TypedDict):
    name: Literal["connections_changed"]


class TransferRequestsChangedEvent(TypedDict):
    name: Literal["transfer_requests_changed"]


class FilesDroppedEvent(TypedDict):
    name: Literal["files_dropped"]
    files: list[PickedFile]


class TransferUpdatedEvent(TypedDict):
    name: Literal["transfer_updated"]
    transfer: TransferItem


BackendEvent = (
    NodeStatusEvent
    | PeerConnectedEvent
    | PeerDisconnectedEvent
    | ConnectionRequestEvent
    | ConnectionsChangedEvent
    | FilesDroppedEvent
    | TransferUpdatedEvent
    | TransferRequestsChangedEvent
)

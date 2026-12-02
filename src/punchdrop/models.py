"""
Shared types between frontend and backend
"""

from typing import Literal, TypedDict

NodeStatus = Literal["starting", "online", "error", "stopped"]
DeviceKind = Literal["phone", "laptop", "desktop", "unknown"]
VerifyFailure = Literal["invalid", "self", "offline", "unreachable"]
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


class Settings(TypedDict):
    save_dir: str


class VerifySuccess(TypedDict):
    ok: Literal[True]
    id: str
    short_id: str
    status: str
    existing_name: str | None


class VerifyError(TypedDict):
    ok: Literal[False]
    reason: VerifyFailure


VerifyResult = VerifySuccess | VerifyError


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
    | FilesDroppedEvent
    | TransferUpdatedEvent
)

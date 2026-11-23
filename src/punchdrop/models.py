"""
Shared types between frontend and backend
"""

from typing import Literal, TypedDict

NodeStatus = Literal["starting", "online", "error", "stopped"]
DeviceKind = Literal["phone", "laptop", "desktop"]
VerifyFailure = Literal["invalid", "self", "offline", "unreachable"]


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


class Settings(TypedDict):
    auto_accept: bool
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


BackendEvent = NodeStatusEvent | PeerConnectedEvent | PeerDisconnectedEvent

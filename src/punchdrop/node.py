import asyncio
import threading
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import TypeVar

import iroh

from punchdrop import network
from punchdrop.models import NodeStatus

# TODO: tune the timeout; an unreachable device makes Add connection wait this long.
CONNECT_TIMEOUT = 20

T = TypeVar("T")


@dataclass(frozen=True)
class StatusChanged:
    status: NodeStatus


@dataclass(frozen=True)
class PeerConnected:
    device_id: str
    path: str
    incoming: bool


@dataclass(frozen=True)
class PeerDisconnected:
    device_id: str


NodeEvent = StatusChanged | PeerConnected | PeerDisconnected
EventHandler = Callable[[NodeEvent], None]


def ignore_event(_event: NodeEvent) -> None:
    pass


class Node:
    on_event: EventHandler
    endpoint: iroh.Endpoint | None
    status: NodeStatus

    _key: iroh.SecretKey
    _loop: asyncio.AbstractEventLoop
    _thread: threading.Thread
    _connections: dict[str, iroh.Connection]
    _paths: dict[str, str]
    _ready: threading.Event

    def __init__(
        self, key: iroh.SecretKey, on_event: EventHandler | None = None
    ) -> None:
        self._key = key
        self.on_event = on_event or ignore_event
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._connections = {}
        self._paths = {}
        self._ready = threading.Event()
        self.endpoint = None
        self.status = "starting"

    # TODO: reconnect to saved trusted devices on startup and when they come back online.
    def start(self) -> None:
        self._thread.start()
        _ = asyncio.run_coroutine_threadsafe(self._start(), self._loop)

    def wait_until_ready(self, timeout: float) -> bool:
        return self._ready.wait(timeout)

    def stop(self) -> None:
        if self.status == "stopped":
            return
        self.status = "stopped"
        if self.endpoint is not None:
            try:
                self._run(self._close(), timeout=15)
            except TimeoutError:
                pass
        _ = self._loop.call_soon_threadsafe(self._loop.stop)

    async def _close(self) -> None:
        for conn in list(self._connections.values()):
            conn.close(0, b"closing")
        self._connections.clear()
        assert self.endpoint is not None
        await self.endpoint.close()

    def ticket(self) -> str | None:
        return network.create_ticket(self.endpoint) if self.endpoint else None

    def is_connected(self, device_id: str) -> bool:
        return device_id in self._connections

    def path(self, device_id: str) -> str | None:
        return self._paths.get(device_id)

    def connect(self, addr: iroh.EndpointAddr) -> str:
        return self._run(self._connect(addr), timeout=CONNECT_TIMEOUT + 10)

    def _run(self, coro: Coroutine[object, object, T], timeout: float) -> T:
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    async def _start(self) -> None:
        try:
            self.endpoint = await network.bind_endpoint(self._key)
        except Exception:
            self.status = "error"
            self.on_event(StatusChanged(self.status))
            return
        self.status = "online"
        self._ready.set()
        self.on_event(StatusChanged(self.status))
        _ = self._loop.create_task(self._accept_loop())

    # TODO: refuse devices on the blocked list, and decide what to do with unknown devices (UC-01, BlockedDevice).
    async def _accept_loop(self) -> None:
        assert self.endpoint is not None
        while True:
            try:
                conn = await network.accept(self.endpoint)
            except iroh.IrohError:
                await asyncio.sleep(0.1)
                continue
            if conn is None:
                return
            _ = self._loop.create_task(self._track(conn, incoming=True))

    async def _connect(self, addr: iroh.EndpointAddr) -> str:
        assert self.endpoint is not None
        conn = await asyncio.wait_for(
            self.endpoint.connect(addr, network.ALPN), CONNECT_TIMEOUT
        )
        return await self._track(conn, incoming=False)

    # TODO: send and receive files over this connection: header (name, size, BLAKE3 hash), chunks, verify (UC-03).
    # TODO: handle both devices dialing each other at once (two connections open for the same device).
    async def _track(self, conn: iroh.Connection, incoming: bool) -> str:
        device_id = str(conn.remote_id())
        self._connections[device_id] = conn
        path = await network.wait_for_direct_path(conn, seconds=3)
        self._paths[device_id] = path
        self.on_event(PeerConnected(device_id, path, incoming))
        _ = self._loop.create_task(self._watch(device_id, conn))
        return path

    async def _watch(self, device_id: str, conn: iroh.Connection) -> None:
        try:
            _ = await conn.closed()
        except iroh.IrohError:
            pass
        if self._connections.get(device_id) is conn:
            del self._connections[device_id]
            _ = self._paths.pop(device_id, None)
            self.on_event(PeerDisconnected(device_id))

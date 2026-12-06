import asyncio
import threading
from collections.abc import Callable, Coroutine
from concurrent.futures import Future
from dataclasses import dataclass
from typing import TypeVar

import iroh

from punchdrop import network
from punchdrop.models import NodeStatus

# How long to try reaching a device before giving up.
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
# Runs on the node's event loop for each stream another device opens to us.
StreamHandler = Callable[[str, iroh.BiStream], Coroutine[object, object, None]]


def ignore_event(_event: NodeEvent) -> None:
    pass


def allow_all(_device_id: str) -> bool:
    return True


class Node:
    on_event: EventHandler
    on_stream: StreamHandler | None
    # Decides whether a device that connects to us may stay connected.
    allow: Callable[[str], bool]
    endpoint: iroh.Endpoint | None
    status: NodeStatus

    _key: iroh.SecretKey
    _loop: asyncio.AbstractEventLoop
    _thread: threading.Thread
    _connections: dict[str, iroh.Connection]
    _paths: dict[str, str]
    _ready: threading.Event
    _tasks: set[asyncio.Task[object]]

    def __init__(
        self, key: iroh.SecretKey, on_event: EventHandler | None = None
    ) -> None:
        self._key = key
        self.on_event = on_event or ignore_event
        self.on_stream = None
        self.allow = allow_all
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._connections = {}
        self._paths = {}
        self._ready = threading.Event()
        self._tasks = set()
        self.endpoint = None
        self.status = "starting"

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
        # Stop background work, like the API's retry loop, before the loop stops.
        for task in asyncio.all_tasks():
            if task is not asyncio.current_task():
                _ = task.cancel()

    def ticket(self) -> str | None:
        return network.create_ticket(self.endpoint) if self.endpoint else None

    def is_connected(self, device_id: str) -> bool:
        return device_id in self._connections

    def connected_ids(self) -> list[str]:
        return list(self._connections)

    def path(self, device_id: str) -> str | None:
        return self._paths.get(device_id)

    def connection(self, device_id: str) -> iroh.Connection | None:
        return self._connections.get(device_id)

    def disconnect(self, device_id: str) -> None:
        conn = self._connections.get(device_id)
        if conn is not None:
            conn.close(0, b"closing")

    async def open(
        self, device_id: str, addr: iroh.EndpointAddr | None = None
    ) -> iroh.Connection:
        """The connection to a device, connecting if there isn't one yet.

        Without `addr` (from a ticket), the device is looked up by its ID.
        """
        conn = self._connections.get(device_id)
        if conn is None:
            if addr is None:
                addr = iroh.EndpointAddr(
                    iroh.EndpointId.from_string(device_id), None, []
                )
            _ = await self._connect(addr)
            conn = self._connections[device_id]
        return conn

    def submit(self, coro: Coroutine[object, object, T]) -> "Future[T]":
        """Run `coro` on the node's event loop without waiting for it."""
        return asyncio.run_coroutine_threadsafe(coro, self._loop)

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
        self._spawn(self._accept_loop())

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
            self._spawn(self._track(conn, incoming=True))

    async def _connect(self, addr: iroh.EndpointAddr) -> str:
        assert self.endpoint is not None
        conn = await asyncio.wait_for(
            self.endpoint.connect(addr, network.ALPN), CONNECT_TIMEOUT
        )
        return await self._track(conn, incoming=False)

    # TODO: handle both devices dialing each other at once (two connections open for the same device).
    async def _track(self, conn: iroh.Connection, incoming: bool) -> str:
        device_id = str(conn.remote_id())
        if incoming and not self.allow(device_id):
            conn.close(0, b"closing")
            return ""
        self._connections[device_id] = conn
        path = await network.wait_for_direct_path(conn, seconds=3)
        self._paths[device_id] = path
        self.on_event(PeerConnected(device_id, path, incoming))
        self._spawn(self._watch(device_id, conn))
        self._spawn(self._serve(device_id, conn))
        return path

    def _spawn(self, coro: Coroutine[object, object, object]) -> None:
        # The loop only keeps weak references to tasks, so hold them until they finish.
        task = self._loop.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _serve(self, device_id: str, conn: iroh.Connection) -> None:
        while True:
            try:
                stream = await conn.accept_bi()
            except iroh.IrohError:
                return
            if self.on_stream is not None:
                self._spawn(self.on_stream(device_id, stream))

    async def _watch(self, device_id: str, conn: iroh.Connection) -> None:
        try:
            _ = await conn.closed()
        except iroh.IrohError:
            pass
        if self._connections.get(device_id) is conn:
            del self._connections[device_id]
            _ = self._paths.pop(device_id, None)
            self.on_event(PeerDisconnected(device_id))

import asyncio
import threading

import iroh

from tbd_file_sharing import network

# TODO: tune the timeout; an unreachable device makes Add connection wait this long.
CONNECT_TIMEOUT = 20


class Node:
    def __init__(self, key: iroh.SecretKey, on_event=None):
        self._key = key
        self._on_event = on_event or (lambda name, payload: None)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, daemon=True)
        self._connections = {}
        self._paths = {}
        self._ready = threading.Event()
        self.endpoint = None
        self.status = "starting"

    # TODO: reconnect to saved trusted devices on startup and when they come back online.
    def start(self):
        self._thread.start()
        asyncio.run_coroutine_threadsafe(self._start(), self._loop)

    def wait_until_ready(self, timeout: float) -> bool:
        return self._ready.wait(timeout)

    def stop(self):
        if self.status == "stopped":
            return
        self.status = "stopped"
        if self.endpoint is not None:
            try:
                self._run(self._close(), timeout=15)
            except TimeoutError:
                pass
        self._loop.call_soon_threadsafe(self._loop.stop)

    async def _close(self):
        for conn in list(self._connections.values()):
            conn.close(0, b"closing")
        self._connections.clear()
        await self.endpoint.close()

    def ticket(self) -> str | None:
        return network.create_ticket(self.endpoint) if self.endpoint else None

    def is_connected(self, device_id: str) -> bool:
        return device_id in self._connections

    def path(self, device_id: str) -> str | None:
        return self._paths.get(device_id)

    def connect(self, addr: iroh.EndpointAddr) -> str:
        return self._run(self._connect(addr), timeout=CONNECT_TIMEOUT + 10)

    def _run(self, coro, timeout):
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result(timeout)

    async def _start(self):
        try:
            self.endpoint = await network.bind_endpoint(self._key)
        except Exception:
            self.status = "error"
            self._on_event("node_status", {"status": self.status})
            return
        self.status = "online"
        self._ready.set()
        self._on_event("node_status", {"status": self.status})
        self._loop.create_task(self._accept_loop())

    # TODO: refuse devices on the blocked list, and decide what to do with unknown devices (UC-01, BlockedDevice).
    async def _accept_loop(self):
        while True:
            try:
                conn = await network.accept(self.endpoint)
            except iroh.IrohError:
                await asyncio.sleep(0.1)
                continue
            if conn is None:
                return
            self._loop.create_task(self._track(conn, incoming=True))

    async def _connect(self, addr: iroh.EndpointAddr) -> str:
        conn = await asyncio.wait_for(self.endpoint.connect(addr, network.ALPN), CONNECT_TIMEOUT)
        return await self._track(conn, incoming=False)

    # TODO: send and receive files over this connection: header (name, size, BLAKE3 hash), chunks, verify (UC-03).
    # TODO: handle both devices dialing each other at once (two connections open for the same device).
    async def _track(self, conn: iroh.Connection, incoming: bool) -> str:
        device_id = str(conn.remote_id())
        self._connections[device_id] = conn
        path = await network.wait_for_direct_path(conn, seconds=3)
        self._paths[device_id] = path
        self._on_event("peer_connected", {"id": device_id, "path": path, "incoming": incoming})
        self._loop.create_task(self._watch(device_id, conn))
        return path

    async def _watch(self, device_id: str, conn: iroh.Connection):
        try:
            await conn.closed()
        except iroh.IrohError:
            pass
        if self._connections.get(device_id) is conn:
            del self._connections[device_id]
            self._paths.pop(device_id, None)
            self._on_event("peer_disconnected", {"id": device_id})

import asyncio

import iroh

# Bump the number when the transfer protocol changes in a way old versions cannot read.
ALPN = b"punchdrop/1"


async def bind_endpoint(key: iroh.SecretKey) -> iroh.Endpoint:
    # TODO: decide on relays and discovery for privacy (self-host iroh-relay, maybe turn off public DNS discovery).
    options = iroh.EndpointOptions(
        preset=iroh.preset_n0(), secret_key=key.to_bytes(), alpns=[ALPN]
    )
    endpoint = await iroh.Endpoint.bind(options)
    await endpoint.online()
    return endpoint


def create_ticket(endpoint: iroh.Endpoint) -> str:
    return str(iroh.EndpointTicket.from_addr(endpoint.addr()))


async def connect(endpoint: iroh.Endpoint, ticket: str) -> iroh.Connection:
    addr = iroh.EndpointTicket.from_string(ticket).endpoint_addr()
    return await endpoint.connect(addr, ALPN)


async def accept(endpoint: iroh.Endpoint) -> iroh.Connection | None:
    incoming = await endpoint.accept_next()
    if incoming is None:
        return None
    return await (await incoming.accept()).connect()


def describe_path(conn: iroh.Connection) -> str:
    for path in conn.paths():
        if path.is_selected:
            kind = "relayed" if path.is_relay else "direct"
            return f"{kind} via {path.remote_addr}, {path.rtt_ms} ms"
    return "unknown"


async def wait_for_direct_path(conn: iroh.Connection, seconds: float = 5) -> str:
    for _ in range(int(seconds / 0.5)):
        if describe_path(conn).startswith("direct"):
            break
        await asyncio.sleep(0.5)
    return describe_path(conn)

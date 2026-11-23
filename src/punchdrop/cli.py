import argparse
import asyncio

import iroh

from punchdrop import identity, network


async def wait_for_connections(endpoint: iroh.Endpoint) -> None:
    print(f"Ticket: {network.create_ticket(endpoint)}")
    print("Waiting for connections, press Ctrl+C to stop")
    while True:
        conn = await network.accept(endpoint)
        if conn is None:
            return
        print(f"Connected to {conn.remote_id()}")
        print(f"Path: {await network.wait_for_direct_path(conn)}")


async def connect_to(endpoint: iroh.Endpoint, ticket: str) -> None:
    conn = await network.connect(endpoint, ticket)
    print(f"Connected to {conn.remote_id()}")
    print(f"Path: {await network.wait_for_direct_path(conn)}")
    conn.close(0, b"done")


# TODO: remove this command-line test once the app covers it, or turn it into send/receive commands.
async def main(ticket: str | None) -> None:
    key = identity.get_private_key()
    endpoint = await network.bind_endpoint(key)
    try:
        print(f"Device ID: {key.public()}")
        if ticket:
            await connect_to(endpoint, ticket)
        else:
            await wait_for_connections(endpoint)
    finally:
        await endpoint.close()


def cli() -> None:
    parser = argparse.ArgumentParser()
    _ = parser.add_argument(
        "ticket", nargs="?", help="connect to the device that printed this ticket"
    )
    args = parser.parse_args()
    try:
        asyncio.run(main(args.ticket))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    cli()

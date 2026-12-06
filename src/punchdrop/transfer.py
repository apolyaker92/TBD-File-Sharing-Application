"""The file transfer protocol. See docs/protocol.md."""

import asyncio
import hashlib
import json
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, TypeVar, cast

import iroh

from punchdrop.models import DeviceKind

PROTOCOL_VERSION = 1
CHUNK_SIZE = 64 * 1024
MAX_MESSAGE_SIZE = 1024 * 1024
MAX_FILES = 10_000
# TODO: make the size limit a setting, and check free disk space before accepting.
MAX_FILE_SIZE = 100 * 1024**3
# A transfer fails if the other device sends or reads nothing for this long.
IDLE_TIMEOUT = 30
# How long the sender waits for the accept or reject reply, which can need the
# other user to answer. Longer than the receiver's ASK_TIMEOUT in api.py.
REPLY_TIMEOUT = 90

MAX_NAME_LENGTH = 64
KINDS: tuple[DeviceKind, ...] = ("phone", "laptop", "desktop", "unknown")

# Windows refuses these in file names, so strip them even when receiving on macOS.
UNSAFE_CHARACTERS = '<>:"|?*'
# Windows treats these names as devices, with or without an extension.
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{name}{n}" for name in ("COM", "LPT") for n in range(1, 10)
}

T = TypeVar("T")

Message = dict[str, object]
# Called with the index of the file being sent or received and its bytes done so far.
ProgressHandler = Callable[[int, int], None]


class TransferError(Exception):
    pass


class TransferRejected(TransferError):
    pass


@dataclass(frozen=True)
class FileOffer:
    name: str
    size: int


@dataclass(frozen=True)
class Offer:
    files: list[FileOffer]

    @property
    def total_size(self) -> int:
        return sum(file.size for file in self.files)


async def write_message(stream: iroh.SendStream, message: Message) -> None:
    data = json.dumps(message).encode()
    await within_timeout(stream.write_all(len(data).to_bytes(4, "big") + data))


async def read_message(
    stream: iroh.RecvStream, timeout: float | None = None
) -> Message:
    size = int.from_bytes(await within_timeout(stream.read_exact(4), timeout), "big")
    if size > MAX_MESSAGE_SIZE:
        raise TransferError(f"message too large ({size} bytes)")
    try:
        message: object = json.loads(await within_timeout(stream.read_exact(size)))
    except ValueError as error:
        raise TransferError("message is not valid JSON") from error
    if not isinstance(message, dict):
        raise TransferError("message is not an object")
    result = cast(Message, message)
    if not isinstance(result.get("type"), str):
        raise TransferError("message has no type")
    return result


def parse_offer(message: Message) -> Offer:
    files = message.get("files")
    if message.get("type") != "offer" or not isinstance(files, list):
        raise TransferError("expected an offer")
    if message.get("version") != PROTOCOL_VERSION:
        raise TransferError(f"unsupported protocol version {message.get('version')!r}")
    if not 0 < len(cast(list[object], files)) <= MAX_FILES:
        raise TransferError("offer has no files or too many")
    offers: list[FileOffer] = []
    for item in cast(list[object], files):
        if not isinstance(item, dict):
            raise TransferError("bad file entry")
        entry = cast(Message, item)
        name, size = entry.get("name"), entry.get("size")
        if (
            not isinstance(name, str)
            or not isinstance(size, int)
            or isinstance(size, bool)
        ):
            raise TransferError("bad file entry")
        if not 0 <= size <= MAX_FILE_SIZE:
            raise TransferError(f"file too large: {name}")
        offers.append(FileOffer(safe_name(name), size))
    return Offer(offers)


def safe_name(name: str) -> str:
    """Keep only the last path part of a name, so a sender can't write outside the save folder."""
    base = name.replace("\\", "/").split("/")[-1]
    base = "".join(
        "_" if c in UNSAFE_CHARACTERS or unicodedata.category(c) == "Cc" else c
        for c in base
        if unicodedata.category(c) != "Cf"
    )
    base = base.strip().rstrip(".")
    if base.split(".")[0].strip().upper() in RESERVED_NAMES:
        base = "_" + base
    return base if base not in ("", ".", "..") else "file"


def clean_text(text: str) -> str:
    """Drop control and invisible formatting characters, like the ones that flip text right to left."""
    return "".join(c for c in text if unicodedata.category(c) not in ("Cc", "Cf"))


async def within_timeout(step: Awaitable[T], timeout: float | None = None) -> T:
    try:
        return await asyncio.wait_for(step, timeout or IDLE_TIMEOUT)
    except TimeoutError:
        raise TransferError("the other device stopped responding") from None


def unique_path(folder: Path, name: str) -> Path:
    """Where to save a received file without overwriting anything already there."""
    # TODO: pick a free name when this one is taken, instead of failing the transfer.
    path = folder / name
    if path.exists():
        raise TransferError(f"{name} already exists")
    return path


async def send_files(
    conn: iroh.Connection, paths: list[Path], on_progress: ProgressHandler
) -> None:
    """Offer `paths` to the other device and send them if it accepts. Raises on rejection or failure."""
    files = [FileOffer(path.name, path.stat().st_size) for path in paths]
    stream = await conn.open_bi()
    send, recv = stream.send(), stream.recv()
    try:
        await write_message(
            send,
            {
                "type": "offer",
                "version": PROTOCOL_VERSION,
                "files": [{"name": f.name, "size": f.size} for f in files],
            },
        )
        reply = await read_message(recv, REPLY_TIMEOUT)
        if reply.get("type") == "reject":
            await send.finish()
            raise TransferRejected(str(reply.get("reason", "rejected")))
        if reply.get("type") != "accept":
            raise TransferError("expected accept or reject")

        for index, (path, file) in enumerate(zip(paths, files)):
            digest = hashlib.sha256()
            sent = 0
            with path.open("rb") as source:
                while chunk := source.read(min(CHUNK_SIZE, file.size - sent)):
                    digest.update(chunk)
                    await within_timeout(send.write_all(chunk))
                    sent += len(chunk)
                    on_progress(index, sent)
            if sent != file.size:
                raise TransferError(f"{file.name} changed while it was being sent")

            await write_message(send, {"type": "done", "sha256": digest.hexdigest()})
            if (await read_message(recv)).get("type") != "ok":
                raise TransferError(f"{file.name} was not confirmed")

        await send.finish()
    except BaseException:
        await _abort(send, recv)
        raise


async def receive_files(
    stream: iroh.BiStream,
    offer: Offer,
    save_dir: Path,
    decide: Callable[[Offer], Awaitable[bool]],
    on_progress: ProgressHandler,
) -> list[Path]:
    """Answer an offer read from `stream`, and if `decide` accepts it, save each file into `save_dir`."""
    send, recv = stream.send(), stream.recv()

    if not await decide(offer):
        await write_message(send, {"type": "reject", "reason": "declined"})
        await send.finish()
        return []
    await write_message(send, {"type": "accept", "start_at": [0] * len(offer.files)})

    saved: list[Path] = []
    try:
        save_dir.mkdir(parents=True, exist_ok=True)
        for index, file in enumerate(offer.files):
            target = unique_path(save_dir, file.name)
            part = target.with_name(target.name + ".part")
            # Opened outside the try: if a .part file is already there, fail without deleting it.
            out = part.open("xb")
            try:
                with out:
                    digest = await _receive_bytes(
                        recv, out, file.size, index, on_progress
                    )
                done = await read_message(recv)
                if done.get("type") != "done" or done.get("sha256") != digest:
                    raise TransferError(f"{file.name} arrived damaged")
                _ = part.rename(target)
            except BaseException:
                part.unlink(missing_ok=True)
                raise
            await write_message(send, {"type": "ok"})
            saved.append(target)
        await send.finish()
    except BaseException:
        await _abort(send, recv)
        raise
    return saved


async def send_trust(conn: iroh.Connection, name: str, kind: DeviceKind) -> None:
    """Tell the other device we trust it. Raises if it doesn't answer ok."""
    stream = await conn.open_bi()
    send, recv = stream.send(), stream.recv()
    try:
        await write_message(
            send,
            {"type": "trust", "version": PROTOCOL_VERSION, "name": name, "kind": kind},
        )
        if (await read_message(recv)).get("type") != "ok":
            raise TransferError("expected ok")
        await send.finish()
    except BaseException:
        await abort(stream)
        raise


def parse_trust(message: Message) -> tuple[str, DeviceKind]:
    """The name and kind a device sent about itself, cleaned up."""
    name, kind = message.get("name"), message.get("kind")
    name = (
        " ".join(clean_text(name).split())[:MAX_NAME_LENGTH]
        if isinstance(name, str)
        else ""
    )
    for known in KINDS:
        if kind == known:
            return name, known
    return name, "unknown"


async def abort(stream: iroh.BiStream) -> None:
    await _abort(stream.send(), stream.recv())


async def _abort(send: iroh.SendStream, recv: iroh.RecvStream) -> None:
    """Tell the other side this transfer failed, so it stops waiting instead of hanging."""
    for close in (lambda: send.reset(1), lambda: recv.stop(1)):
        try:
            await close()
        except iroh.IrohError:
            pass


async def _receive_bytes(
    recv: iroh.RecvStream,
    out: BinaryIO,
    size: int,
    index: int,
    on_progress: ProgressHandler,
) -> str:
    digest = hashlib.sha256()
    received = 0
    while received < size:
        chunk = await within_timeout(recv.read(min(CHUNK_SIZE, size - received)))
        if not chunk:
            raise TransferError("the sender stopped partway through a file")
        digest.update(chunk)
        _ = out.write(chunk)
        received += len(chunk)
        on_progress(index, received)
    return digest.hexdigest()

# Transfer protocol

This is how two PunchDrop apps send files to each other. Every app (desktop now, mobile later) has to follow it exactly. The Python version is in src/punchdrop/transfer.py.

## Connection

Devices connect with Iroh using the ALPN "punchdrop/2". Iroh encrypts everything and checks both devices' keys, so the protocol does not deal with encryption.

Each batch of files, and each connection request, uses its own bi-directional stream on that connection. The side that starts it opens the stream, and the first message says which one it is.

## Messages

A message is a 4-byte big-endian length, then that many bytes of UTF-8 JSON. Every message has a "type" field. Ignore fields you don't know, so newer versions can add fields without breaking older ones. Messages can't be bigger than 1 MB.

## Connection requests

Two devices can send each other files only after both have said they trust each other.

1. When the user adds a device, or accepts its request, the app sends it a trust message.
2. The other device saves it and replies ok. If it already trusts the sender, they are now connected both ways. If not, it shows the user a request with Accept and Block.
3. If the device can't be reached, the app keeps the request and tries again when the device comes online.

trust: version is 1. name is the sending device's name (at most 64 characters, with invisible characters like right-to-left marks removed) and kind is "phone", "laptop", "desktop" or "unknown". The ID comes from the connection itself, so it is not in the message.

A device that is blocked gets no reply. Its connections are closed straight away, and it can't tell it was blocked. Keep at most 50 requests waiting; a new one replaces the oldest, so made-up devices can't fill the database or push out real requests. A repeated request from the same device updates it without telling the user again.

Devices we don't know get one stream at a time, and at most 20 of them can be connected at once. Saved devices are always let in. A request from a blocked device is dropped, and a trust message only updates a saved device, so it can never undo a block or a removal.

## Sending files

1. The sender sends an offer listing the files.
2. The receiver replies accept or reject. If it rejects, stop here.
3. For each file, the sender sends the file's bytes, then a done message with its hash.
4. The receiver checks the hash and replies ok.
5. After the last file, the sender closes the stream.

offer: version is 1. files lists every file in the batch with its name and size in bytes.

accept: start_at has one number per file, saying which byte to start from. It is always 0 for now. It is there so resuming can be added later without a new version.

reject: the receiver said no. reason is a short string like "declined".

After accept, the sender sends each file's bytes from start_at to the end, with nothing in between, then a done message with the SHA-256 of the whole file as lowercase hex. The receiver checks the hash and replies ok, then the sender moves to the next file.

If either side hits a problem (wrong hash, disk full, bad message, the user quits), it resets the stream. The other side treats that as a failed transfer.

## Rules for the receiver

If the other device sends or reads nothing for 30 seconds, give up on the stream. The one exception is the reply to an offer: the sender waits up to 90 seconds for it, because the other user may need to answer.

Accept straight away from trusted devices that have auto-accept turned on. For other trusted devices, ask the user, and reject if they decline or don't answer within 60 seconds. Reject everyone else without asking.

Use only the last part of a file name. Drop any folders, replace the characters < > : " | ? * and control characters with _, remove invisible characters, and use "file" if nothing is left. Put _ in front of names Windows saves as devices (CON, PRN, AUX, NUL, COM1–9, LPT1–9, with any extension).

Never overwrite an existing file.

Write to name.part while receiving. Rename it only after the hash matches. Delete it if anything goes wrong.

Reject offers with more than 10,000 files, or any file over 100 GB.

## Not done yet

Resuming a transfer that was cut off.
Sending folders.
Picking a free name like "photo (1).jpg" instead of failing when the file exists.

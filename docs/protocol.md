# Transfer protocol

This is how two PunchDrop apps send files to each other. Every app (desktop now, mobile later) has to follow it exactly. The Python version is in src/punchdrop/transfer.py.

## Connection

Devices connect with Iroh using the ALPN "punchdrop/1". Iroh encrypts everything and checks both devices' keys, so the protocol does not deal with encryption.

Each batch of files uses its own bi-directional stream on that connection. The sender opens it.

## Messages

A message is a 4-byte big-endian length, then that many bytes of UTF-8 JSON. Every message has a "type" field. Ignore fields you don't know, so newer versions can add fields without breaking older ones. Messages can't be bigger than 1 MB.

## Flow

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

Only accept from saved contacts that have auto-accept turned on. Reject everyone else.

Use only the last part of a file name. Drop any folders, replace the characters < > : " | ? * and control characters with _, and use "file" if nothing is left.

Never overwrite an existing file.

Write to name.part while receiving. Rename it only after the hash matches. Delete it if anything goes wrong.

Reject offers with more than 10,000 files, or any file over 100 GB.

## Not done yet

Asking the user to accept or decline, instead of rejecting.
Resuming a transfer that was cut off.
Sending folders.
Picking a free name like "photo (1).jpg" instead of failing when the file exists.

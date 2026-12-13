#!/usr/bin/env python3
"""DMX stream for the Zelt-Licht Live page.

QLC+ sends universe 1 as Art-Net to 127.0.0.1 (about 44 frames per second, independent of the
QLC+ user interface). This service receives those frames and pushes them to every connected
browser over a web socket on port 8081 (binary message = 512 channel values).
It also follows the bass-pump log (~/QLC+/bass-pump.log) and sends new lines as text messages
("LOG\n" + lines); a new browser first gets the last LOG_HISTORY lines.
"""
import asyncio
import collections
import os
import socket
import time

import websockets

ARTNET_ADDR = ("127.0.0.1", 6454)
WS_PORT = 8081
UNIVERSE = 0

LOG_FILE = os.path.expanduser("~/QLC+/bass-pump.log")
LOG_HISTORY = 40

latest = bytes(512)
clients = set()
log_lines = collections.deque(maxlen=LOG_HISTORY)


class ArtNet(asyncio.DatagramProtocol):
    def datagram_received(self, data, addr):
        global latest
        # ArtDMX: "Art-Net\0", opcode 0x5000 (little endian), ..., universe (LE) at 14, length (BE) at 16
        if len(data) < 18 or data[:8] != b"Art-Net\x00" or data[8:10] != b"\x00\x50":
            return
        if int.from_bytes(data[14:16], "little") != UNIVERSE:
            return
        length = int.from_bytes(data[16:18], "big")
        frame = data[18:18 + length]
        latest = frame + bytes(512 - len(frame))


async def handler(ws, *_):
    clients.add(ws)
    try:
        if log_lines:
            await ws.send("LOG\n" + "\n".join(log_lines))
        await ws.wait_closed()
    finally:
        clients.discard(ws)


async def pump():
    sent = None
    while True:
        await asyncio.sleep(1 / 50)
        if clients and latest is not sent:
            sent = latest
            websockets.broadcast(clients, sent)


async def follow_log():
    """tail -F: new lines of the log file; copes with the file being moved away (rotation) or recreated."""
    inode, pos, rest = None, 0, ""
    while True:
        try:
            st = os.stat(LOG_FILE)
            if st.st_ino != inode or st.st_size < pos:
                # first start: only the end of the file; after a rotation: the new file from the start
                inode, pos, rest = st.st_ino, (max(0, st.st_size - 8000) if inode is None else 0), ""
            if st.st_size > pos:
                with open(LOG_FILE, "rb") as fh:
                    fh.seek(pos)
                    data = fh.read(st.st_size - pos)
                pos += len(data)
                lines = (rest + data.decode("utf-8", "replace")).split("\n")
                rest = lines.pop()
                lines = [ln for ln in lines if ln.strip()]
                if lines:
                    log_lines.extend(lines)
                    if clients:
                        websockets.broadcast(clients, "LOG\n" + "\n".join(lines))
        except FileNotFoundError:
            pass
        await asyncio.sleep(0.5)


async def main():
    loop = asyncio.get_running_loop()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(ARTNET_ADDR)
    await loop.create_datagram_endpoint(ArtNet, sock=sock)
    async with websockets.serve(handler, "0.0.0.0", WS_PORT, compression=None):
        print(time.strftime("%H:%M:%S"), f"listening for Art-Net on {ARTNET_ADDR}, web socket on :{WS_PORT}", flush=True)
        asyncio.get_running_loop().create_task(follow_log())
        await pump()


if __name__ == "__main__":
    asyncio.run(main())

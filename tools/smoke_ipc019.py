"""Optional offline end-to-end video test. Requires FFmpeg, aiohttp and cryptography.

Uses a local UDP peer with synthetic credentials and camera images. No account,
camera, Home Assistant installation, cloud requests or third-party services.
"""

import asyncio
import json
from pathlib import Path
import socket
import struct
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "custom_components/xiaomi_camera_native"), str(ROOT / "tests")]
from protocol import crypto, tutk
from protocol.cloud import CameraDevice, XiaomiCloud
from protocol.session import CameraSession, StreamOptions, LoopbackServer
from protocol.snapshot import async_get_snapshot
from test_ipc019_transport import HOST, MODEL, Ipc019TransportTest


def generate_frame():
    return subprocess.check_output([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
        "color=c=red:s=1280x720:r=20", "-frames:v", "1", "-pix_fmt", "yuv420p",
        "-c:v", "libx265", "-x265-params", "pools=none:frame-threads=1:log-level=error:keyint=1",
        "-preset", "ultrafast", "-tune", "zerolatency", "-f", "hevc", "pipe:1",
    ])


async def exercise(frame):
    peer = Ipc019TransportTest()
    peer.tutk = tutk
    peer.provision = SimpleNamespace(uid="synthetic", signature="synthetic")
    device_public, device_private = crypto.generate_keypair()

    async def cloud_request(path, data):
        assert path == "/v2/device/miss_get_vendor"
        peer.provision.public = bytes.fromhex(data["app_pubkey"])
        peer.key = crypto.shared_key(peer.provision.public, device_private)
        return {
            "vendor": {"vendor": 1, "vendor_params": {"p2p_id": peer.provision.uid}},
            "public_key": device_public.hex(), "sign": peer.provision.signature,
        }

    async def camera():
        await peer.login()
        command = await peer.control(0x1001)
        payload = crypto.decode_media(peer.key, command[32:])
        assert payload[:4] == struct.pack(">I", 0x102)
        assert json.loads(payload[4:]) == {"videoquality": 2, "enableaudio": 0}
        await peer.acknowledge(command)
        seq = 0
        for n in range(250):
            packet = crypto.encode_media(peer.key, frame)
            packet += struct.pack("<IIIIQ8x", len(packet), 5, n, 1, 100000 + n * 50)
            chunks = [packet[i:i + 1024] for i in range(0, len(packet), 1024)]
            for index, chunk in enumerate(chunks):
                cmd = bytearray(28)
                cmd[:4] = bytes((5, int(index == len(chunks) - 1), 11, 0))
                cmd[8] = 5
                struct.pack_into("<HHHH", cmd, 10, seq, len(chunks), index, len(chunk))
                cmd[24] = 1
                await peer.send(peer.header + cmd + chunk)
                seq += 1
            await asyncio.sleep(.04)
        raise TimeoutError("No snapshot within the stream window")

    cloud = XiaomiCloud(None, "de")
    cloud.request = cloud_request
    device = CameraDevice("test", "Synthetic", MODEL, HOST)
    session = CameraSession(cloud, device, StreamOptions())
    assert session.supports_pan_tilt and not session.pan_tilt_experimental
    assert not session.pan_tilt_ready
    server = LoopbackServer({"test": session})
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as peer.sock:
        peer.sock.setblocking(False)
        peer.sock.bind((HOST, 0))
        with patch.object(tutk, "_P2P_PORT", peer.sock.getsockname()[1]):
            await server.start()
            try:
                async with asyncio.timeout(16), asyncio.TaskGroup() as tasks:
                    stream = tasks.create_task(camera())
                    jpeg = await async_get_snapshot("ffmpeg", server.source("test"), timeout=12)
                    assert jpeg and jpeg.startswith(b"\xff\xd8") and jpeg.endswith(b"\xff\xd9")
                    assert session.codec == "H.265" and session.pan_tilt_ready
                    assert session.miss_tutk_stage == "receiving_video" and session.frames > 0
                    assert not session.reconnects and not session.last_error
                    for op, direction in enumerate(("left", "right", "up", "down"), 1):
                        await session.pan_tilt(direction)
                        motor = await peer.control(0x1001)
                        data = crypto.decode_media(peer.key, motor[32:])
                        assert data[:4] == struct.pack(">I", 0x112)
                        assert json.loads(data[4:]) == {"operation": op}
                    print(f"PASS {session.protocol}, {session.frames} frames, H.265 to H.264, "
                          f"{len(jpeg)}-byte JPEG, 4 distinct motor commands, no reconnects")
                    stream.cancel()
            finally:
                await server.close()
            assert not session.pan_tilt_ready and session.miss_tutk_stage == "idle"


if __name__ == "__main__":
    asyncio.run(exercise(generate_frame()))

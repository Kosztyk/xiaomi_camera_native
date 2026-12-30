"""Offline MISS/TUTK 25 interoperability test with a loopback camera peer."""
from __future__ import annotations

import asyncio
import importlib
import json
import socket
import struct
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

PROTOCOL = Path(__file__).resolve().parents[1] / "custom_components/xiaomi_camera_native/protocol"
HOST = "127.0.0.1"
MODEL = "chuangmi.camera.ipc019"
KEY = b"k" * 32
# Stand in for the media cipher, including its 8-byte nonce, on both ends.
MARKER = b"test-enc"


class Ipc019TransportTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Isolate these imports from HA and the legacy ipc020 module stubs.
        package = ModuleType("_ipc019_protocol")
        package.__path__ = [str(PROTOCOL)]
        self.crypto = SimpleNamespace(
            shared_key=Mock(return_value=KEY),
            encode_media=Mock(side_effect=self.encode),
            decode_media=Mock(side_effect=self.decode),
        )
        self.enterContext(patch.dict(sys.modules, {
            package.__name__: package,
            package.__name__ + ".cloud": SimpleNamespace(
                Provisioning=SimpleNamespace, LegacyProvisioning=type("LegacyProvisioning", (), {})
            ),
            package.__name__ + ".crypto": self.crypto,
        }))
        self.miss = importlib.import_module(package.__name__ + ".miss")
        self.tutk = importlib.import_module(package.__name__ + ".tutk")
        self.provision = SimpleNamespace(
            vendor="tutk", uid="test-camera-uid", signature="test-signature",
            public=b"p" * 32, private=b"s" * 32, device_public=b"d" * 32,
        )
        self.sock = self.enterContext(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
        self.sock.setblocking(False)
        self.sock.bind((HOST, 0))
        self.enterContext(patch.object(self.tutk, "_P2P_PORT", self.sock.getsockname()[1]))

    def encode(self, key, payload):
        self.assertEqual(key, KEY)
        return MARKER + payload

    def decode(self, key, payload):
        self.assertEqual(key, KEY)
        self.assertTrue(payload.startswith(MARKER))
        return payload[len(MARKER):]

    async def receive(self):
        data, address = await asyncio.get_running_loop().sock_recvfrom(self.sock, 2048)
        self.assertEqual(address[0], HOST)
        self.peer = address
        packet = self.tutk.decode_packet(data)
        self.assertEqual(struct.unpack_from("<H", packet, 4)[0], len(packet) - 16)
        return packet

    async def send(self, packet):
        struct.pack_into("<H", packet, 4, len(packet) - 16)
        await asyncio.get_running_loop().sock_sendto(
            self.sock, self.tutk.encode_packet(bytes(packet)), self.peer
        )

    async def handshake(self):
        discovery = await self.receive()
        self.assertEqual(discovery[:4], b"\x04\x02\x19\x02")
        self.assertEqual(discovery[8:11], b"\x01\x06\x21")
        self.assertEqual(discovery[16:52].rstrip(b"\0"), self.provision.uid.encode())
        self.assertEqual(discovery[64], 1)
        reply = bytearray(200)
        reply[:68] = discovery
        reply[8:12] = b"\x02\x06\x12\x00"
        reply[-16:-12] = b"\x04\x00\x03\x03"
        await self.send(reply)
        confirm = await self.receive()
        self.assertEqual(confirm[16:64], discovery[16:64])
        self.assertEqual(confirm[64], 2)

        for variant in (0x00, 0x20):
            start = await self.receive()
            self.assertEqual(len(start), 598)
            self.assertEqual(start[28:32], bytes((0, variant, 11, 0)))
            self.assertEqual(start[52:309].rstrip(b"\0"), b"Miss")
            self.assertEqual(start[309:566].rstrip(b"\0"), b"client")
        self.header = bytearray(start[:28])
        self.header[8:11] = b"\x08\x04\x12"
        ack = bytearray(64)
        ack[:4] = b"\x00\x21\x0b\x00"
        ack[16] = 36
        ack[20:24] = start[48:52]
        await self.send(self.header + ack)

    async def control(self, expected):
        # TUTK 25 puts the little-endian IOCtrl after a 28-byte command header.
        while True:
            packet = await self.receive()
            self.assertEqual(packet[14], 0)
            cmd = packet[28:]
            if cmd[0] != 9:  # Skip the client's TUTK counter reports.
                break
        self.assertEqual(cmd[:4], b"\x00\x70\x0b\x00")
        self.assertEqual(struct.unpack_from("<H", cmd, 16)[0], len(packet) - 52)
        self.assertEqual(struct.unpack_from("<I", cmd, 28)[0], expected)
        return cmd

    async def acknowledge(self, cmd):
        counters = bytearray(24)
        counters[:4] = b"\x09\x00\x0b\x00"
        counters[12:14] = cmd[4:6]
        await self.send(self.header + counters)

    async def login(self, *, reject=False):
        await self.handshake()
        request = await self.control(0x100)
        self.assertEqual(json.loads(request[32:]), {
            "public_key": self.provision.public.hex(),
            "sign": self.provision.signature,
            "uuid": "",
            "support_encrypt": 0,
        })
        await self.acknowledge(request)
        result = b'{"result":"error","info":"sensitive"}' if reject else b'{"result":"success"}'
        reply = bytearray(request[:28]) + struct.pack("<I", 0x101) + result
        struct.pack_into("<H", reply, 16, len(reply) - 24)
        await self.send(self.header + reply)

    async def send_video(self, video):
        # In TUTK 25 the MISS header trails the encrypted frame. Exercise
        # reordering and the final chunk index 0x20 used by the camera.
        data = MARKER + video
        frame = data + struct.pack("<IIIIQ8x", len(data), 5, 7, 1, 123456)
        for index, chunk in ((1, frame[1024:]), (0, frame[:1024])):
            cmd = bytearray(28)
            cmd[:4] = bytes((5, index, 11, 0))
            cmd[8] = 5
            struct.pack_into("<HHHH", cmd, 10, index, 2, 0x20 if index else 0, len(chunk))
            cmd[24] = 1
            await self.send(self.header + cmd + chunk)

    async def test_unsolicited_replies_and_pre_auth_media_are_discarded(self):
        conn = self.tutk.MissTutkConnection(HOST, None, None)
        conn._stage("miss_authentication")
        conn._put_frame(bytes(32), b"untrusted")
        conn._receive_application_reply(struct.pack("<I", 0x1001) + b"untrusted")
        self.assertTrue(conn._responses.empty())
        self.assertTrue(conn._media.empty())
        self.assertFalse(conn._cmd_ack.is_set())
        success = struct.pack("<I", 0x101) + b'{"result":"success"}'
        conn._receive_application_reply(success + b"\0\0")
        self.assertTrue(conn._cmd_ack.is_set())
        self.assertEqual(conn._responses.get_nowait(), success)
        conn._stage("receiving_video")
        conn._receive_application_reply(success)
        self.assertTrue(conn._responses.empty())
        await conn.close()

    async def test_no_external_or_multicast_tutk_dial(self):
        with patch.object(self.tutk.socket, "socket") as opened:
            for host in ("239.1.1.1", "255.255.255.255", "0.0.0.0", "8.8.8.8", "host.invalid"):
                with self.assertRaises(self.miss.ProtocolError):
                    await self.tutk.MissTutkConnection.dial(host, self.provision.uid)
            opened.assert_not_called()

    async def test_no_legacy_commands_or_control_only_tutk_session(self):
        conn = self.tutk.MissTutkConnection(HOST, None, None)
        with self.assertRaises(self.miss.ProtocolError):
            await conn.start_media()
        with self.assertRaises(self.miss.ProtocolError):
            await conn.pan_tilt("left")
        await conn.close()
        for opts in ({"model": MODEL, "start_video": False}, {"model": MODEL, "channel": 1},
                     {"model": "chuangmi.camera.ipc020"}):
            with self.assertRaises(self.miss.ProtocolError):
                await self.miss.MissClient.connect(HOST, self.provision, **opts)

    async def test_rejected_miss_login_does_not_start_video(self):
        before = asyncio.all_tasks()
        async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
            tasks.create_task(self.login(reject=True))
            with self.assertRaises(self.miss.ProtocolError) as error:
                await self.miss.MissClient.connect(HOST, self.provision, model=MODEL)
            self.assertNotIn("sensitive", str(error.exception))
            self.crypto.encode_media.assert_not_called()
        self.assertFalse(asyncio.all_tasks() - before, "Session tasks leaked on auth failure")

    async def test_signed_login_video_and_one_unacknowledged_motor_step(self):
        before = asyncio.all_tasks()
        statuses = []
        async with asyncio.timeout(5), asyncio.TaskGroup() as tasks:
            connecting = tasks.create_task(self.miss.MissClient.connect(
                HOST, self.provision, model=MODEL, on_tutk_status=lambda s: statuses.append(s.sdk)
            ))
            await self.login()
            start = await self.control(0x1001)
            self.assertEqual(start[32:44], MARKER + struct.pack(">I", 0x102))
            self.assertEqual(json.loads(start[44:]), {"videoquality": 2, "enableaudio": 0})
            await self.acknowledge(start)

            client = await connecting
            try:
                self.assertEqual(client.connection.protocol, "tutk+udp")
                self.assertIn("TUTK/25", statuses)
                self.assertFalse(client.connection.video_ready)
                with self.assertRaises(self.miss.ProtocolError):
                    await client.pan_tilt("left")
                self.crypto.shared_key.assert_called_with(
                    self.provision.device_public, self.provision.private
                )
                video = b"\0\0\0\1\x40\x01" + b"v" * 1300
                await self.send_video(video)
                self.assertEqual(
                    await client.read_video(timeout=1),
                    self.miss.VideoPacket(5, 7, 1, 123456, video),
                )
                self.crypto.decode_media.assert_called_once_with(KEY, MARKER + video)
                self.assertTrue(client.connection.video_ready)

                # No motor ACK. A write must complete without replaying the step.
                await client.pan_tilt("right")
                motor = await self.control(0x1001)
                self.assertEqual(motor[32:44], MARKER + struct.pack(">I", 0x112))
                self.assertEqual(json.loads(motor[44:]), {"operation": 2})
                with self.assertRaises(TimeoutError):
                    await asyncio.wait_for(self.control(0x1001), 0.1)
            finally:
                await client.close()
            self.assertFalse(client.connection.video_ready)
            self.assertFalse(client.connection.connected)
        self.assertFalse(asyncio.all_tasks() - before, "Session tasks leaked after close")

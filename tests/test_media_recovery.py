"""Regression tests for snapshot limits, stream recovery, and encoder cleanup."""

import asyncio
from contextlib import suppress
import importlib
import json
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from test_ip029a import C700, IPC013D, MI_360_1080P, PTZ_SE_PLUS, _policy, load_stream_options
from test_ipc020_horizontal_only import isolated_code
from test_ipc020_tutk_transport import load_protocol


def protocol_module(name):
    load_protocol()
    return importlib.import_module("custom_components.xiaomi_camera_native.protocol." + name)


class MissControlTests(unittest.IsolatedAsyncioTestCase):
    async def test_mi_360_1080p_uses_live_or_control_only_connection(self):
        await self._check_pan_tilt(MI_360_1080P)

    async def test_se_plus_uses_live_or_control_only_connection(self):
        await self._check_pan_tilt(PTZ_SE_PLUS)

    async def test_c700_uses_live_or_control_only_connection(self):
        await self._check_pan_tilt(C700)

    async def test_ipc013d_uses_live_or_control_only_connection(self):
        await self._check_pan_tilt(IPC013D)

    async def _check_pan_tilt(self, model):
        policy = _policy()
        session_type = isolated_code(
            "protocol/session.py", "CameraSession",
            ("__init__", "_uses_legacy_tutk", "supported_pan_tilt_directions", "pan_tilt"),
            {**policy, "asyncio": asyncio, "H264StartupCache": Mock, "ENCODER_QUEUE_SIZE": 1,
             "PAN_TILT_TIMEOUT": 5, "PAN_TILT_SETTLE_TIME": 0},
        )
        client_type = isolated_code(
            "protocol/miss.py", "MissClient", ("__init__", "pan_tilt"),
            {**policy, "struct": struct, "json": json, "encode_media": lambda key, data: data},
        )
        device = SimpleNamespace(did="fixture", model=model, host="192.0.2.1")
        options = load_stream_options().from_profile({}, model=device.model)
        self.assertEqual((options.quality, options.transport), ("hd", "auto"))
        for live in (True, False):
            for operation, direction in enumerate(("left", "right", "up", "down"), 1):
                with self.subTest(live=live, direction=direction):
                    session = session_type(None, device, options)
                    conn = SimpleNamespace(write_command=AsyncMock())
                    client = client_type(conn, bytes(32))
                    client.close = AsyncMock()
                    if live:
                        session.status = "streaming"
                        session._client = client
                    session._connect_client = AsyncMock(return_value=client)
                    await session.pan_tilt(direction)
                    conn.write_command.assert_awaited_once()
                    channel, payload = conn.write_command.await_args.args
                    self.assertEqual((channel, payload[:4]), (0x1001, struct.pack(">I", 0x112)))
                    self.assertEqual(json.loads(payload[4:]), {"operation": operation})
                    if live:
                        session._connect_client.assert_not_awaited()
                        client.close.assert_not_awaited()
                    else:
                        session._connect_client.assert_awaited_once_with(start_video=False)
                        client.close.assert_awaited_once()


class MissQualityTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_media_requests_the_effective_camera_quality(self):
        # Inspect the command just before encryption, without a network connection.
        client_type = isolated_code(
            "protocol/miss.py", "MissClient", ("__init__", "start_media"),
            {"struct": struct, "json": json, "encode_media": lambda key, data: data},
        )
        for model, choice, expected in (
            ("xiaomi.camera.c01a01", "auto", 0),
            ("xiaomi.camera.c01a01", "hd", 3),
            ("xiaomi.camera.c01a01", "sd", 1),
            ("xiaomi.camera.c01a01", "2", 2),
            ("xiaomi.camera.c01a01", "3", 3),
            ("mxiang.camera.c301", "auto", 0),
            ("mxiang.camera.c301", "hd", 2),
            (MI_360_1080P, "hd", 2),
            (PTZ_SE_PLUS, "hd", 2),
            ("chuangmi.camera.046c04", "hd", 3),
            ("chuangmi.camera.72ac1", "hd", 3),
            ("chuangmi.camera.079ae2", "hd", 2),
            (C700, "hd", 2),
            (IPC013D, "hd", 2),
            ("mxiang.camera.mod13", "hd", 2),
        ):
            with self.subTest(model=model, choice=choice):
                conn = SimpleNamespace(write_command=AsyncMock())
                await client_type(conn, bytes(32)).start_media(model, choice)
                conn.write_command.assert_awaited_once()
                channel, payload = conn.write_command.await_args.args
                self.assertEqual((channel, payload[:4]), (0x1001, struct.pack(">I", 0x102)))
                self.assertEqual(json.loads(payload[4:])["videoquality"], expected)

    async def test_start_media_supports_dual_lens_channel_payload(self):
        class DummyProtocolError(Exception):
            pass

        client_type = isolated_code(
            "protocol/miss.py", "MissClient", ("__init__", "start_media"),
            {
                "struct": struct,
                "json": json,
                "encode_media": lambda key, data: data,
                "ProtocolError": DummyProtocolError,
            },
        )
        for ch, choice, expected_body in (
            (0, "hd", {"videoquality": 2, "enableaudio": 0}),
            (1, "hd", {"videoquality": -1, "videoquality2": 2, "enableaudio": 0}),
            (1, "auto", {"videoquality": -1, "videoquality2": 0, "enableaudio": 0}),
            (1, "3", {"videoquality": -1, "videoquality2": 3, "enableaudio": 0}),
        ):
            with self.subTest(channel=ch, choice=choice):
                conn = SimpleNamespace(write_command=AsyncMock())
                await client_type(conn, bytes(32)).start_media(
                    "chuangmi.camera.075ae1", choice, channel=ch
                )
                conn.write_command.assert_awaited_once()
                cmd, payload = conn.write_command.await_args.args
                self.assertEqual((cmd, payload[:4]), (0x1001, struct.pack(">I", 0x102)))
                self.assertEqual(json.loads(payload[4:]), expected_body)
        conn = SimpleNamespace(write_command=AsyncMock())
        with self.assertRaises(DummyProtocolError):
            await client_type(conn, bytes(32)).start_media(
                "chuangmi.camera.075ae1", "hd", channel=2
            )
        conn.write_command.assert_not_awaited()


class SnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def test_oversized_invalid_and_partial_size_requests(self):
        snapshot = protocol_module("snapshot")
        spawn = AsyncMock()
        with patch.object(asyncio, "create_subprocess_exec", spawn):
            for width, height in (
                (16000, 16000), (4096, 4096), (4097, None),
                (None, 4097), (400, -1), (True, 480),
            ):
                with self.subTest(width=width, height=height):
                    self.assertIsNone(
                        await snapshot.async_get_snapshot("ffmpeg", "fixture", width=width, height=height)
                    )
        spawn.assert_not_awaited()

    async def test_4k_and_default_snapshots_keep_their_existing_behavior(self):
        snapshot = protocol_module("snapshot")
        jpeg = b"\xff\xd8data\xff\xd9"
        process = SimpleNamespace(
            returncode=0, communicate=AsyncMock(return_value=(jpeg, b"")), wait=AsyncMock(return_value=0)
        )
        with patch.object(asyncio, "create_subprocess_exec", AsyncMock(return_value=process)) as spawn:
            self.assertEqual(
                await snapshot.async_get_snapshot("ffmpeg", "fixture", width=4096, height=2160), jpeg
            )
            args = spawn.await_args.args
            self.assertEqual(args[args.index("-s") + 1], "4096x2160")
            self.assertEqual(await snapshot.async_get_snapshot("ffmpeg", "fixture", width=0), jpeg)
            self.assertNotIn("-s", spawn.await_args.args)


class MuxerTests(unittest.TestCase):
    def test_reconnect_accepts_a_different_codec_with_new_parameter_sets(self):
        media = protocol_module("media")
        muxer = media.MpegTsMuxer()
        for codec, nal_headers in (
            (4, (b"\x67sps", b"\x68pps", b"\x65idr")),
            (5, (b"\x40vps", b"\x42sps", b"\x44pps", b"\x26idr")),
        ):
            payload = b"".join(media.START + part for part in nal_headers)
            result = muxer.feed(media.VideoPacket(codec, 1, 0, 1000, payload))
            self.assertTrue(result.keyframe)
            self.assertEqual(muxer.codec, codec)
            muxer.restart()

    def test_mpeg_ts_packets_reassemble_the_original_pes(self):
        media = protocol_module("media")
        muxer = media.MpegTsMuxer()
        payload = bytes(range(256)) * 1024
        pts = 123456
        stream = muxer._packetize(payload, pts, True)
        self.assertEqual(len(stream) % 188, 0)
        fragments = []
        for index in range(0, len(stream), 188):
            packet = stream[index : index + 188]
            self.assertEqual(packet[0], 0x47)
            offset = 5 + packet[4] if packet[3] & 0x20 else 4
            fragments.append(packet[offset:])
        self.assertEqual(
            b"".join(fragments),
            b"\x00\x00\x01\xe0\x00\x00\x80\x80\x05" + media.encode_pts(pts) + payload,
        )


class MediaQueueTests(unittest.IsolatedAsyncioTestCase):
    async def test_cs2_byte_budget_is_released_when_consumer_reads(self):
        cs2 = protocol_module("cs2")
        with patch.object(cs2, "MAX_CHANNEL_BYTES", 8):
            channel = cs2.DataChannel()
        frame = struct.pack(">I", 6) + b"sample"
        channel.feed(frame)
        with self.assertRaisesRegex(cs2.TransportError, "keep up"):
            channel.feed(frame)
        self.assertEqual(await channel.queue.get(), b"sample")
        channel.feed(frame)
        channel.close()
        self.assertIsNone(await channel.queue.get())
        channel.feed(frame)
        self.assertEqual(await channel.queue.get(), b"sample")

    async def test_tutk_byte_budget_counts_dropped_frames_and_resumes(self):
        tutk = load_protocol()
        with patch.object(tutk, "_MAX_MEDIA_QUEUE_BYTES", 8):
            client = tutk.TutkClient("127.0.0.1", SimpleNamespace(auth_mode="password"), None)
        client._put_frame(b"h", b"sample")
        client._put_frame(b"h", b"second")
        self.assertEqual(client.status.dropped_packets, 1)
        self.assertEqual(await client._media.get(), (b"h", b"sample"))
        client._put_frame(b"h", b"third")
        self.assertEqual(await client._media.get(), (b"h", b"third"))


class TutkReorderTests(unittest.IsolatedAsyncioTestCase):
    @staticmethod
    def packet(seq, chunk=0, chunks=1, last=True):
        command = bytearray(28)
        command[0] = 3
        command[1] = int(last)
        struct.pack_into("<HHH", command, 10, seq, chunks, chunk)
        return bytes(command) + bytes(12) + b"\x4e" + bytes(31)

    def make_client(self):
        tutk = load_protocol()
        client = tutk.TutkClient("127.0.0.1", SimpleNamespace(auth_mode="password"), None)
        client._version = 25
        client._ack_counters = AsyncMock()
        return client

    async def test_gap_recovers_across_wrap_and_drops_orphaned_fragment(self):
        client = self.make_client()
        client._reorder_seq = 65534
        await client._handle_v25_chunk(self.packet(65534, chunks=3, last=False))
        await client._handle_v25_chunk(self.packet(0, chunk=2, chunks=3))
        for seq in range(1, 8):
            await client._handle_v25_chunk(self.packet(seq))
        await client._handle_v25_chunk(self.packet(65535, chunk=1, chunks=3, last=False))
        self.assertEqual(client._media.qsize(), 7)
        self.assertEqual(client._ack_counters.await_count, 7)
        self.assertEqual(client._reorder_seq, 8)
        self.assertEqual(client._reorder, {})
        self.assertGreaterEqual(client.status.dropped_packets, 1)

    async def test_short_reordering_and_duplicate_packets(self):
        client = self.make_client()
        await client._handle_v25_chunk(self.packet(1))
        await client._handle_v25_chunk(self.packet(1))
        self.assertEqual(client._media.qsize(), 0)
        await client._handle_v25_chunk(self.packet(0))
        await client._handle_v25_chunk(self.packet(1))
        self.assertEqual(client._media.qsize(), 2)
        self.assertEqual(client.status.dropped_packets, 0)


class EncoderCleanupTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_stopper_reaps_once_and_propagates_cancellation(self):
        session_type = isolated_code(
            "protocol/session.py", "CameraSession",
            ("_stop_encoder", "_reap_encoder"),
            {"asyncio": asyncio, "suppress": suppress},
        )
        session = session_type()
        waiting = asyncio.Event()
        can_exit = asyncio.Event()
        process = SimpleNamespace(returncode=None, stdin=SimpleNamespace(close=Mock()), terminate=Mock())

        async def wait_for_exit():
            waiting.set()
            await can_exit.wait()
            process.returncode = -15

        process.wait = AsyncMock(side_effect=wait_for_exit)
        reader = asyncio.create_task(asyncio.Event().wait())
        session._encoder = process
        session._encoder_tasks = [reader]
        session._encoder_stop_task = None
        first = asyncio.create_task(session._stop_encoder())
        try:
            await asyncio.wait_for(waiting.wait(), 1)
            self.assertIs(session._encoder, process)
            self.assertFalse(reader.done())
            second = asyncio.create_task(session._stop_encoder())
            first.cancel()
            await asyncio.sleep(0)
            first.cancel()
            self.assertFalse(first.done())
        finally:
            can_exit.set()
        with self.assertRaises(asyncio.CancelledError):
            await first
        await second
        process.terminate.assert_called_once()
        process.wait.assert_awaited_once()
        self.assertIsNone(session._encoder)
        self.assertIsNone(session._encoder_stop_task)
        self.assertTrue(reader.done())

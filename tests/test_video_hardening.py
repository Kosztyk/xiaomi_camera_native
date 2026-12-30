"""Offline regression tests for blocked loopback viewers and cancelled teardown."""

import asyncio
from contextlib import asynccontextmanager, suppress
import secrets
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

from aiohttp import web

from test_ipc020_horizontal_only import isolated_code
from test_media_recovery import protocol_module


class VideoHardeningTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancel_during_cs2_goodbye_releases_reader_and_socket(self):
        cs2 = protocol_module("cs2")
        conn = cs2.CS2Connection()
        conn._writer = Mock(wait_closed=AsyncMock())
        conn._tasks = [asyncio.create_task(asyncio.Event().wait())]
        started = asyncio.Event()

        async def stall(_packet):
            started.set()
            await asyncio.Event().wait()

        conn._send = stall
        reader = asyncio.create_task(conn.read_channel(2))
        closing = asyncio.create_task(conn.close())
        await asyncio.wait_for(started.wait(), 1)
        closing.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await closing
        conn._writer.close.assert_called_once()
        self.assertTrue(conn._tasks[0].done())
        with self.assertRaises(cs2.TransportError):
            await asyncio.wait_for(reader, 1)

    async def test_cancel_during_worker_join_still_releases_both_transports(self):
        for protocol, cls in (("miss", "MissClient"), ("tutk", "TutkClient")):
            with self.subTest(protocol=protocol):
                joining = asyncio.Event()
                loop = SimpleNamespace(QueueFull=asyncio.QueueFull)

                async def join(*args, **kwargs):
                    joining.set()
                    await asyncio.Event().wait()

                loop.gather = join
                client = isolated_code("protocol/" + protocol + ".py", cls, ("close",),
                                       {"asyncio": loop, "suppress": suppress})()
                sock = Mock()
                client._sock = sock
                client._commands_task = client._read_task = Mock()
                client._media = asyncio.Queue()
                client._responses = asyncio.Queue()
                client.connection = SimpleNamespace(close=AsyncMock())
                closing = asyncio.create_task(client.close())
                await asyncio.wait_for(joining.wait(), 1)
                closing.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await closing
                if protocol == "miss":
                    client.connection.close.assert_awaited_once()
                else:
                    sock.close.assert_called_once()
                    self.assertIsNone(client._media.get_nowait())

    async def test_invalid_unicode_loopback_token_returns_not_found(self):
        server = isolated_code("protocol/session.py", "LoopbackServer", ("_stream",),
                               {"web": web, "secrets": secrets})()
        server._token = "private"
        with self.assertRaises(web.HTTPNotFound):
            await server._stream(SimpleNamespace(match_info={"token": "é"}))

    async def test_blocked_first_write_releases_viewer(self):
        released = asyncio.Event()

        @asynccontextmanager
        async def subscribe():
            queue = asyncio.Queue()
            queue.put_nowait(b"cached video")
            try:
                yield queue
            finally:
                released.set()

        async def stall(_data):
            await asyncio.Event().wait()

        response = SimpleNamespace(prepare=AsyncMock(), write=stall)
        http = SimpleNamespace(StreamResponse=lambda **kwargs: response)
        loop = SimpleNamespace(wait_for=asyncio.wait_for, timeout=lambda seconds: asyncio.timeout(.01))
        server = isolated_code("protocol/session.py", "LoopbackServer", ("_stream",),
                               {"web": http, "secrets": secrets, "asyncio": loop})()
        server._token = "private"
        server.sessions = {"cam": SimpleNamespace(subscribe=subscribe)}
        request = SimpleNamespace(match_info={"token": "private", "did": "cam"}, transport=Mock())
        await asyncio.wait_for(server._stream(request), 1)
        self.assertTrue(released.is_set())
        request.transport.abort.assert_called_once()

    async def test_evicted_viewers_share_one_cancellable_idle_timer(self):
        session = isolated_code(
            "protocol/session.py", "CameraSession", ("subscribe", "_stop_when_idle"),
            {"asyncio": asyncio, "asynccontextmanager": asynccontextmanager,
             "ByteLimitedQueue": protocol_module("buffer").ByteLimitedQueue,
             "QUEUE_SIZE": 1, "VIEWER_QUEUE_BYTES": 1024},
        )()
        session._lifecycle_lock = asyncio.Lock()
        session._closed = session._cache_valid = False
        session._idle = None
        session._task = asyncio.current_task()
        session._subscribers = set()
        session.options = SimpleNamespace(video_mode="original", idle_timeout=60)
        first, second = session.subscribe(), session.subscribe()
        await first.__aenter__()
        await second.__aenter__()
        session._subscribers.clear()
        await first.__aexit__(None, None, None)
        timer = session._idle
        self.addCleanup(timer.cancel)
        await second.__aexit__(None, None, None)
        self.assertIs(session._idle, timer)
        async with session.subscribe():
            self.assertTrue(timer.cancelled())
        session._idle.cancel()

"""Exercise the camera's loopback HTTP endpoint with real client disconnects."""

import asyncio
from contextlib import asynccontextmanager
import secrets
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
from urllib.parse import urlsplit

from test_ipc020_horizontal_only import isolated_code

try:
    from aiohttp import web
except ImportError:
    web = None


@unittest.skipIf(web is None, "Install aiohttp to run the loopback HTTP checks")
class LoopbackDisconnectTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.viewers = asyncio.Queue()
        server_type = isolated_code(
            "protocol/session.py", "LoopbackServer",
            ("__init__", "start", "source", "_stream", "close"),
            {"web": web, "secrets": secrets, "asyncio": asyncio},
        )
        session = SimpleNamespace(subscribe=self.subscribe, close=AsyncMock(), last_error=None)
        self.server = server_type({"fixture": session})
        await self.server.start()
        self.addAsyncCleanup(self.server.close)

    @asynccontextmanager
    async def subscribe(self):
        frames = asyncio.Queue()
        disconnected = asyncio.Event()
        self.viewers.put_nowait((frames, disconnected))
        try:
            yield frames
        finally:
            disconnected.set()

    async def connect_viewer(self):
        reader, writer = await asyncio.open_connection("127.0.0.1", self.server.port)
        self.addAsyncCleanup(self.close_viewer, writer)
        path = urlsplit(self.server.source("fixture")).path
        writer.write(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
        await writer.drain()
        frames, disconnected = await asyncio.wait_for(self.viewers.get(), 3)
        return reader, writer, frames, disconnected

    @staticmethod
    async def close_viewer(writer):
        writer.close()
        await writer.wait_closed()

    async def test_disconnect_before_first_frame_keeps_other_viewer(self):
        _, abandoned, _, released = await self.connect_viewer()
        reader, _, frames, still_connected = await self.connect_viewer()
        await self.close_viewer(abandoned)
        await asyncio.wait_for(released.wait(), 3)
        self.assertFalse(still_connected.is_set())
        frames.put_nowait(b"first-frame")
        response = await asyncio.wait_for(reader.readuntil(b"first-frame"), 3)
        self.assertIn(b"HTTP/1.1 200 OK", response)

    async def test_disconnect_during_pause_releases_stream(self):
        reader, writer, frames, released = await self.connect_viewer()
        frames.put_nowait(b"first-frame")
        await asyncio.wait_for(reader.readuntil(b"first-frame"), 3)
        await self.close_viewer(writer)
        await asyncio.wait_for(released.wait(), 3)

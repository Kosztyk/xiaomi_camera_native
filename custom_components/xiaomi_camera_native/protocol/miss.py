"""MISS authentication, encrypted video commands and frame headers."""

from __future__ import annotations

import asyncio
import json
import struct
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .cloud import Provisioning
from .crypto import decode_media, encode_media, shared_key
from .cs2 import CS2Connection
from .errors import ProtocolError, TransportError

if TYPE_CHECKING:
    from .tutk import MissTutkConnection, TutkStatus

PAN_TILT_OPERATIONS = {"left": 1, "right": 2, "up": 3, "down": 4}
# Models with owner-reported movement using the native MISS controls.
# See VALIDATION.md for the scope of each hardware test.
PAN_TILT_MODELS = frozenset(
    {
        "chuangmi.camera.029a02",
        "chuangmi.camera.021a04",
        "chuangmi.camera.026c02",
        "chuangmi.camera.ip029a",
        "chuangmi.camera.046a01",
        "chuangmi.camera.046c04",
        "xiaomi.camera.c01a01",
        "mxiang.camera.c301",
        "chuangmi.camera.060a02",
        "chuangmi.camera.079ae2",
        "chuangmi.camera.081ae2",
        "chuangmi.camera.ipc013d",
        "chuangmi.camera.ipc019",
    }
)
# The older ipc020 uses a separate, optional horizontal pan command.
EXPERIMENTAL_PAN_TILT_MODELS = frozenset({"chuangmi.camera.ipc020"})


def pan_tilt_supported(model: str, *, experimental_enabled: bool = False) -> bool:
    """Allow verified MISS PTZ by default and honor the opt-in model list."""
    return model in PAN_TILT_MODELS or (
        experimental_enabled is True and model in EXPERIMENTAL_PAN_TILT_MODELS
    )


@dataclass(frozen=True)
class VideoPacket:
    codec: int
    sequence: int
    flags: int
    timestamp_ms: int
    payload: bytes


class MissClient:
    def __init__(self, connection: CS2Connection | MissTutkConnection, key: bytes) -> None:
        self.connection = connection
        self.key = key
        self._ipc019 = False
        self._tutk = False
        self._has_video = False
        self._commands_task: asyncio.Task[None] | None = None

    @classmethod
    async def connect(
        cls,
        host: str,
        provisioning: Provisioning,
        *,
        model: str = "",
        transport: str = "auto",
        quality: str = "hd",
        port: int = 32108,
        start_video: bool = True,
        channel: int = 0,
        on_tutk_status: Callable[[TutkStatus], None] | None = None,
    ) -> MissClient:
        key = shared_key(provisioning.device_public, provisioning.private)
        if provisioning.vendor == "tutk":
            # Keep the optional adapter import local to avoid a module cycle.
            from .tutk import MissTutkConnection

            if model != "chuangmi.camera.ipc019" or channel != 0 or not start_video:
                raise ProtocolError("MISS over TUTK requires an ipc019 video session")
            connection = await MissTutkConnection.dial(host, provisioning.uid, on_tutk_status)
        elif provisioning.vendor == "cs2":
            connection = await CS2Connection.connect(host, transport, port=port)
        else:
            raise ProtocolError("Unsupported MISS transport")
        self = cls(connection, key)
        self._ipc019 = model == "chuangmi.camera.ipc019"
        self._tutk = provisioning.vendor == "tutk"
        try:
            request = json.dumps(
                {
                    "public_key": provisioning.public.hex(),
                    "sign": provisioning.signature,
                    "uuid": "",
                    "support_encrypt": 0,
                },
                separators=(",", ":"),
            ).encode()
            await connection.write_command(0x100, request)
            response = await connection.read_channel(0)
            if len(response) < 5:
                raise ProtocolError("Camera authentication response is too short")
            try:
                auth = json.loads(response[4:])
            except (ValueError, UnicodeError):
                raise ProtocolError("Invalid camera authentication response") from None
            if not isinstance(auth, dict) or auth.get("result") != "success":
                raise ProtocolError("Camera rejected the MISS session credentials")
            if start_video:
                await self.start_media(model, quality, channel=channel)
            self._commands_task = asyncio.create_task(self._drain_commands())
            return self
        except BaseException:
            await connection.close()
            raise

    async def start_media(self, model: str, quality: str, *, channel: int = 0) -> None:
        if channel not in {0, 1}:
            raise ProtocolError("Unsupported Xiaomi camera channel")
        if quality == "hd":
            hd_quality_3 = {
                "chuangmi.camera.046c04",
                "chuangmi.camera.72ac1",
                "xiaomi.camera.c01a01",
            }
            value = 3 if model in hd_quality_3 else 2
        elif quality in {"auto", "sd"}:
            value = 0 if quality == "auto" else 1
        elif quality in {"0", "1", "2", "3", "4", "5"}:
            value = int(quality)
        else:
            raise ProtocolError("Unsupported Xiaomi video quality")
        body = (
            {"videoquality": value, "enableaudio": 0}
            if channel == 0
            else {"videoquality": -1, "videoquality2": value, "enableaudio": 0}
        )
        payload = struct.pack(">I", 0x102) + json.dumps(body, separators=(",", ":")).encode()
        await self.connection.write_command(0x1001, encode_media(self.key, payload))

    async def read_video(self, timeout: float = 15) -> VideoPacket:
        deadline = asyncio.get_running_loop().time() + timeout
        while True:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise TransportError("No supported MISS video frames received")
            packet = await self.connection.read_channel(2, remaining)
            if len(packet) < 40:
                raise ProtocolError("Camera media header or cipher nonce is truncated")
            length, codec, seq, flags, timestamp = struct.unpack_from("<IIIIQ", packet)
            if length != len(packet) - 32:
                raise ProtocolError("Camera media payload length mismatch")
            if codec not in {4, 5}:
                continue
            payload = decode_media(self.key, packet[32:])
            self._has_video = True
            if self._tutk:
                self.connection.video_received()
            return VideoPacket(codec, seq, flags, timestamp, payload)

    @property
    def video_ready(self) -> bool:
        return self._has_video and self.connection.connected

    async def pan_tilt(self, direction: str) -> None:
        """Send exactly one motor step on the existing encrypted connection.

        The JSON operation is the MISS 0x112 command, not a MiOT property.
        The integration discards application replies after login. A successful
        write cannot confirm that the camera physically moved.
        Never retry a motor step on a fresh connection after an error.
        """
        if not isinstance(direction, str) or direction not in PAN_TILT_OPERATIONS:
            raise ProtocolError("Pan/tilt direction must be left, right, up or down")
        payload = (
            struct.pack(">I", 0x112)
            + json.dumps(
                {"operation": PAN_TILT_OPERATIONS[direction]}, separators=(",", ":")
            ).encode()
        )
        if self._ipc019:
            if not self.video_ready:
                raise ProtocolError("Open live video before using pan/tilt")
            await self.connection.write_command(0x1001, encode_media(self.key, payload), retry=False)
        else:
            await self.connection.write_command(0x1001, encode_media(self.key, payload))

    async def _drain_commands(self) -> None:
        # Some firmware periodically sends status responses on channel zero.
        # Keep that queue drained after authentication, without logging bodies.
        try:
            while True:
                await self.connection.read_channel(0, timeout=None)
        except (TransportError, ProtocolError):
            pass

    async def close(self) -> None:
        try:
            if self._commands_task is not None:
                self._commands_task.cancel()
                await asyncio.gather(self._commands_task, return_exceptions=True)
        finally:
            await self.connection.close()

"""On-demand shared camera sessions and an in-process loopback TS endpoint."""

from __future__ import annotations

import asyncio
import logging
import secrets
from collections.abc import AsyncIterator, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, replace
from typing import Any

from aiohttp import web

from .address import CameraAddressResolver
from .buffer import ByteLimitedQueue
from .cloud import CameraDevice, LegacyProvisioning, Provisioning, XiaomiCloud
from .errors import (
    AuthenticationError,
    CloudError,
    ProtocolError,
    TransportError,
    XiaomiError,
)
from .media import MpegTsMuxer, MuxedVideo
from .miss import (
    EXPERIMENTAL_PAN_TILT_MODELS,
    PAN_TILT_OPERATIONS,
    MissClient,
    pan_tilt_supported,
)
from .startup import H264StartupCache
from .tutk import TutkClient, TutkStatus

_LOGGER = logging.getLogger(__name__)
QUEUE_SIZE = 256
VIEWER_QUEUE_BYTES = 16 * 1024 * 1024
MAX_CACHE = 4 * 1024 * 1024
ENCODER_QUEUE_SIZE = 64
ENCODER_QUEUE_BYTES = 4 * 1024 * 1024
ENCODER_WRITE_TIMEOUT = 2.0
PAN_TILT_SETTLE_TIME = 0.4
PAN_TILT_TIMEOUT = 40
H264_HEIGHTS = {360: "360p", 720: "720p", 1080: "1080p", 2160: "2160p"}


def parse_h264_height(value: Any) -> int:
    """Accept supported integer heights and their form/JSON string values."""
    try:
        height = int(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Invalid H.264 height") from None
    if height not in H264_HEIGHTS or str(value).strip() != str(height):
        raise ValueError("Invalid H.264 height")
    return height


@dataclass(frozen=True)
class StreamOptions:
    host: str = ""
    auto_update_ip: bool = True
    transport: str = "auto"
    quality: str = "hd"
    video_mode: str = "h264"
    height: int = 720
    idle_timeout: int = 30
    experimental_pan_tilt: bool = False
    experimental_legacy_tutk: bool = False

    @classmethod
    def from_profile(cls, profile: Mapping[str, Any], *, model: str = "") -> StreamOptions:
        """Apply model defaults only where the saved profile has no preference."""
        values = {key: value for key, value in profile.items() if key in cls.__dataclass_fields__}
        if model in {"mxiang.camera.c301", "xiaomi.camera.c01a01"}:
            values.setdefault("quality", "auto")
        if "height" in values:
            try:
                values["height"] = parse_h264_height(values["height"])
            except ValueError:
                # Preserve the rest of a malformed older profile; the form
                # presents the normal default so the user can save it again.
                values.pop("height")
        return cls(**values)


class CameraSession:
    """One connection and, optionally, one shared encoder per camera lens."""

    def __init__(
        self,
        cloud: XiaomiCloud,
        device: CameraDevice,
        options: StreamOptions,
        ffmpeg: str = "ffmpeg",
        on_state: Callable[[], None] | None = None,
        on_auth_error: Callable[[], None] | None = None,
        address_resolver: CameraAddressResolver | None = None,
        on_address_changed: Callable[[CameraDevice, str, str], None] | None = None,
        channel: int = 0,
        session_key: str | None = None,
    ) -> None:
        self.cloud = cloud
        self.device = device
        self.options = options
        self.channel = channel
        self.session_key = session_key or device.did
        self.ffmpeg = ffmpeg
        self.on_state = on_state or (lambda: None)
        self.on_auth_error = on_auth_error or (lambda: None)
        self.address_resolver = address_resolver
        self.on_address_changed = on_address_changed or (lambda _device, _host, _source: None)
        self.host = options.host or device.host
        self.address_source = "configured"
        self.address_updates = 0
        self._refresh_address = False
        self.status = "idle"
        self.last_error: str | None = None
        # Per-session, read-only compatibility test; never contains cloud secrets.
        self.legacy_probe_status: str = "not_run"
        self.miss_vendor = "unknown"
        self.miss_tutk_stage = "not_started"
        self.miss_tutk_sdk = "unknown"
        self.miss_tutk_dropped_packets = 0
        self.miss_tutk_malformed_packets = 0
        self.legacy_tutk_stage: str = "not_enabled"
        self.legacy_tutk_auth_mode: str = "unknown"
        self.legacy_tutk_sdk: str = "unknown"
        self.legacy_tutk_video_packets: int = 0
        self.legacy_tutk_dropped_packets: int = 0
        self.legacy_tutk_malformed_packets: int = 0
        self.legacy_tutk_last_control: str = "not_sent"
        self.legacy_tutk_media_results: str = "not_run"
        self.legacy_tutk_ptz_command_seq: int | None = None
        self.legacy_tutk_ptz_ack_state: str = "not_sent"
        self.legacy_tutk_ptz_ack_ms: int | None = None
        self.legacy_tutk_ptz_unmatched_acks: int = 0
        self.legacy_tutk_ptz_app_responses: int = 0
        self.legacy_tutk_ptz_last_direction: str = "not_sent"
        self._legacy_probe_done = False
        self.protocol: str | None = None
        self.codec: str | None = None
        self.frames = 0
        self.reconnects = 0
        self.last_ptz_error: str | None = None
        self._subscribers: set[asyncio.Queue[bytes | None]] = set()
        self._task: asyncio.Task[None] | None = None
        self._idle: asyncio.TimerHandle | None = None
        self._encoder: asyncio.subprocess.Process | None = None
        self._encoder_tasks: list[asyncio.Task[Any]] = []
        self._encoder_stop_task: asyncio.Task[None] | None = None
        self._encoder_failed = False
        self._encoder_queue: asyncio.Queue[MuxedVideo] = asyncio.Queue(ENCODER_QUEUE_SIZE)
        self._encoder_queue_bytes = 0
        self._encoder_worker: asyncio.Task[None] | None = None
        self._encoder_reset = False
        self._encoder_wait_keyframe = True
        self.encoder_restarts = 0
        self.encoder_dropped_frames = 0
        self._client: MissClient | TutkClient | None = None
        self._cache = bytearray()
        self._cache_valid = False
        self._h264_cache = H264StartupCache()
        self._closed = False
        self._lifecycle_lock = asyncio.Lock()
        self._connection_lock = asyncio.Lock()
        self._control_tasks: set[asyncio.Task[Any]] = set()
        self._ptz_busy = False

    def sync_host(self, host: str, source: str) -> None:
        """Apply a verified address to this lens, including idle entity state."""
        if self.host == host:
            return
        self.host = self.device.host = host
        self.options = replace(self.options, host=host)
        self.address_source = source
        self.address_updates += 1
        self._refresh_address = False
        self.on_state()

    @property
    def _uses_legacy_tutk(self) -> bool:
        return (
            self.device.model == "chuangmi.camera.ipc020"
            and self.options.experimental_legacy_tutk is True
        )

    @property
    def supported_pan_tilt_directions(self) -> tuple[str, ...]:
        """Available motor directions for this model and lens.

        ipc020 is a horizontal-pan-only camera, confirmed with Mi Home and
        native b3 hardware trials. Do not expose or send unsupported tilt.
        """
        if getattr(self, "channel", 0) != 0:
            return ()
        if self.device.model == "chuangmi.camera.ipc020":
            if self._uses_legacy_tutk and self.options.experimental_pan_tilt is True:
                return ("left", "right")
            return ()
        if pan_tilt_supported(
            self.device.model, experimental_enabled=self.options.experimental_pan_tilt
        ):
            return ("left", "right", "up", "down")
        return ()

    @property
    def supports_pan_tilt(self) -> bool:
        """Backward-compatible aggregate for existing dashboard consumers."""
        return bool(self.supported_pan_tilt_directions)

    @property
    def pan_tilt_ready(self) -> bool:
        """The ipc019 and ipc020 require video on the current connection."""
        if self._closed or not self.supports_pan_tilt:
            return False
        if self.device.model == "chuangmi.camera.ipc019":
            return (
                self.status == "streaming"
                and isinstance(self._client, MissClient)
                and self._client.video_ready
            )
        if not self._uses_legacy_tutk:
            return True
        return (
            self.status == "streaming"
            and isinstance(self._client, TutkClient)
            and self._client.video_ready
        )

    @property
    def pan_tilt_experimental(self) -> bool:
        return (
            self.device.model in EXPERIMENTAL_PAN_TILT_MODELS
            and self.options.experimental_pan_tilt is True
            and (self.device.model != "chuangmi.camera.ipc020"
                 or self._uses_legacy_tutk)
        )

    async def _address_candidates(self) -> AsyncIterator[tuple[str, str]]:
        resolver = self.address_resolver if self.options.auto_update_ip else None
        refresh = self._refresh_address
        if resolver is not None and refresh:
            for host in resolver.local_addresses(self.device):
                yield host, "router"
        host = self.options.host or self.device.host
        if host:
            yield host, "configured"
        if resolver is not None:
            if not refresh:
                for host in resolver.local_addresses(self.device):
                    yield host, "router"
            if host := await resolver.cloud_address(self.device):
                yield host, "xiaomi_cloud"

    def _tutk_status(self, status: TutkStatus) -> None:
        # No UID, passwords, public keys, raw packets or tokens in attributes.
        self.legacy_tutk_stage = status.stage
        self.legacy_tutk_auth_mode = status.auth_mode
        self.legacy_tutk_sdk = status.sdk
        self.legacy_tutk_video_packets = status.video_packets
        self.legacy_tutk_dropped_packets = status.dropped_packets
        self.legacy_tutk_malformed_packets = status.malformed_packets
        self.legacy_tutk_last_control = status.last_control
        self.legacy_tutk_media_results = status.media_results
        self.legacy_tutk_ptz_command_seq = status.ptz_command_seq
        self.legacy_tutk_ptz_ack_state = status.ptz_ack_state
        self.legacy_tutk_ptz_ack_ms = status.ptz_ack_ms
        self.legacy_tutk_ptz_unmatched_acks = status.ptz_unmatched_acks
        self.legacy_tutk_ptz_app_responses = status.ptz_app_responses
        self.legacy_tutk_ptz_last_direction = status.ptz_last_direction
        self.on_state()

    def _miss_vendor(self, vendor: str) -> None:
        self.miss_vendor = vendor
        if vendor != "tutk":
            self.miss_tutk_stage = "not_selected"
        self.on_state()

    def _miss_tutk_status(self, status: TutkStatus) -> None:
        self.miss_tutk_stage = status.stage
        self.miss_tutk_sdk = status.sdk
        self.miss_tutk_dropped_packets = status.dropped_packets
        self.miss_tutk_malformed_packets = status.malformed_packets
        self.on_state()

    async def _provision_camera(self) -> Provisioning | LegacyProvisioning:
        if self._uses_legacy_tutk:
            self.legacy_tutk_stage = "cloud_provisioning"
            self.on_state()
            credentials = await self.cloud.legacy_provision_ipc020(self.device)
            self.legacy_probe_status = "legacy_p2p_credentials_available"
            self.legacy_tutk_auth_mode = credentials.auth_mode
            return credentials
        if self.device.model == "chuangmi.camera.ipc019":
            self.protocol = None
            self.miss_vendor = "unknown"
            self.miss_tutk_stage = "cloud_provisioning"
            self.miss_tutk_sdk = "unknown"
            self.miss_tutk_dropped_packets = 0
            self.miss_tutk_malformed_packets = 0
            return await self.cloud.provision(self.device, on_vendor=self._miss_vendor)
        try:
            return await self.cloud.provision(self.device)
        except CloudError as err:
            # The opt-out path still reports legacy compatibility once on a MISS -6.
            if (
                self.device.model == "chuangmi.camera.ipc020"
                and err.code == -6
                and not self._legacy_probe_done
            ):
                self._legacy_probe_done = True
                try:
                    self.legacy_probe_status = await self.cloud.probe_ipc020_legacy(
                        self.device
                    )
                except (XiaomiError, OSError, ValueError, TypeError, KeyError):
                    self.legacy_probe_status = "legacy_probe_failed"
                self.on_state()
            raise

    async def _connect_client(self, *, start_video: bool) -> MissClient | TutkClient:
        # A sibling may have verified a new address during discovery or the
        # handshake. Retry once from that address before normal backoff.
        for _ in range(2):
            client = await self._try_addresses(start_video=start_video)
            if client is not None:
                return client
        raise TransportError("Camera address changed repeatedly during connection")

    async def _try_addresses(self, *, start_video: bool) -> MissClient | TutkClient | None:
        """Return None if another lens superseded this set of candidates."""
        generation = self.address_updates
        attempted: set[str] = set()
        error: Exception | None = None
        async for host, source in self._address_candidates():
            if generation != self.address_updates:
                return None
            if host in attempted:
                continue
            attempted.add(host)
            # Fresh per-connection keys; provisioning/authentication errors are
            # not mistaken for a changed LAN address.
            provisioning = await self._provision_camera()
            if generation != self.address_updates and host != self.host:
                return None
            client: MissClient | TutkClient
            try:
                if isinstance(provisioning, LegacyProvisioning):
                    client = await TutkClient.connect(
                        host, provisioning, quality=self.options.quality,
                        start_video=start_video, on_status=self._tutk_status,
                    )
                else:
                    client = await MissClient.connect(
                        host,
                        provisioning,
                        model=self.device.model,
                        transport=self.options.transport,
                        quality=self.options.quality,
                        start_video=start_video,
                        channel=self.channel,
                        on_tutk_status=(
                            self._miss_tutk_status
                            if self.device.model == "chuangmi.camera.ipc019" else None
                        ),
                    )
            except (ProtocolError, TransportError, OSError, TimeoutError) as err:
                if generation != self.address_updates:
                    return None
                error = err
                self._refresh_address = True
                continue
            if generation != self.address_updates and host != self.host:
                await client.close()
                return None
            self.protocol = client.connection.protocol
            self._refresh_address = False
            if host != self.host:
                # No await between the generation check and the shared save.
                try:
                    self.sync_host(host, source)
                    self.on_address_changed(self.device, host, source)
                except BaseException:
                    await client.close()
                    raise
                _LOGGER.info("Updated LAN address for Xiaomi camera model %s", self.device.model)
            return client
        if generation != self.address_updates:
            return None
        if error is not None:
            raise error
        if self._uses_legacy_tutk:
            self.legacy_tutk_stage = "missing_camera_ip"
            raise TransportError("TUTK needs the camera's local IPv4 address")
        raise TransportError("No current camera IPv4 address was discovered")

    async def pan_tilt(self, direction: str) -> None:
        """Move one step without opening a competing video connection.

        Creation, motor writes and closure share a lock with the video task.
        The ipc019 and ipc020 reuse an active video connection. Other MISS
        models can use a short control-only connection. Reject overlapping presses.
        """
        if not isinstance(direction, str) or direction not in PAN_TILT_OPERATIONS:
            raise ProtocolError("Pan/tilt direction must be left, right, up or down")
        if direction not in self.supported_pan_tilt_directions:
            raise ProtocolError("This camera does not support the requested motor direction")
        if self._closed:
            raise TransportError("Camera integration is unloading")
        needs_video = self._uses_legacy_tutk or self.device.model == "chuangmi.camera.ipc019"
        live_video_required = "Open the live view and wait for video before using pan/tilt"
        if needs_video and not self.pan_tilt_ready:
            raise ProtocolError(live_video_required)
        if self._ptz_busy:
            raise TransportError("A pan/tilt command is still running; try again in a moment")
        self._ptz_busy = True
        task = asyncio.current_task()
        assert task is not None
        self._control_tasks.add(task)
        try:
            async with asyncio.timeout(PAN_TILT_TIMEOUT), self._connection_lock:
                if self._closed:
                    raise TransportError("Camera integration is unloading")
                if needs_video and not self.pan_tilt_ready:
                    raise ProtocolError(live_video_required)
                client = self._client
                temporary = client is None
                if temporary:
                    client = await self._connect_client(start_video=False)
                assert client is not None
                try:
                    await client.pan_tilt(direction)
                    # Allow a discrete step to finish before another press or
                    # closing a temporary connection. Never repeat the command.
                    await asyncio.sleep(PAN_TILT_SETTLE_TIME)
                finally:
                    if temporary:
                        await client.close()
            self.last_ptz_error = None
        except AuthenticationError:
            self.last_ptz_error = "Xiaomi authentication expired; reauthenticate the integration"
            self.on_auth_error()
            raise
        except (XiaomiError, OSError, TimeoutError) as err:
            self.last_ptz_error = (
                str(err)
                if isinstance(err, XiaomiError)
                else "Pan/tilt connection failed or timed out"
            )
            raise TransportError(self.last_ptz_error) from None
        finally:
            self._control_tasks.discard(task)
            self._ptz_busy = False
            # Also persists any cloud credentials rotated during provisioning.
            self.on_state()

    async def _close_client(self) -> None:
        async with self._connection_lock:
            client, self._client = self._client, None
            if client is not None:
                await client.close()

    def _state(self, status: str) -> None:
        if status == "idle" and self.miss_tutk_stage == "receiving_video":
            self.miss_tutk_stage = "idle"
        self.status = status
        self.on_state()

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[asyncio.Queue[bytes | None]]:
        async with self._lifecycle_lock:
            if self._closed:
                raise TransportError("Camera integration is unloading")
            if self._idle is not None:
                self._idle.cancel()
                self._idle = None
            if self._task is not None and self._task.cancelling():
                await asyncio.gather(self._task, return_exceptions=True)
            queue: ByteLimitedQueue[bytes | None] = ByteLimitedQueue(
                QUEUE_SIZE, VIEWER_QUEUE_BYTES, lambda item: len(item) if item else 0
            )
            if self.options.video_mode == "h264":
                try:
                    if cached := self._h264_cache.snapshot():
                        queue.put_nowait(cached)
                except (asyncio.QueueFull, ValueError, IndexError, OverflowError):
                    self._h264_cache.disable()
            elif self._cache_valid and self._cache:
                queue.put_nowait(bytes(self._cache))
            self._subscribers.add(queue)
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._run())
        try:
            yield queue
        finally:
            self._subscribers.discard(queue)
            # Multiple evicted viewers may exit after their queues were removed.
            # Keep just one idle deadline so a new viewer can cancel it reliably.
            if not self._subscribers and not self._closed and self._idle is None:
                self._idle = asyncio.get_running_loop().call_later(
                    self.options.idle_timeout, self._stop_when_idle
                )

    def _stop_when_idle(self) -> None:
        self._idle = None
        if not self._subscribers and self._task is not None:
            self._task.cancel()

    def _publish(self, data: bytes) -> None:
        if self.options.video_mode == "h264" and not self._h264_cache.disabled:
            try:
                self._h264_cache.feed(data)
            except (ValueError, IndexError, OverflowError):
                # A cache is an optimization, never a dependency of live video.
                self._h264_cache.disable()
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(data)
            except asyncio.QueueFull:
                # Disconnect slow viewers instead of stalling camera reception.
                while not queue.empty():
                    queue.get_nowait()
                queue.put_nowait(None)
                self._subscribers.discard(queue)

    def _finish(self) -> None:
        for queue in self._subscribers:
            while not queue.empty():
                queue.get_nowait()
            queue.put_nowait(None)
        self._subscribers.clear()
        self._cache.clear()
        self._cache_valid = False
        self._h264_cache.clear()

    async def _start_encoder(self) -> None:
        height = max(180, min(2160, self.options.height))
        command = [
            self.ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-fflags",
            "+genpts",
            "-probesize",
            "65536",
            "-analyzeduration",
            "500000",
            "-flags",
            "low_delay",
            "-f",
            "mpegts",
            "-i",
            "pipe:0",
            "-map",
            "0:v:0",
            "-an",
            "-vf",
            f"scale=-2:trunc(min({height}\\,ih)/2)*2",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-tune",
            "zerolatency",
            "-pix_fmt",
            "yuv420p",
            "-g",
            "40",
            "-keyint_min",
            "20",
            "-bf",
            "0",
            "-r",
            "20",
            "-b:v",
            "1500k",
            "-maxrate",
            "1500k",
            "-bufsize",
            "3000k",
            "-threads",
            "2",
            "-f",
            "mpegts",
            "-mpegts_flags",
            "+resend_headers",
            "-muxdelay",
            "0",
            "-muxpreload",
            "0",
            "pipe:1",
        ]
        self._encoder = await asyncio.create_subprocess_exec(
            *command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self._encoder_failed = False
        self._encoder_tasks = [
            asyncio.create_task(self._encoder_output()),
            asyncio.create_task(self._discard_encoder_errors()),
        ]

    async def _discard_encoder_errors(self) -> None:
        assert self._encoder is not None and self._encoder.stderr is not None
        # Drain stderr without logging command lines or endpoint credentials.
        while await self._encoder.stderr.read(4096):
            pass

    async def _encoder_output(self) -> None:
        assert self._encoder is not None and self._encoder.stdout is not None
        output = self._encoder.stdout
        while data := await output.read(188 * 32):
            if self._encoder_stop_task is None:
                self._publish(data)
        self._encoder_failed = True

    async def _stop_encoder(self) -> None:
        if self._encoder_stop_task is None:
            if self._encoder is None:
                return
            self._encoder_stop_task = asyncio.create_task(self._reap_encoder(self._encoder))
        cleanup = self._encoder_stop_task
        cancelled = False
        while True:
            try:
                await asyncio.shield(cleanup)
                break
            except asyncio.CancelledError:
                if cleanup.cancelled():
                    raise
                cancelled = True
        if cancelled:
            raise asyncio.CancelledError

    async def _reap_encoder(self, process: asyncio.subprocess.Process) -> None:
        """Keep the pipe readers draining until the child has exited."""
        try:
            if process.stdin is not None:
                with suppress(OSError):
                    process.stdin.close()
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    process.terminate()
            try:
                await asyncio.wait_for(process.wait(), 3)
            except TimeoutError:
                with suppress(ProcessLookupError):
                    process.kill()
                await process.wait()
            for task in self._encoder_tasks:
                task.cancel()
            await asyncio.gather(*self._encoder_tasks, return_exceptions=True)
            self._encoder_tasks.clear()
            self._encoder = None
        finally:
            self._encoder_stop_task = None

    def _clear_encoder_queue(self) -> None:
        while not self._encoder_queue.empty():
            self._encoder_queue.get_nowait()
        self._encoder_queue_bytes = 0

    def _enqueue_video(self, video: MuxedVideo) -> None:
        if self._encoder_worker is None or self._encoder_worker.done():
            self._encoder_worker = asyncio.create_task(self._feed_encoder())
        if (
            self._encoder_queue.full()
            or self._encoder_queue_bytes + len(video.data) > ENCODER_QUEUE_BYTES
        ):
            self.encoder_dropped_frames += self._encoder_queue.qsize()
            self._clear_encoder_queue()
            self._encoder_reset = True
            self._encoder_wait_keyframe = True
        if self._encoder_wait_keyframe:
            if not video.keyframe or len(video.data) > ENCODER_QUEUE_BYTES:
                self.encoder_dropped_frames += 1
                return
            self._encoder_wait_keyframe = False
        self._encoder_queue.put_nowait(video)
        self._encoder_queue_bytes += len(video.data)

    async def _feed_encoder(self) -> None:
        """Own encoder input independently of camera reception and keepalive."""
        try:
            while True:
                video = await self._encoder_queue.get()
                self._encoder_queue_bytes -= len(video.data)
                try:
                    if self._encoder_reset or self._encoder_failed:
                        if not video.keyframe:
                            self.encoder_dropped_frames += 1
                            continue
                        self._encoder_reset = False
                        await self._stop_encoder()
                        self._h264_cache.clear()
                        self.encoder_restarts += 1
                        if self._encoder_reset:
                            continue
                    if self._encoder is None:
                        await self._start_encoder()
                    if self._encoder_reset:
                        continue
                    assert self._encoder is not None and self._encoder.stdin is not None
                    if self._encoder.returncode is not None:
                        raise TransportError("H.264 encoder stopped")
                    self._encoder.stdin.write(video.data)
                    await asyncio.wait_for(self._encoder.stdin.drain(), ENCODER_WRITE_TIMEOUT)
                except (OSError, TimeoutError, TransportError):
                    # A decoder cannot resume after arbitrary compressed-frame
                    # loss. Discard the backlog and restart at a fresh keyframe.
                    self.encoder_dropped_frames += self._encoder_queue.qsize() + 1
                    self._clear_encoder_queue()
                    self._encoder_wait_keyframe = True
                    self._encoder_reset = True
                    await self._stop_encoder()
                    self._h264_cache.clear()
        finally:
            self._clear_encoder_queue()

    async def _stop_encoder_worker(self) -> None:
        worker, self._encoder_worker = self._encoder_worker, None
        try:
            if worker is not None:
                worker.cancel()
                await asyncio.gather(worker, return_exceptions=True)
        finally:
            self._clear_encoder_queue()
            self._encoder_wait_keyframe = True
            await self._stop_encoder()

    async def _capture(self, muxer: MpegTsMuxer) -> None:
        self._state("connecting")
        async with self._connection_lock:
            self._client = await self._connect_client(start_video=True)
        while True:
            packet = await self._client.read_video()
            codec = "H.264" if packet.codec == 4 else "H.265"
            codec_changed = self.codec is not None and self.codec != codec
            self.codec = codec
            if codec_changed:
                self._state("connecting")
                muxer.restart()
                if self.options.video_mode == "h264":
                    if self._encoder is not None:
                        self.encoder_restarts += 1
                    await self._stop_encoder_worker()
                    self._encoder_reset = False
                    self._encoder_failed = False
                    self._h264_cache.clear()
                else:
                    # Each original-output connection advertises one codec.
                    # Returning EOF lets the consumer open the new format.
                    self._finish()
            video = muxer.feed(packet)
            if video is None:
                continue
            self.frames += 1
            if self.status != "streaming":
                self.last_error = None
                self._state("streaming")
            elif self.frames % 100 == 0:
                self.on_state()
            if self.options.video_mode == "h264":
                # Never await a downstream encoder in the camera receive loop.
                self._enqueue_video(video)
            else:
                if video.keyframe:
                    self._cache.clear()
                    self._cache_valid = True
                if self._cache_valid:
                    self._cache.extend(video.data)
                    if len(self._cache) > MAX_CACHE:
                        self._cache.clear()
                        self._cache_valid = False
                self._publish(video.data)

    async def _run(self) -> None:
        muxer = MpegTsMuxer()
        failures = 0
        try:
            while not self._closed:
                frame_count = self.frames
                try:
                    await self._capture(muxer)
                except asyncio.CancelledError:
                    raise
                except AuthenticationError:
                    self.last_error = (
                        "Xiaomi authentication expired; reauthenticate the integration"
                    )
                    self.on_auth_error()
                    self._state("error")
                    break
                except (XiaomiError, OSError, TimeoutError) as err:
                    self.last_error = (
                        str(err)
                        if isinstance(err, XiaomiError)
                        else "Local camera or encoder connection failed"
                    )
                    self._state("reconnecting")
                    retryable = isinstance(err, (TransportError, OSError, TimeoutError))
                    self._refresh_address = retryable
                    # A sustained session earns a fresh retry budget.
                    failures = 1 if self.frames - frame_count >= 100 else failures + 1
                    if failures >= 4 and not (
                        retryable and self.options.auto_update_ip and self._subscribers
                    ):
                        self._state("error")
                        _LOGGER.warning("Xiaomi camera model %s: %s", self.device.model, self.last_error)
                        break
                    if failures == 4:
                        _LOGGER.warning(
                            "Xiaomi camera model %s is offline; retrying while viewers remain",
                            self.device.model,
                        )
                    self.reconnects += 1
                finally:
                    await self._close_client()
                muxer.restart()
                self._cache.clear()
                self._cache_valid = False
                self._h264_cache.invalidate()
                # Match Homebridge's short retry spacing. Discovery/handshake
                # have their own timeouts; do not add a 30-second freeze.
                await asyncio.sleep(min(3.0, failures * 0.5))
        except asyncio.CancelledError:
            pass
        finally:
            try:
                await self._close_client()
            finally:
                try:
                    await self._stop_encoder_worker()
                finally:
                    self._finish()
                    if self.status != "error":
                        self._state("idle")

    async def close(self) -> None:
        self._closed = True
        controls = list(self._control_tasks)
        for task in controls:
            task.cancel()
        await asyncio.gather(*controls, return_exceptions=True)
        if self._idle is not None:
            self._idle.cancel()
        if self._task is not None:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        self._finish()


class LoopbackServer:
    """A random-port HTTP source inside this process, never bound to the LAN."""

    def __init__(self, sessions: dict[str, CameraSession]) -> None:
        self.sessions = sessions
        self._token = secrets.token_urlsafe(32)
        self._runner: web.AppRunner | None = None
        self.port = 0

    async def start(self) -> None:
        app = web.Application()
        app.router.add_get("/{token}/{did}.ts", self._stream)
        # A player can close while the handler is still waiting for a frame.
        # Cancel that handler so its subscription exits as soon as the peer leaves.
        self._runner = web.AppRunner(
            app, access_log=None, shutdown_timeout=2, handler_cancellation=True
        )
        await self._runner.setup()
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        await site.start()
        assert site._server is not None
        self.port = site._server.sockets[0].getsockname()[1]

    def source(self, did: str) -> str:
        return f"http://127.0.0.1:{self.port}/{self._token}/{did}.ts"

    async def _stream(self, request: web.Request) -> web.StreamResponse:
        token = request.match_info["token"]
        if not token.isascii() or not secrets.compare_digest(token, self._token):
            raise web.HTTPNotFound()
        session = self.sessions.get(request.match_info["did"])
        if session is None:
            raise web.HTTPNotFound()
        async with session.subscribe() as queue:
            try:
                first = await asyncio.wait_for(queue.get(), 45)
            except TimeoutError:
                raise web.HTTPServiceUnavailable(
                    text="Camera did not produce video in time"
                ) from None
            if first is None:
                raise web.HTTPServiceUnavailable(
                    text=session.last_error or "Camera stream is unavailable"
                )
            response = web.StreamResponse(
                headers={"Content-Type": "video/mp2t", "Cache-Control": "no-store"}
            )
            try:
                # The cached first chunk can be several MiB. A peer that stops
                # reading it must release its subscription just like later writes.
                async with asyncio.timeout(10):
                    await response.prepare(request)
                    await response.write(first)
                while True:
                    try:
                        data = await asyncio.wait_for(queue.get(), 60)
                    except TimeoutError:
                        break
                    if data is None:
                        break
                    await asyncio.wait_for(response.write(data), 10)
            except TimeoutError:
                # Prevent aiohttp's final write_eof from waiting on the same peer.
                if (transport := request.transport) is not None:
                    transport.abort()
            except ConnectionError:
                pass
            return response

    async def close(self) -> None:
        await asyncio.gather(*(session.close() for session in self.sessions.values()))
        if self._runner is not None:
            await self._runner.cleanup()
            self._runner = None

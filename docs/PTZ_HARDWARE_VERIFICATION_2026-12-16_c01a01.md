# Xiaomi Smart Camera C300 (`xiaomi.camera.c01a01`) — owner hardware report, 2026-12-16

**Evidence type:** Owner-reported physical PTZ movement on **one camera**, **not independently verified** through video or camera telemetry. The Home Assistant recorder timestamps identify the button presses. The owner supplied the movement observations.

## Environment

- Camera: **Xiaomi Smart Camera C300** (`xiaomi.camera.c01a01`), one unit.
- Camera firmware: not exposed in Home Assistant device registry (`sw_version: null`).
- Xiaomi account region: **Singapore (`sg`)** (South Africa account routed to `sg`).
- Home Assistant Core **2026.12.2** (Home Assistant Container, `aarch64`, Python `3.14.10`, Raspberry Pi 3 Model B/B+ `1 GB` RAM).
- Xiaomi Camera Native **v0.3.20**, with `xiaomi.camera.c01a01` added locally to `PAN_TILT_MODELS`, `TARGET_MODELS`, and `auto` default quality — no changes to the MISS `0x112` motor command path.
- Quality: **Automatic (`auto`, quality `0`)** — required for `xiaomi.camera.c01a01`; `HD` (quality `2`) timed out with `0` frames (`Camera media or command response timed out`).
- Transport: **`cs2+tcp`** (`CS2 transport: TCP` explicitly configured; `Automatic` initially tried `cs2+udp`, stalled after ~40 frames with a 15-second media/command timeout, and then fell back to `cs2+tcp`).
- Source video & output mode: **H.265** source with **`Video output: Original` (`video_mode: original`, no FFmpeg transcoding)** — `1,572` decrypted frames received with `0` dropped frames and `0` reconnects. (On the 1 GB Cortex-A53 Raspberry Pi 3 host, `video_mode: h264` at 720p dropped ~30% of frames during software 2K HEVC -> `libx264` transcoding and saturated host CPU/WebSockets.)

## Direct owner observations

| Test | Reported result |
| --- | --- |
| Video playback (camera entity and popup) | Works |
| Pan left | Physical movement left confirmed (popup D-pad while streaming) |
| Pan right | Physical movement right confirmed (popup D-pad while streaming) |
| Tilt up | Physical movement up confirmed (popup D-pad while streaming) |
| Tilt down | Physical movement down confirmed (popup D-pad while streaming) |
| `pan_tilt_supported` / `pan_tilt_directions` | `true` / `left, right, up, down` |
| `pan_tilt_ready` | `true` |
| `last_ptz_error`, `last_error` after commands | `null`, `null` |

Home Assistant recorder timestamps of the `button.*` presses (UTC, 2026-12-16). Each row is one discrete step:

| Time (UTC) | HA PTZ action |
| --- | --- |
| 08:38:23.973 | Pan left |
| 08:38:26.985 | Pan right |
| 08:38:28.624 | Pan right |
| 08:38:31.341 | Pan left |
| 08:38:33.339 | Tilt down |
| 08:38:35.827 | Tilt up |
| 08:38:51.130 | Pan right |
| 08:38:54.213 | Pan left |

## Limitations

- Only one camera of this model was tested, and its firmware string was not reported by the Home Assistant device registry; other hardware revisions and firmware versions remain unverified.
- The integration does not verify application-level acknowledgements for the MISS `0x112` motor command. It [reads and discards command-channel responses](../custom_components/xiaomi_camera_native/protocol/miss.py) without matching them to a movement request. This test leaves the firmware's acknowledgement behavior undetermined.
- A `null` value for `last_ptz_error` means the integration detected no command error. Only the owner's visual observation confirmed that the camera moved.
- Only the discrete single-step MISS controls were tested. Continuous movement, zoom, presets, calibration and position feedback are not implemented.
- Default `HD` (quality 2) did not stream video; **`quality: auto`**, **`transport: tcp`**, and **`video_mode: original`** were used for the working test.

See also the [C701 report](PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md), the [C22 report](PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md), the [ip029a report](PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md) and the [24 October 2026 recordings](PTZ_HARDWARE_VERIFICATION_2026-10-24.md).

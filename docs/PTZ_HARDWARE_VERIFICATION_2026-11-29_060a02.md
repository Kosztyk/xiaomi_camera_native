# IMILAB C22 (`chuangmi.camera.060a02`) — user hardware report, 2026-11-29

**Evidence type:** Owner-reported physical PTZ movement, **not independently reviewed video or camera telemetry**. This report is based on the owner's direct test feedback, not an automated or simulated result. One camera was used.

## Environment

- Camera: **IMILAB C22** (`chuangmi.camera.060a02`), identified by the owner; consistent with the device reporting a 1620p top resolution (C22 is a 2880×1620 pan/tilt camera).
- Camera firmware: `5.1.7_0370` (as reported by Xiaomi Home / MIoT).
- Xiaomi account region: **Singapore (`sg`)**.
- Home Assistant Core **2026.11.3** (Home Assistant OS).
- Xiaomi Camera Native **v0.3.16** (Marketplace install), with `chuangmi.camera.060a02` added locally to `PAN_TILT_MODELS` — the only change to the motor path.
- Transport: **`cs2+tcp`**.
- Source video: **H.265**; output mode **H.264** (720p).

## Direct owner observations

| Test | Reported result |
| --- | --- |
| Video playback (camera entity and popup) | Works |
| Pan left | Physical movement left confirmed |
| Pan right | Physical movement right confirmed |
| Tilt up | Physical movement up confirmed |
| Tilt down | Physical movement down confirmed |
| `pan_tilt_supported` / `pan_tilt_directions` | `true` / `left, right, up, down` |
| `last_ptz_error`, `last_error` after commands | `null`, `null` |

Home Assistant recorder timestamps of the `button.*` presses (UTC, 2026-11-28):

| Time (UTC) | HA PTZ action |
| --- | --- |
| 20:25:12.175 | Pan left |
| 20:25:17.506 | Pan left |
| 20:25:26.200 | Pan right |
| 20:25:28.737 | Pan right |
| 20:33:17.056 | Pan right |
| 20:33:18.213 | Pan right |
| 20:33:23.542 | Pan left |
| 20:33:24.758 | Pan left |
| 20:33:29.495 | Tilt up |
| 20:33:34.640 | Tilt down |

## Limitations

- Only one camera of this model was tested; other hardware revisions and firmware versions remain unverified.
- No independently inspectable video, command acknowledgement or position feedback was supplied.
- Recorder events prove the buttons were pressed; the *owner's report of observed physical movement* is the PTZ evidence.
- The default stream quality for this model was not changed (HD, quality 2); streaming worked with it.

See also the [ip029a user report](PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md) and the [24 October 2026 recordings](PTZ_HARDWARE_VERIFICATION_2026-10-24.md).

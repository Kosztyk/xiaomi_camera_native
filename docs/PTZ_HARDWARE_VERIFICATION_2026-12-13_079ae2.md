# Xiaomi Smart Camera C701 (`chuangmi.camera.079ae2`) — owner hardware report, 2026-12-13

The owner visually confirmed movement on **two cameras**. The report was **not independently verified** through video or camera telemetry. The Home Assistant recorder timestamps identify the button presses. The owner supplied the movement observations.

## Environment

- Camera: **Xiaomi Smart Camera C701** (`chuangmi.camera.079ae2`), two units in one household.
- Camera firmware: `5.3.2_0827` (as reported by Xiaomi Home / MIoT, identical on both units).
- Xiaomi account region: **Europe (`de`)**.
- Home Assistant Core **2026.12.2** (Home Assistant OS, amd64).
- Xiaomi Camera Native **v0.3.19**, with `chuangmi.camera.079ae2` added to `EXPERIMENTAL_PAN_TILT_MODELS` and the per-camera opt-in enabled — the only local change to the motor path for this test.
- Transport: **`cs2+tcp`** (CS2 transport: Automatic; both units negotiated TCP).
- Source video: **H.265**; output mode **H.264** (720p). Quality: HD.
- No firmware change, no go2rtc involvement, no authentication change.

## Direct owner observations

| Test | Unit 1 | Unit 2 |
| --- | --- | --- |
| Video playback (camera entity and popup) | Works | Works |
| Pan left | Physical movement left confirmed | Physical movement left confirmed |
| Pan right | Physical movement right confirmed | Physical movement right confirmed |
| Tilt up | Physical movement up confirmed | Physical movement up confirmed |
| Tilt down | Physical movement down confirmed | Physical movement down confirmed |
| `pan_tilt_supported` / `pan_tilt_directions` | `true` / `left, right, up, down` | `true` / `left, right, up, down` |
| `pan_tilt_ready` | `true` | `true` |
| `last_ptz_error`, `last_error` after commands | `null`, `null` | `null`, `null` |

Home Assistant recorder timestamps of the `button.*` presses (UTC, 2026-12-13). Each row is one discrete step:

| Time (UTC) | Unit | HA PTZ action |
| --- | --- | --- |
| 11:50:29.938 | 1 | Pan right |
| 11:50:32.856 | 1 | Pan left |
| 11:50:34.247 | 1 | Tilt up |
| 11:50:35.764 | 1 | Tilt down |
| 11:51:45.376 | 2 | Pan right |
| 11:51:46.957 | 2 | Tilt up |
| 11:51:48.265 | 2 | Tilt down |
| 11:51:49.470 | 2 | Pan left |

## Limitations

- Two cameras were tested, and both ran the same firmware `5.3.2_0827`; other hardware revisions and firmware versions remain unverified.
- The integration does not verify application-level acknowledgements for the MISS `0x112` motor command. It [reads and discards command-channel responses](../custom_components/xiaomi_camera_native/protocol/miss.py) without matching them to a movement request. This test leaves the firmware's acknowledgement behavior undetermined.
- A `null` value for `last_ptz_error` means the integration detected no command error. Only the owner's visual observation confirmed that the camera moved.
- Only the discrete single-step MISS controls were tested. Continuous movement, zoom, presets, calibration and position feedback are not implemented.
- Default stream settings were unchanged for both cameras (HD, quality 2); streaming worked with them.

See also the [C22 report](PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md), the [ip029a report](PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md) and the [24 October 2026 recordings](PTZ_HARDWARE_VERIFICATION_2026-10-24.md).

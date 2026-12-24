# Xiaomi Smart Camera PTZ Version SE+ — owner report, 24 December 2026

[abonyi91 opened issue #13](https://github.com/Kosztyk/xiaomi_camera_native/issues/13) and [confirmed all four directions in a follow-up](https://github.com/Kosztyk/xiaomi_camera_native/issues/13#issuecomment-8040393036). The owner tested **one camera**. Video already worked in v0.3.22. The owner added `chuangmi.camera.026c02` to `PAN_TILT_MODELS` locally and restarted Home Assistant to enable the movement buttons.

## Test environment

| Setting | Owner's setup |
| --- | --- |
| Camera | Xiaomi Smart Camera PTZ Version SE+ (小米智能摄像机云台版SE+) |
| Model ID | `chuangmi.camera.026c02` |
| Firmware | `4.6.0_0445` |
| Xiaomi account region | China (`cn`) |
| Home Assistant | Core 2026.12.3, OS 18.4 (aarch64) |
| Transport | MISS over CS2/UDP (`cs2+udp`) |
| Video | H.265 source converted to H.264 at 720p |

## Observed movement

| Control | Owner's observation |
| --- | --- |
| Pan left and right | Both directions worked, about 20° per step on this unit. |
| Tilt up | The camera moved upwards. The image shifted down, with a smaller step than pan. |
| Tilt down | The camera moved down and returned to the starting position. |
| Popup D-pad | All four directions worked. |

The owner reported `pan_tilt_ready: true`, no `last_ptz_error` and zero reconnects during the test.

## Scope

These observations apply to the tested camera and firmware. The owner verified physical movement visually. The integration sends one MISS `0x112` command per press. It does not measure angles, read back motor position or verify an application-level acknowledgement. The reported step sizes are estimates. Other firmware versions and TCP were outside the reported test.

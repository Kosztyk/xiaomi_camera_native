# Mi 360° Camera (1080p) — owner report, 16 December 2026

[jeannot30-netizen reported in issue #12](https://github.com/Kosztyk/xiaomi_camera_native/issues/12) that the four Home Assistant movement buttons moved **one camera** in the expected directions. The owner added `chuangmi.camera.046a01` to `PAN_TILT_MODELS` and `TARGET_MODELS` in a local copy of Xiaomi Camera Native v0.3.21.

## Test environment

| Setting | Reported value |
| --- | --- |
| Camera | Mi 360° Camera (1080p), MJSXJ10CM |
| Model ID | `chuangmi.camera.046a01` |
| Firmware | `4.5.6_0448` |
| Xiaomi account region | Europe (`de`) |
| Home Assistant | Core 2026.12.2, OS 18.3, Home Assistant Green (aarch64) |
| Transport and source video | MISS over CS2/TCP (`cs2+tcp`), H.265/HEVC |

## Results and limitations

The owner saw the camera pan left and right and tilt up and down using the corresponding `button.*` entities. Movement also worked while a separate go2rtc viewer was streaming. Xiaomi Camera Native does not require that viewer.

The integration reported `pan_tilt_supported: true`, all four directions and `last_ptz_error: null`. A clear error field means the integration detected no command error. The integration does not match command responses to individual steps or read back the physical position.

The owner supplied the movement observations. They were not independently verified. The report did not cover the popup D-pad, UDP or other firmware versions. The camera quality setting was unspecified. HD (quality 2) remains the integration default for this model.

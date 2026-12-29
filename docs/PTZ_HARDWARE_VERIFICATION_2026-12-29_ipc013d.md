# Xiaomi Mijia Smart IP Camera H.265 1080P (CMSXJ13B)

On 29 December 2026, [smarg120 reported physical testing on one camera in PR #15](https://github.com/Kosztyk/xiaomi_camera_native/pull/15#issuecomment-8173856554).

| Item | Owner's setup |
| --- | --- |
| Xiaomi model ID | `chuangmi.camera.ipc013d` |
| Printed model | `CMSXJ13B` |
| Firmware | `4.3.4_0509` |
| Xiaomi region | Singapore (`sg`) |
| Home Assistant | `2026.12.4` |
| Transport | `cs2+tcp` |

The owner confirmed physical movement left, right, up and down using both Home Assistant buttons and the popup D-pad. They also tested a snapshot. Home Assistant reported `pan_tilt_supported: true`, `pan_tilt_ready: true` and zero reconnects. The last stream, PTZ and snapshot errors were all null.

The report covers the setup above. The owner did not specify video quality or whether they tested movement with the stream closed. Offline tests exercise the command path with an active stream and a temporary control connection.

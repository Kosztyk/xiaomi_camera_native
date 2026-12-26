# C700, CW100 Dual and AW300 — owner report, 26 December 2026

[mc2343 opened issue #14](https://github.com/Kosztyk/xiaomi_camera_native/issues/14) and shared a [tested fork](https://github.com/mc2343/xiaomi_camera_native/commit/41a106423f4a3a6cd29ea1d5b66c3bc3243ba0de). The owner reported stable operation on physical C700 and CW100 Dual cameras and successful use of the existing integration with an AW300.

| Camera | Owner's report | Scope in v0.3.24 |
| --- | --- | --- |
| C700 | The owner tested the pan and tilt changes. The report does not list individual directions or distinguish buttons from popup controls. | [`chuangmi.camera.081ae2`](https://home.miot-spec.com/en/spec/chuangmi.camera.081ae2) uses the existing MISS single-step commands for left, right, up and down. The integration does not verify motor acknowledgements or position. |
| CW100 Dual | The camera automatically produced two streams. | [`chuangmi.camera.075ae1`](https://home.miot-spec.com/en/spec/chuangmi.camera.075ae1) exposes two on-demand views with independent snapshots under one device. Both use the same video profile and optional alert polling. |
| AW300 | The owner reported that the existing integration worked smoothly. The report gives no model ID or separate snapshot result. | The [go2rtc camera list](https://github.com/AlexxIT/go2rtc/issues/1982) identifies the AW300 as [`mxiang.camera.mod13`](https://home.miot-spec.com/en/spec/mxiang.camera.mod13). The integration displays this name and uses its existing MISS/CS2 video support. |

The report omits firmware versions, Xiaomi account region, Home Assistant version and negotiated transport. It covers the contributor's setup. The reconnect fix in v0.3.24 was added after the report. [Offline validation](../VALIDATION.md#release-validation-0324)

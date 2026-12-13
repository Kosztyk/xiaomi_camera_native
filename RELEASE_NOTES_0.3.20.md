## Xiaomi Smart Camera C701 pan and tilt

The **Xiaomi Smart Camera C701** (`chuangmi.camera.079ae2`) now supports single-step pan and tilt. Use the four device buttons or the D-pad in the camera popup. The controls are enabled automatically, and you can use the device buttons without opening live video.

Thanks to [mcaptur](https://github.com/mcaptur) for [PR #10](https://github.com/Kosztyk/xiaomi_camera_native/pull/10) and the [hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.20/docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md). The owner visually confirmed all four directions on two C701 cameras running firmware `5.3.2_0827` with a Europe (`de`) account and CS2/TCP. The integration does not verify movement acknowledgements or report camera position.

## Upgrade

Update Xiaomi Camera Native through HACS and restart Home Assistant. For manual installation, extract the Home Assistant ZIP into `/config/` and restart. Keep your existing integration entry and camera settings.

Video streaming, authentication, Mi Home alerts and the optional horizontal controls for `ipc020` are unchanged.

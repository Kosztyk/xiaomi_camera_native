## Xiaomi Smart Camera PTZ support

Xiaomi Camera Native now supports **`chuangmi.camera.ipc019`** automatically. When Xiaomi selects TUTK, video streams directly over local UDP. Cameras offered CS2 continue to use your CS2 transport setting.

Open live view and wait for video. Use the popup D-pad or **Pan left**, **Pan right**, **Tilt up** and **Tilt down** on the device page. Each press sends one step on the active stream. The integration never retries a movement automatically.

### Upgrade

Update through HACS and restart Home Assistant. Keep your existing camera entry. The two experimental `ipc019` switches from v0.3.26b1 have been removed, and their previous values are ignored. Refresh the browser or reopen the Companion app if the controls are missing.

For a manual installation, extract `xiaomi_camera_native-v0.3.26-home-assistant.zip` into `/config/` and restart Home Assistant. The separate `ipc020` settings for TUTK and horizontal pan remain unchanged.

Thanks to [J3G0](https://github.com/J3G0) for [testing video](https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-8216944798) and [reporting working pan and tilt](https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-8217001104) on firmware `4.3.9_0445` over TUTK/25. [Setup, troubleshooting and hardware evidence](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.26/docs/IPC019.md)

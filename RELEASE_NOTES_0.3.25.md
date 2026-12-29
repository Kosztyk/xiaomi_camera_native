## Pan and tilt for the Xiaomi Mijia Smart IP Camera H.265 1080P

The **CMSXJ13B** (`chuangmi.camera.ipc013d`) now has **Pan Left**, **Pan Right**, **Tilt Up** and **Tilt Down** buttons in Home Assistant. The camera popup also shows a D-pad. Each press moves the camera one step.

If you already use this camera, update through HACS and restart Home Assistant. The controls appear automatically. Your existing camera entity and video settings stay in place. If the popup still shows the old controls, refresh the browser or reopen the Companion app.

Thanks to [smarg120](https://github.com/smarg120) for [PR #15](https://github.com/Kosztyk/xiaomi_camera_native/pull/15) and [testing all four directions](https://github.com/Kosztyk/xiaomi_camera_native/pull/15#issuecomment-8173856554) with both the buttons and D-pad. The owner reported zero reconnects on firmware `4.3.4_0509` over CS2/TCP. [Hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.25/docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md)

For a manual installation, extract `xiaomi_camera_native-v0.3.25-home-assistant.zip` into `/config/` and restart Home Assistant.

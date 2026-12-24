## Xiaomi Smart Camera PTZ Version SE+ pan and tilt

The **Xiaomi Smart Camera PTZ Version SE+** (`chuangmi.camera.026c02`) now has four movement buttons in Home Assistant and a D-pad in the camera popup. Each press moves the camera one step. The controls appear automatically after the update. Existing video settings stay in place.

Thanks to [abonyi91](https://github.com/abonyi91) for [testing all four directions and the popup D-pad](https://github.com/Kosztyk/xiaomi_camera_native/issues/13#issuecomment-8040393036). The owner tested firmware `4.6.0_0445` with a China account over CS2/UDP and reported zero reconnects during the test. [Hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.23/docs/PTZ_HARDWARE_VERIFICATION_2026-12-24_026c02.md)

## Upgrade

Update Xiaomi Camera Native through HACS and restart Home Assistant. For manual installation, extract `xiaomi_camera_native-v0.3.23-home-assistant.zip` into `/config/` and restart. Keep your existing integration entry. If you added the SE+ locally, the update includes that change.

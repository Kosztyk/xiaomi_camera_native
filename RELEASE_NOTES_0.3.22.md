## Mi 360° Camera (1080p) pan and tilt

The **Mi 360° Camera (1080p)** (MJSXJ10CM, `chuangmi.camera.046a01`) now has four movement buttons in Home Assistant and a D-pad in the camera popup. Each press moves the camera one step. The controls appear automatically after the update.

Your saved camera settings stay in place. The default for this model remains HD (quality 2).

Thanks to [jeannot30-netizen](https://github.com/jeannot30-netizen) for [issue #12](https://github.com/Kosztyk/xiaomi_camera_native/issues/12). The owner confirmed all four directions using the Home Assistant buttons on one camera running firmware `4.5.6_0448` over CS2/TCP. [Hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.22/docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_046a01.md)

## Upgrade

Update Xiaomi Camera Native through HACS and restart Home Assistant. For manual installation, extract `xiaomi_camera_native-v0.3.22-home-assistant.zip` into `/config/` and restart. Keep your existing integration entry.

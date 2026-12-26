## C700 controls, CW100 Dual streams and AW300 recognition

- **Xiaomi Smart Camera C700** (`chuangmi.camera.081ae2`) gains four movement buttons and a D-pad in the Home Assistant camera popup. Each press moves the camera one step.
- **Xiaomi Outdoor Camera CW100 Dual** (`chuangmi.camera.075ae1`) now shows **Lens 1** and **Lens 2** on one device. Each lens has its own live view and snapshots. Lens 1 keeps the original entity ID. Both lenses share camera settings and one set of optional Mi Home alerts.
- **Xiaomi Outdoor Camera AW300** (`mxiang.camera.mod13`) now appears by name and uses the existing video connection. The AW300 and CW100 Dual have no movement controls.

When the CW100 Dual changes IP address, a delayed connection from either lens can no longer overwrite the recovered address. Both lenses show the updated address in diagnostics.

Watching both lenses at once in H.264 mode runs two FFmpeg encoders. To reduce CPU use, lower the maximum H.264 height or select **Original** if your player supports the source codec.

Thanks to [mc2343](https://github.com/mc2343) for contributing the C700 and CW100 Dual changes and reporting AW300 compatibility in [issue #14](https://github.com/Kosztyk/xiaomi_camera_native/issues/14). [Camera report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.24/docs/CAMERA_REPORT_2026-12-26_issue_14.md)

## Upgrade

Update through HACS and restart Home Assistant. For manual installation, extract `xiaomi_camera_native-v0.3.24-home-assistant.zip` into `/config/` and restart. Keep your existing integration entry and settings. If the CW100 Dual is already selected, the second lens appears automatically.

# Xiaomi Camera Native v0.3.17

The **IMILAB C22** (`chuangmi.camera.060a02`) now gets **Pan left**, **Pan right**, **Tilt up** and **Tilt down** automatically. Kravets1996 contributed C22 support and the original round D-pad, and verified physical movement in all four directions on one camera running firmware `5.1.7_0370` with a Singapore account. [PR #8](https://github.com/Kosztyk/xiaomi_camera_native/pull/8) · [Hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.17/docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md)

### Camera popup

- The D-pad sits below the video on a roomy screen and floats over the picture when space is limited. Open its settings to choose a layout, adjust opacity or select a corner. You can also drag the floating pad.
- After 30 seconds of inactivity, tap the video or the restore button to bring the controls back. You can turn auto-hide off. Preferences are saved per camera in the current browser.
- The controls appear when their module loads into an already-open popup and follow dialog fullscreen. The opt-in `ipc020` keeps its compact left/right controls and requires a live session for pan.

### Update

Download **0.3.17** in HACS and restart Home Assistant. Reload the browser or reopen the Companion app, then open the camera from its device page. For manual installation, extract `xiaomi_camera_native-v0.3.17-home-assistant.zip` into the Home Assistant config directory.

### Known issue

Live snapshots returned HTTP 500 on one Home Assistant Core 2026.11.3 installation during beta testing. The cause on that installation is still unconfirmed. This release uses the snapshot implementation from 0.3.16. [Validation details](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.17/VALIDATION.md)

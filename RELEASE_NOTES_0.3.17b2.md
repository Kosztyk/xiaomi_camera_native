# Xiaomi Camera Native v0.3.17b2 — private beta

Based on the uploaded v0.3.16 source archive, the prior b1 adaptive UI patch and PR #8, commit `8b7ec1e0f5839664411a729c29ce41f766c6b27d`.

- IMILAB C22 (`chuangmi.camera.060a02`): four-direction MISS/CS2 PTZ enabled by default; model display name IMILAB C22. Default HD quality 2 unchanged. The PR owner reported all four directions moving physically on one camera (firmware 5.1.7_0370, Singapore region, HA 2026.11.3). The adaptive frontend has not yet been hardware-tested.
- Automatic movement controls below the video on roomy displays, floating on constrained viewports. Explicit Automatic / Floating overlay / Below video settings.
- Circular chevron D-pad, compact 2x2 on short video, compact 44px-high horizontal strip for ipc020. Each direction retains a 44x44 touch target. Unsupported directions stay hidden and legacy live-video readiness is enforced.
- Default 35% overlay background, at least 65% active; adjustable 15–80%. Show/hide, dedicated drag handle, four keyboard-accessible corner choices, clamped positioning and per-camera browser-local preferences.
- Preserve the native video player and leave a 44px playback-control clearance. If the available video rectangle is too small for safe touch targets, use below-video controls. Native video-only fullscreen (notably iOS) cannot show a sibling HTML overlay; exit native fullscreen for PTZ. The settings panel temporarily opens below the video for accessibility and legibility.
- Single-step service dispatch, busy guard and error handling retained; no new stream or backend protocol change apart from the C22 allowlist.
- Beta cache-busting version in manifest, constants and notice. No publishing workflow change, tag or remote release.

- Auto-hide defaults to enabled: after 30 seconds of inactivity collapse to a small restore button. Tap the image or restore button to reveal without issuing a command. Movement, dragging, settings and keyboard focus suspend auto-hide. The timer is not refreshed by HA state updates. Disable it in movement settings. Temporary hiding is not persisted.

## Installation

Back up `/config/custom_components/xiaomi_camera_native/`. Extract the integration-only ZIP into `/config/` or copy `custom_components/xiaomi_camera_native/` from the full repository archive into the existing `custom_components` directory. Restart HA, then fully reload the frontend. Roll back by restoring the backup and restarting. No configuration migration required.

## Validation scope

See VALIDATION.md and LOCAL_BETA_TEST_RESULTS.txt for local checks. Synthetic browser tests cannot establish native HA/mobile behavior or hardware movement. HACS and Hassfest were not run remotely; the stable release workflow remains pinned to 0.3.16.

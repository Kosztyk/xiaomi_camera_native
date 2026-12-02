# Xiaomi Camera Native 0.3.17b3

This private beta combines PR #8 and the b2 adaptive D-pad. If Home Assistant opens a camera before its controls finish loading, the D-pad now appears as soon as the module is ready. Dialog fullscreen follows the selected display mode across Home Assistant's shadow DOM. The popup also checks that the camera supplies at least one valid directional button.

The IMILAB C22 supports one step per press in all four directions. The original contributor verified physical movement on firmware `5.1.7_0370` with a Singapore account. The opt-in `ipc020` continues to provide horizontal pan during live video. [Contributor's hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md)

The display settings include automatic, floating and below-video placement, opacity, drag and four corner presets. After 30 seconds of inactivity the D-pad collapses to a restore button. Tap the image or the restore button to bring it back. A dashboard with a custom camera popup may implement its own movement controls.

## Installation

Back up the existing component. Extract the integration-only ZIP into the Home Assistant config directory so the manifest is at `/config/custom_components/xiaomi_camera_native/manifest.json`. Restart Home Assistant, then reload the browser or reopen the Companion app. Open a Xiaomi camera from its device page to check the native popup.

## Applying the follow-up to Git

The companion patch is relative to PR #8 at `8b7ec1e` merged onto `62b3056`. Once the PR is merged, run these commands from the repository root with the downloaded patch in the current directory.

```bash
git apply --check xiaomi_camera_native-v0.3.17b3-after-pr8.patch
git apply xiaomi_camera_native-v0.3.17b3-after-pr8.patch
```

The manifest identifies this build as `0.3.17b3`. The repository's automated publisher still targets stable version `0.3.16`. Local validation results and hardware coverage are recorded in [VALIDATION.md](VALIDATION.md).

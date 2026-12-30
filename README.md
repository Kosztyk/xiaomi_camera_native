<img width="256" height="256" alt="icon" src="https://github.com/user-attachments/assets/c3833052-52e9-4ef4-9595-f7bf21ac5f13" />

# Xiaomi Camera Native

**Direct Xiaomi camera streaming and pan/tilt controls for Home Assistant — without go2rtc.**

Xiaomi Camera Native streams compatible cameras to Home Assistant over the local network. Most cameras use **MISS over CS2**. The Xiaomi Smart Camera PTZ [ipc019](docs/IPC019.md) also supports automatic **MISS over TUTK LAN**. The IMILAB [ipc020](docs/IPC020.md) offers optional TUTK LAN streaming and horizontal pan.

**New in 0.3.26** — The Xiaomi Smart Camera PTZ (`chuangmi.camera.ipc019`) now supports streaming and all four movement directions without experimental settings. Open live view to use the device buttons or popup D-pad. Thanks to [J3G0 for testing the camera in Home Assistant](https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-8217990122). [Release notes](RELEASE_NOTES_0.3.26.md)

**0.3.25** — The Xiaomi Mijia Smart IP Camera H.265 1080P (CMSXJ13B, `chuangmi.camera.ipc013d`) now has four movement buttons and a D-pad in the camera popup. Thanks to [smarg120 for contributing and testing the controls](https://github.com/Kosztyk/xiaomi_camera_native/pull/15#issuecomment-8173856554). [Release notes](RELEASE_NOTES_0.3.25.md)

**0.3.24** — The C700 gains pan and tilt controls, the [CW100 Dual](#use-both-cw100-dual-lenses) provides a separate view for each lens, and the AW300 appears by name. Thanks to [mc2343 for the contribution and hardware feedback](https://github.com/Kosztyk/xiaomi_camera_native/issues/14). [Release notes](RELEASE_NOTES_0.3.24.md)

**0.3.23** — The Xiaomi Smart Camera PTZ Version SE+ (`chuangmi.camera.026c02`) now has four movement buttons and a popup D-pad. Thanks to [abonyi91 for testing all four directions](https://github.com/Kosztyk/xiaomi_camera_native/issues/13#issuecomment-8040393036). [Release notes](RELEASE_NOTES_0.3.23.md)

**0.3.22** — The Mi 360° Camera (1080p) now has four movement buttons and a D-pad in the camera popup. Thanks to [jeannot30-netizen for testing the camera in issue #12](https://github.com/Kosztyk/xiaomi_camera_native/issues/12). [Release notes](RELEASE_NOTES_0.3.22.md)

**0.3.21** — The Xiaomi Smart Camera C300 (`xiaomi.camera.c01a01`) gains four movement buttons and a popup D-pad. Camera quality defaults to Automatic, and selecting HD requests quality 3. Thanks to [WDvZ for PR #11](https://github.com/Kosztyk/xiaomi_camera_native/pull/11). [Release notes](RELEASE_NOTES_0.3.21.md)

**0.3.20** — The Xiaomi Smart Camera C701 now has four single-step movement buttons and a D-pad in the camera popup. No opt-in is required. Thanks to [mcaptur for PR #10](https://github.com/Kosztyk/xiaomi_camera_native/pull/10). [Release notes](RELEASE_NOTES_0.3.20.md)

**0.3.19** — Optional [Mi Home alerts](#motion-and-person-alerts), safer account authentication and improved stream cleanup. Thanks to [victorpre for PR #9](https://github.com/Kosztyk/xiaomi_camera_native/pull/9). [Release notes](RELEASE_NOTES_0.3.19.md)

**0.3.18** — A closed player or timed-out snapshot now releases its camera subscription even when video has stalled. Other open viewers can continue watching. [0.3.18 release notes](RELEASE_NOTES_0.3.18.md)

Version 0.3.17 added four movement buttons for the IMILAB C22 and an adaptive D-pad for supported cameras. It hides after 30 seconds of inactivity. Tap the picture or the restore button to bring it back. [0.3.17 release notes](RELEASE_NOTES_0.3.17.md)

Camera compatibility depends on model and firmware. The table below lists the controls and default quality for each supported model ID. [Validation details](VALIDATION.md)

## Features

- Local video over CS2/UDP or CS2/TCP, plus TUTK/UDP automatically on `ipc019` when selected by Xiaomi and optionally on `ipc020`.
- Xiaomi account login, region selection, camera discovery and selection.
- Password login with CAPTCHA and email/SMS verification handling, or reuse of an existing Mi Home account credential.
- H.264 compatibility output through Home Assistant's FFmpeg, with configurable maximum resolution.
- Original H.264/H.265 video output without transcoding.
- A normal Home Assistant stream source for live view and snapshots.
- Single-step movement in four directions on supported CS2 cameras and `ipc019`, plus optional **left/right** on `ipc020`.
- Adaptive circular movement controls below the video or floating over it on constrained displays; configurable opacity, drag positioning and 30-second auto-hide with tap-to-reveal.
- Optional **Motion** and **Person** sensors and a **Last alert** time from the camera's Mi Home alerts.
- One shared video connection and, when required, one encoder per active lens.
- On-demand streaming, idle disconnection, bounded reconnection attempts and credential-safe diagnostics.

No go2rtc process, bridge container, add-on or Xiaomi native SDK is required by this integration.

## Camera compatibility

| Camera | Model | Transport | Movement | Default quality |
| --- | --- | --- | --- | --- |
| Mi 360° Camera (1080p) – MJSXJ10CM | `chuangmi.camera.046a01` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Mi 360 Home Security Camera 2K | `chuangmi.camera.029a02` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Mi 360 Home Security Camera 2K Pro | `chuangmi.camera.021a04` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Smart Camera PTZ Version SE+ (China) | `chuangmi.camera.026c02` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Smart Camera PTZ Version 2K (China) | `chuangmi.camera.ip029a` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Smart Camera C200 | `chuangmi.camera.046c04` | MISS/CS2 | Left, right, up, down | HD, quality 3 |
| Xiaomi Smart Camera C300 | `xiaomi.camera.c01a01` | MISS/CS2 | Left, right, up, down | Automatic, quality 0 |
| Xiaomi Smart Camera C301 | `mxiang.camera.c301` | MISS/CS2 | Left, right, up, down | Automatic, quality 0 |
| Xiaomi Mijia Smart IP Camera H.265 1080P (CMSXJ13B) | `chuangmi.camera.ipc013d` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| IMILAB C22 | `chuangmi.camera.060a02` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Smart Camera C700 | `chuangmi.camera.081ae2` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Smart Camera C701 | `chuangmi.camera.079ae2` | MISS/CS2 | Left, right, up, down | HD, quality 2 |
| Xiaomi Outdoor Camera CW100 Dual | `chuangmi.camera.075ae1` | MISS/CS2 | None, two video entities | HD, quality 2 |
| Xiaomi Outdoor Camera AW300 | `mxiang.camera.mod13` | MISS/CS2 | None | HD, quality 2 |
| [Xiaomi Smart Camera PTZ](docs/IPC019.md) | `chuangmi.camera.ipc019` | Automatic MISS/TUTK over UDP or MISS/CS2 | Left, right, up, down during live video | HD, quality 2 |
| IMILAB outdoor PTZ (China) | `chuangmi.camera.ipc020` | TUTK/UDP, opt-in | Left and right, opt-in and live-only | HD |

The integration creates movement buttons automatically for the CS2 models with directions listed above and for `ipc019`. The C700 controls apply only to `chuangmi.camera.081ae2`. The CW100 Dual and AW300 have no movement controls. [Contributor report and model ID sources](docs/CAMERA_REPORT_2026-12-26_issue_14.md)

On one `ipc019` running firmware `4.3.9_0445`, J3G0 confirmed physical movement in all four directions using both the popup D-pad and the device page buttons. Snapshots updated correctly, live view resumed after about a minute idle, and H.265 video over TUTK/25 stayed smooth for about 12 minutes. [Hardware test on v0.3.26b1](docs/IPC019.md#hardware-verification)

The [CMSXJ13B owner](docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md) confirmed physical movement in all four directions using the buttons and popup D-pad on firmware `4.3.4_0509` over CS2/TCP.

The 2K Pro owner confirmed all four directions from the device buttons and the popup using a Europe (`de`) account on Home Assistant Core 2026.11.3. [Issue #7 field report](https://github.com/Kosztyk/xiaomi_camera_native/issues/7)

The SE+ owner confirmed all four directions and the popup D-pad on firmware `4.6.0_0445` with a China (`cn`) account. The camera streamed H.265 over CS2/UDP with H.264 output at 720p. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-24_026c02.md)

The MJSXJ10CM owner confirmed left, right, up and down movement using the Home Assistant buttons on firmware `4.5.6_0448` over CS2/TCP. The test used a Europe (`de`) account and Home Assistant Green. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_046a01.md)

Kravets1996 contributed the C22 support and original round D-pad, and confirmed physical movement in all four directions on one C22 with firmware `5.1.7_0370`, a Singapore account and Home Assistant Core 2026.11.3. The test used CS2/TCP and H.265 video converted to H.264 at 720p. [PR #8](https://github.com/Kosztyk/xiaomi_camera_native/pull/8) · [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md)

Two Xiaomi Smart Camera C701 units (`chuangmi.camera.079ae2`) were tested on firmware `5.3.2_0827` with a Europe (`de`) account and Home Assistant Core 2026.12.2. The owner visually confirmed movement in all four directions using the device buttons on both cameras. Both used CS2/TCP with H.265 video converted to H.264 at 720p. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md)

One Xiaomi Smart Camera C300 (`xiaomi.camera.c01a01`) was tested with a Singapore (`sg`) account on Home Assistant Core 2026.12.2 (Raspberry Pi 3 Container). The owner visually confirmed movement in all four directions using the popup D-pad while streaming with `Automatic` quality (`0`), explicit `CS2 transport: TCP` (`cs2+tcp`), and `Video output: Original` (H.265 pass-through without FFmpeg transcoding). [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md)

For `ipc020`, the tester confirmed H.265 source video, H.264 output, and physical left/right movement with both the device buttons and the popup on firmware `4.0.9_0102` using `v0.3.14b5`. The camera uses the same two directions in Mi Home. [ipc020 hardware evidence](docs/IPC020.md#hardware-verification)

Other MISS/CS2 models may stream video. Movement controls require a supported model.

## Requirements

- Cameras already paired with your Xiaomi account in Xiaomi Home/Mi Home.
- Home Assistant able to reach the cameras over the local network.
- Internet access for Xiaomi account authentication and fresh camera session keys.
- FFmpeg available to Home Assistant, including the `libx264` encoder for H.264 output.

The documented minimum baseline is **Home Assistant 2025.3.0**. Initial live streaming diagnostics were checked on Home Assistant 2026.10.2; not every Home Assistant version has been tested. The integration loads the standard `camera`, `ffmpeg`, `frontend` and `stream` dependencies automatically.

## Installation

### HACS installation (recommended)

1. Open **HACS** in Home Assistant and search the default catalog for **Xiaomi Camera Native**.
2. Open the listing and select **Download**.
3. Restart Home Assistant, then [configure the integration](#configure-in-home-assistant).

### Manual installation

1. Download the asset ending in `-home-assistant.zip` from the [GitHub release](https://github.com/Kosztyk/xiaomi_camera_native/releases/latest).
2. Extract it into your Home Assistant configuration directory. The manifest belongs at `/config/custom_components/xiaomi_camera_native/manifest.json`. If you downloaded GitHub's source ZIP, copy its `custom_components/xiaomi_camera_native` directory into `/config/custom_components/`.
3. Restart Home Assistant and reload the browser or reopen the Companion app. For a first installation, [configure the integration](#configure-in-home-assistant).

### Configure in Home Assistant

1. Go to **Settings → Devices & services → Add integration** and select **Xiaomi Camera Native**.
2. Sign in, select the same region used in Xiaomi Home/Mi Home, and choose your cameras.
3. Refresh your browser after setup so the camera pop-up controls can load. Use a hard refresh if necessary, or fully close and reopen the Home Assistant Companion app.

No YAML configuration or manual dashboard resource registration is required.

### Remove a camera / Rediscover

Open **Settings → Devices & services → Xiaomi Camera Native → Configure →
Rediscover**, then **deselect** any cameras you no longer want and save.
The integration reloads with the selected cameras and removes the deselected
camera's Home Assistant device record and its camera/PTZ entity records.
Previous camera-specific streaming/PTZ options for removed cameras are also cleared.

The cleanup also runs after a successful integration restart/reload, fixing
empty camera devices left behind by older releases (for example, "Outdoor Garage").
If an orphan remains, open its device page and choose **Delete device**:
v0.3.13 supports deletion of orphaned Xiaomi camera devices. A **currently
selected** camera cannot be deleted that way; deselect it in Rediscover first.
A camera still visible in the Mi Home account may appear in the Rediscover list,
but will not be re-added until explicitly selected.

### Account and region

Choose the region where the cameras are registered:

| Region | Code |
| --- | --- |
| China | `cn` |
| Europe | `de` |
| India | `i2` |
| Russia | `ru` |
| Singapore | `sg` |
| United States | `us` |

For a European Mi Home account, select **Europe (`de`)**, and for a South African account select **Singapore (`sg`)**. Selecting another region can result in an empty or incomplete camera list.

You can also select **Use an existing Mi Home account credential** and supply your numeric Xiaomi account ID and account **passToken**. If migrating from go2rtc, this is the account credential under its `xiaomi:` configuration section. It is different from an individual camera's 32-character device token.

The password is used only during interactive login. Home Assistant stores the reusable account credential and completed authentication session so the integration can reconnect.

## Camera options

Open **Settings → Devices & services → Xiaomi Camera Native → Options → Configure a camera**.

| Option | Default | Purpose |
| --- | --- | --- |
| Camera IPv4 address | Discovered address | Local address used to connect to the camera. |
| Enable Mi Home cloud alerts | Off | Add Motion, Person and Last alert for this camera. |
| Alert polling interval | 30 seconds | Choose 30–300 seconds. Only applies when alerts are enabled. |
| Automatically update camera IP | Enabled | Recover a changed address from matching router trackers or Xiaomi cloud discovery, and save it after a successful connection. |
| CS2 transport | Automatic | Accept the camera's negotiated UDP or TCP transport; manual choices are also available. |
| Camera quality | Automatic for C300 and C301, HD for other models | On the C300 (`xiaomi.camera.c01a01`), Automatic requests quality 0 and HD requests quality 3. Explicit numeric choices keep their selected value. |
| Video output | H.264 | Convert to H.264, or preserve the original encoded video. |
| Maximum H.264 height | 720p | Choose 360p, 720p, 1080p or 2160p. |
| Disconnect after no viewers | 30 seconds | Idle timeout, configurable from 10 to 300 seconds. |
| Use TUTK LAN transport (ipc020) | Off | Connect to the IMILAB `ipc020` over direct LAN UDP. |
| Enable horizontal pan (ipc020) | Off | Create Left and Right buttons when TUTK is enabled. Pan becomes ready after live video arrives. |

The options menu also provides **Discover and select cameras** to update the camera selection. Existing camera entity IDs are retained for cameras that remain selected.

### Use both CW100 Dual lenses

Select the CW100 Dual once. Home Assistant creates **Lens 1** and **Lens 2** under the same device. If the camera was already selected, Lens 1 keeps the existing entity ID, so dashboards and automations continue to work. Add Lens 2 to a dashboard to see the second view.

Each lens starts on demand and has its own live view, snapshots and idle timer. Both lenses share the camera's video settings and IP address. If you enable Mi Home alerts, the integration polls once per interval for both lenses and exposes one set of alert entities.

Watching both lenses in **H.264** mode runs two FFmpeg encoders. On a busy host, lower the maximum H.264 height or choose **Original** if your player supports the camera's codec.

### Set up the Xiaomi Smart Camera PTZ ipc019

Select the camera during setup, or keep the existing entry when upgrading. Xiaomi chooses the transport for each session. If Xiaomi selects TUTK, the integration connects over local UDP automatically. The **CS2 transport** preference applies only to CS2 sessions.

Both `ipc019` beta switches have been removed. Their saved values are ignored, even when previously off. Open live view and wait for `pan_tilt_ready` to become true before moving the camera. [Setup and troubleshooting](docs/IPC019.md)

### Set up the IMILAB ipc020

1. Add the camera from its Mi Home account region. The tested region was **China (`cn`)**.
2. In **Configure a camera**, choose the `ipc020` and turn on **Use TUTK LAN transport (ipc020)**. Start with **HD** and **H.264** to match the tested setup.
3. To use movement controls, turn on **Enable horizontal pan (ipc020)**. Save and open the camera in a fresh browser tab after upgrading.
4. Wait for live video. The popup offers only Left and Right, and the integration accepts presses once `pan_tilt_ready` becomes true.

These legacy TUTK settings are specific to the `ipc020`. [Full setup and troubleshooting](docs/IPC020.md)

### H.264 output and CPU use

The default output is **H.264 with a maximum height of 720 pixels**. FFmpeg converts the camera video on the Home Assistant host, using `libx264`. Higher output resolutions increase CPU usage while a stream is active.

The height setting is an upper limit: the integration does not upscale a smaller camera image. Selecting 2160p therefore does not turn a lower-resolution camera into a 4K camera.

Select **Original** to retain the camera's encoded H.264 or H.265 video without transcoding. In this mode, the maximum-height setting is ignored. H.265 playback depends on the browser and device.

A camera's `source_codec` attribute describes its incoming video. Seeing `H.265` there while **H.264** output is selected is expected.

Hardware-accelerated transcoding is not implemented.

## Pan and tilt controls

### While watching video

Open the camera's standard Home Assistant popup. In **Automatic** mode the circular D-pad sits below the video on roomy screens, and floats over the video when space is limited. The `ipc020` uses a compact horizontal pad with only Left and Right when horizontal pan is enabled.

- Use the movement settings button to select Automatic, Floating overlay, or Below video; adjust overlay opacity (15–80%, default 35%) or choose a corner.
- Drag the dedicated handle to reposition the floating controls. Preferences are remembered per camera in the current browser.
- After 30 seconds without interaction the D-pad collapses to a small restore button. Tap the video away from native controls, or press that restore button, to reveal it. Tapping the video never sends a motor command. Camera state updates alone do not extend the timer.
- Active movement, dragging, open settings and keyboard focus prevent automatic hiding. The timer restarts after interaction. Disable auto-hide in movement settings if desired.
- The native player remains in place; the overlay reserves the bottom 44 pixels for playback controls. If there is insufficient space for 44-pixel touch targets, controls fall back below video. Native video-only fullscreen (including iOS) may not display HTML overlays; exit that fullscreen mode to access PTZ.
- Manual hide/show remains available. The temporary inactivity hide is not saved across popup sessions. Settings may temporarily display below the video.

Each press sends **one movement step**. The current video player stays in place, and the controls use the same button entities available on the camera's device page.

The controls attach automatically, including when a camera popup is already open as the module loads. To check the D-pad after upgrading, open the camera entity from its device page. A dashboard with a custom camera popup can display its own movement buttons.

1. Restart Home Assistant and refresh the browser page.
2. Try a hard refresh or fully reopen the Companion app.
3. Confirm that you opened a `camera.*` entity from **Xiaomi Camera Native**.
4. Confirm that the camera's movement button entities are enabled.

The pop-up enhancement follows Home Assistant's current camera dialog structure. A future frontend change may require an update to the helper. The separate device buttons remain available if the helper cannot attach.

### Device buttons and automations

The `ipc019` and supported CS2 pan and tilt cameras expose four `button.*` entities.

- **Pan left**
- **Pan right**
- **Tilt up**
- **Tilt down**

The `ipc020` provides **Pan left** and **Pan right** after both options are enabled. An upgrade removes old `ipc020` tilt entities created by early betas. Find the current entity IDs on the camera's device page. The standard `button.press` action can target them, and the popup resolves renamed buttons through the entity registry.

The `ipc019` requires live video on both TUTK and CS2. Each press sends one command on the current video connection. The integration never retries a movement automatically. A successful write cannot confirm physical movement. [Setup and hardware results](docs/IPC019.md)

Other CS2 pan and tilt cameras reuse an active MISS connection. When one of these cameras is idle, the integration opens a brief control-only connection and closes it after the step. The `ipc020` uses the current TUTK video session for horizontal pan and requires `pan_tilt_ready` before sending a command.

Overlapping presses are rejected instead of queued. Movement commands are not automatically replayed on a new connection after a failure, because the camera may already have moved.

These controls perform discrete steps. Continuous movement, zoom, calibration, presets and position feedback are not implemented.

### Chinese `ip029a` model — verified PTZ support (12 November 2026)

1. Sign in to the Xiaomi account region where the camera is registered (the reported test used **China, `cn`**).
2. Choose `chuangmi.camera.ip029a`. The four PTZ `button.*` entities are created automatically; **there is no experimental pan/tilt switch to enable** since v0.3.12.
3. To match the tested playback setup, begin with **CS2 transport: Automatic** (the confirmed negotiated transport was UDP) and **Video output: H.264**. The tested source codec was **H.265**.
4. Open the native camera entity and try single movement presses in a clear, safe area. The buttons send discrete steps; no calibration, presets or position feedback are implemented.
5. If a camera revision behaves differently, report the model, firmware, region, transport, playback and physical PTZ result, along with sanitized `pan_tilt_supported` and `last_ptz_error` diagnostics. Do not post Xiaomi credentials or camera keys.

**Scope of evidence:** One `ip029a` camera was physically tested for left, right, up and down movement on integration v0.3.11 with Home Assistant 2026.11.1. A second `ip029a` camera streamed successfully but its motors were not tested. This is a user report, not a video recording independently reviewed by maintainers. [Full report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md).

### Physical motor verification (24 October 2026)

The owner tested **Mi 360 2K / `chuangmi.camera.029a02`**, **C200 / `chuangmi.camera.046c04`**, and **C301 / `mxiang.camera.c301`** with Xiaomi Camera Native v0.3.8. The screen recordings show changes in the camera scene alongside native PTZ button presses. The Home Assistant recorder independently logged matching left/right/up/down events. The CS2 motor command is the same in v0.3.14. [Model-specific report](docs/PTZ_HARDWARE_VERIFICATION_2026-10-24.md) · [Published recordings](https://github.com/hacs/default/pull/12439#issuecomment-6388692080)

## HomeKit

The integration provides a standard camera stream source that can be used by Home Assistant's [HomeKit Bridge](https://www.home-assistant.io/integrations/homekit/).

Keep this integration's output set to **H.264**. In HomeKit Bridge options, select the camera under **Cameras that support native H.264 streams** to allow forwarding without another video encode; the YAML equivalent is `video_codec: copy`.

Select the native camera entity when exposing it to HomeKit. Audio is unavailable in this release. The movement controls do not appear inside Apple's camera interface, and HomeKit Bridge does not support HomeKit Secure Video recording.

End-to-end playback in Apple Home has not been verified by this project.

## How streaming works

Xiaomi's cloud supplies authentication and per-connection credentials. The integration connects over the LAN to receive video. The `ipc019` uses signed MISS authentication over TUTK or CS2. The `ipc020` uses its own legacy provisioning flow. The integration refreshes an expired Xiaomi service token once and retries the camera credential request.

The video is packaged as MPEG-TS, optionally converted to H.264, and served to Home Assistant through an in-process endpoint bound to **127.0.0.1**. Home Assistant's built-in `stream` integration handles HLS playback.

Viewers and snapshots of the same lens share a session. The connection closes after the configured idle timeout when there are no consumers. A live dashboard card, a preloaded stream or another playback client can keep it active.

CS2 starts on camera UDP port **32108**, then uses the negotiated UDP or TCP port. TUTK starts on camera UDP port **32761** and uses the peer selected during the handshake.

**Local video does not mean fully offline operation:** Xiaomi's cloud is still required when authenticating or obtaining fresh connection keys.

## Diagnostics and troubleshooting

Camera attributes include:

| Attribute | Meaning |
| --- | --- |
| `channel` | CW100 Dual lens number, 1 or 2. Also included in the downloaded diagnostics. |
| `connection_status` | Idle, connecting, streaming, reconnecting or error. |
| `transport` | The negotiated transport, such as `cs2+udp`, `cs2+tcp` or `tutk+udp`. |
| `miss_vendor` | Transport offered by Xiaomi for `ipc019`. |
| `miss_tutk_stage`, `miss_tutk_sdk` | TUTK connection stage and protocol version on `ipc019`. |
| `miss_tutk_dropped_packets`, `miss_tutk_malformed_packets` | TUTK packet counters on `ipc019`. |
| `source_codec` | Incoming H.264 or H.265 video codec. |
| `video_mode` | Configured H.264 or Original output mode. |
| `frames_received` | Decrypted source frame count. |
| `reconnects` | Reconnection attempts. |
| `last_error` | Latest video-session error. |
| `pan_tilt_supported` | Whether any movement controls are enabled for this camera. |
| `pan_tilt_directions` | Directions exposed by the camera's device buttons and popup. |
| `pan_tilt_ready` | Whether a movement command is allowed now. For `ipc019` and `ipc020`, the current session must be streaming. |
| `pan_tilt_experimental` | Compatibility attribute for the `ipc020` horizontal-pan opt-in. |
| `last_ptz_error` | Latest movement-command error. |
| `ip_address` | Current local camera address. |
| `auto_update_ip` | Whether automatic address recovery is enabled. |
| `address_source` | Configured address, matching router tracker, or Xiaomi cloud discovery. |
| `address_updates` | Number of address changes accepted after a successful connection. |

`idle` is normal when nobody is watching. A nonzero source frame count confirms video reception, but does not by itself prove that a browser decoded the output.

| Symptom | Checks |
| --- | --- |
| No cameras discovered | Confirm the account, region and Mi Home device ownership. |
| Authentication failure | Reauthenticate the integration; check the missing field names in the error without sharing their values. |
| Xiaomi cloud HTTP 426 during setup | Update to v0.3.15 or later and restart Home Assistant. Home Assistant can retry the session refresh after a temporary login or API failure. Include the account region and setup error if the issue persists. |
| CS2 handshake timeout | Check the camera address, LAN reachability and transport. Close competing camera viewers during the first test. |
| `ipc019` reports a transport error | Check `miss_vendor` and `miss_tutk_stage`. For a LAN discovery timeout, check the camera address and local UDP connectivity from Home Assistant. [Troubleshooting](docs/IPC019.md#troubleshooting) |
| `ipc020` provisioning fails with code `-6` | Enable **Use TUTK LAN transport (ipc020)**. See the [ipc020 guide](docs/IPC020.md#troubleshooting) for the next diagnostic fields. |
| Missing or poor-quality C200 video | Try HD or explicit Quality 3. |
| C300 or C301 does not produce video | Start with **Automatic** camera quality. If your C300 has **Quality 2** saved, switch to **Automatic** or **HD**. If the UDP stream stalls, select **TCP** under CS2 transport. |
| Snapshot returns HTTP 500 | Check `last_snapshot_error`. If it says the snapshot timed out, open live view and retry once `frames_received` advances. A successful snapshot clears the error. If the camera is reconnecting, check the session log for a CS2 handshake timeout or a camera credential rejection. |
| H.264 conversion fails | Confirm FFmpeg includes `libx264`, or try Original output. |
| High CPU usage | Lower the H.264 height, close unused live views, or use Original when your playback client supports it. |
| Movement controls report an error | Check `last_ptz_error`, camera reachability and account authentication. |

When reporting an issue, include the camera model, firmware, Home Assistant version, integration version, chosen transport/output mode, and relevant sanitized logs or integration diagnostics.

## Motion and person alerts

Enable home monitoring in Mi Home and verify that the camera produces alerts. In Home Assistant open **Settings → Devices & services → Xiaomi Camera Native → Configure → Configure a camera**, choose the camera and turn on **Enable Mi Home cloud alerts**. Save and wait for the first successful read. Repeat for each camera you want to monitor.

| Entity | Behavior |
|---|---|
| Motion | Turns on for 90 seconds for recognized motion or person events, including `ObjectMotion` and `PeopleMotion`. |
| Person | Turns on independently for 90 seconds for recognized person or face tags, including `PeopleMotion` and `Face`. A motion-only event cannot clear it early. |
| Last alert | Shows the latest known event timestamp, with `event_type` and `person` attributes. It stays unknown until an event is found. Unrecognized tags remain visible here without activating the binary sensors. |

The first successful read sets the starting point for each camera. Historical events update Last alert without activating either sensor. Each subsequent read examines up to 20 events from the past 24 hours. A detection must be newer than the first successful query and younger than 90 seconds or twice the polling interval, whichever is longer. A batch that includes or advances the latest timestamp can also supply delayed detections. Entirely older responses cannot introduce unseen history. Recent events can gain a person classification later. Duplicate events do not extend timers. A new matching alert restarts its own timer.

Polling is off by default. When enabled it continues even with video closed. At 30 seconds this can mean about 2,880 alert requests per camera per day. Increasing the interval reduces traffic and increases delay. Mi Home's own alert interval and cloud delivery also affect detection. The hardware compatibility table covers video and movement. Alert support depends on the camera and account.

During a failed read the affected camera's alert entities become unavailable and active timers clear. Retries slow down to at most 15 minutes apart. Normal polling resumes on success. An alert access denial does not force an account login. To stop requests, switch off cloud alerts in the camera options.

### Troubleshooting alerts

- **Last alert is unknown** — Check for events in Mi Home during the past 24 hours, the monitoring schedule, selected Xiaomi region and camera permissions. A successful empty read leaves both binary sensors off.
- **Motion works but Person stays off** — Inspect the `event_type` attribute. A plain `ObjectMotion` event carries no person classification. Report unexpected tags with the model and region.
- **Alert entities are unavailable** — Check the integration log for permission, authentication or connectivity errors. Existing entities may remain unavailable if you turned off cloud alerts.

## Privacy and credentials

- Video travels from the camera to Home Assistant over the LAN; this integration does not proxy it through a go2rtc server.
- Home Assistant stores the Xiaomi account credential. Per-connection TUTK credentials stay in memory. Integration diagnostics omit credentials and media endpoint tokens.
- Xiaomi login challenges require HTTPS on the account host. Callback redirects are validated at every hop. Login responses are limited to 1 MiB and signed cloud responses to 8 MiB.
- Signed Xiaomi API requests reject redirects. Requested snapshots are limited to 4,096 pixels per side and 8,847,360 pixels total.
- The internal media endpoint uses a random port and per-start secret and is bound to the loopback interface.
- Treat Home Assistant configuration storage and backups as sensitive. Do not publish passTokens, session keys, endpoint secrets or complete configuration dumps in issues.

## Current limitations

- No audio or two-way talk.
- No zoom, continuous PTZ, presets, calibration or position feedback.
- No SD-card playback. Motion alerts come from the cloud, not directly from the camera.
- No hardware transcoding or independent WebRTC server.
- TUTK support is limited to direct LAN access for `chuangmi.camera.ipc020` and `chuangmi.camera.ipc019`. Other supported cameras use MISS/CS2.
- Cloud access remains necessary for connection provisioning.
- Camera firmware and Home Assistant frontend compatibility require further testing.

## Development and testing

Run from the repository root with Python 3.12 or later:

```bash
python3 tools/validate_package.py
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components
node --test tests/test_ipc020_frontend.js
```

The suite covers packaging, translations, device cleanup, stream recovery, and movement controls. Install `aiohttp` to include the loopback HTTP disconnect tests. With Playwright and Chromium installed, run `python3 tests/ptz_browser_check.py` to exercise popup layout, fullscreen, touch and auto-hide. GitHub Actions installs the HTTP test dependency and runs HACS and Hassfest. [Test scope and hardware results](VALIDATION.md)

## Credits and license

Developed by **Kosztyk**.

The Xiaomi cloud, MISS/CS2 and TUTK protocol implementations adapt work from [AlexxIT/go2rtc](https://github.com/AlexxIT/go2rtc) under its MIT license. The CS2 motor-command reference is [go2rtc PR #2531](https://github.com/AlexxIT/go2rtc/pull/2531).

Original copyright and permission notices are preserved in [LICENSE](License) and [NOTICE](custom_components/xiaomi_camera_native/NOTICE). go2rtc itself and Xiaomi's closed-source SDK are not bundled or executed by this integration.

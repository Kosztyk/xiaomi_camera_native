# Xiaomi Camera Native — validation status

This document distinguishes packaging checks from functional hardware testing.

## Release validation (0.3.26)

The Xiaomi Smart Camera PTZ (`chuangmi.camera.ipc019`) now uses the transport offered by Xiaomi and exposes movement controls by default. Regression tests cover fresh installations, all four combinations of saved beta settings, preservation of existing camera preferences and isolation of the `ipc020` options. [Release notes](RELEASE_NOTES_0.3.26.md)

Offline tests cover model and option isolation, Xiaomi vendor selection, signed MISS login, login rejection, reordered UDP media fragments, live-only controls, connection loss, and one-shot commands on CS2 and TUTK. The TUTK/25 loopback peer uses synthetic frames. A separate local video test runs the integration's media codec and FFmpeg pipeline with a synthetic 720p H.265 frame, H.264 output, a JPEG snapshot and four distinct motor requests.

Run `python -m unittest discover -s tests`, `node --test tests/test_ipc020_frontend.js` and `python tools/validate_package.py`. Use `python tools/smoke_ipc019.py` for the additional loopback video test with FFmpeg (libx265 and libx264), aiohttp and cryptography installed.

In a [physical test on v0.3.26b1](https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-8217990122), J3G0 confirmed all four directions using the popup D-pad and device buttons, snapshot updates, playback after an idle period and smooth streaming for about 12 minutes. The beta required two switches. Stable v0.3.26 enables these features automatically.

## Release validation (0.3.25)

For the CMSXJ13B (`chuangmi.camera.ipc013d`), offline tests exercise all four single-step MISS commands with an active stream and a temporary control connection. They check that HD requests quality 2, the default transport remains Automatic and similar model IDs do not gain controls. Each verified model now has an explicit link to its hardware evidence in the regression suite. [Owner report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md) · [Release notes](RELEASE_NOTES_0.3.25.md)

## Release validation (0.3.24)

Offline tests cover C700 single-step controls with live and temporary connections, the two CW100 Dual media requests, shared settings and a single alert poller. Reconnection tests simulate an IP change while the other lens is still connecting. Both lenses must retain the newer address and report consistent address information. The CW100 Dual and AW300 expose no movement controls. [Release notes](RELEASE_NOTES_0.3.24.md)

Local checks on 26 December 2026 passed all 151 Python tests on Python 3.12 and 3.13, all three frontend tests and the offline package validator. A separate local playback test fed two different synthetic H.265 images through the loopback server and FFmpeg. Each lens returned the correct snapshot in Original and H.264 modes. Closing and reopening Lens 2 left Lens 1 streaming. The test simulated camera connections and Home Assistant. For physical hardware coverage, see the [owner report](docs/CAMERA_REPORT_2026-12-26_issue_14.md).

## Release validation (0.3.23)

The Xiaomi Smart Camera PTZ Version SE+ (`chuangmi.camera.026c02`) uses the existing MISS single-step controls. Offline checks cover all four directions with an active stream and with a temporary control connection. The integration keeps HD (quality 2) as the default for this model. [Release notes](RELEASE_NOTES_0.3.23.md)

## Release validation (0.3.22)

The Mi 360° Camera (1080p) (`chuangmi.camera.046a01`) uses the existing MISS single-step controls. Offline checks cover all four directions, the device name and the unchanged HD request (quality 2). The C200 (`chuangmi.camera.046c04`) continues to use quality 3 for HD. [Release notes](RELEASE_NOTES_0.3.22.md)

## Release validation (0.3.21)

[PR #11](https://github.com/Kosztyk/xiaomi_camera_native/pull/11) adds four-direction pan and tilt for the Xiaomi Smart Camera C300 (`xiaomi.camera.c01a01`). The [owner's hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md) covers one camera running firmware `5.1.6_1083` and a locally modified 0.3.20 integration. The owner observed movement and live video with Automatic quality over TCP.

Offline regression tests check the effective quality for default and saved camera profiles. The C300 and C301 default to Automatic (0). On this C300, HD requests quality 3 and an explicit Quality 2 still requests 2. The HD mapping follows [go2rtc's hardware test on the same model](https://github.com/AlexxIT/go2rtc/pull/2649). [Release notes](RELEASE_NOTES_0.3.21.md)

## Release validation (0.3.20)

[PR #10](https://github.com/Kosztyk/xiaomi_camera_native/pull/10) adds the Xiaomi Smart Camera C701 to the default four-direction controls. The [hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md) records the owner's observations on two units using a locally modified 0.3.19. The integration does not verify motor acknowledgements or report physical position.

The release checks cover package structure, Python compilation, 135 Python tests and three JavaScript tests. An offline C701 check exercised each direction with a default profile and with the previous experimental setting both enabled and disabled. All three profiles exposed four directions. The encrypted commands decoded to the expected single steps. [Release notes](RELEASE_NOTES_0.3.20.md)

## Release validation (0.3.19)

See the [source and security audit](docs/AUDIT_0.3.19.md) and [release notes](RELEASE_NOTES_0.3.19.md).

| Check | Result |
|---|---|
| Python regression suite | 134 tests passed on each of Python 3.12, 3.13 and 3.14 |
| Home Assistant Core 2026.12.1 | Isolated alert setup, state changes, outage, recovery, reload and cancellation passed with simulated cloud responses |
| Camera controls | 3 Node tests and 29 Chromium checks passed |
| FFmpeg | Six JPEG captures passed on generated H.264 and H.265 MPEG-TS input |
| Python compilation, package structure, Ruff | Passed |
| Local Hassfest (Core 2026.12.1) | Passed |
| Local HACS schemas | Repository metadata, integration manifest and categories passed |
| Bandit | 17 findings reviewed in the audit |
| GitHub Actions and physical cameras on final build | Pending |

The release ZIP contains the integration under `custom_components/xiaomi_camera_native/`. The source ZIP contains the same component, tests, workflow and documentation.

## Beta validation (0.3.19b1)

Built from PR #9 at `9de69e360245142f2bfb64ff84f44913d8ee4836` against main `f0f39e64`. The beta adds per-camera options, startup and recovery handling, independent timers, authentication protections and regression tests.

| Check | Result |
|---|---|
| Offline Python suite | 109 passed |
| Package structure, translation consistency and compilation | Passed |
| Node camera controls | 3 passed |
| Chromium popup fixture | 29 checks passed |
| Home Assistant Core 2026.12.1, Python 3.14 | Alert entity lifecycle passed with simulated cloud responses |
| Live Xiaomi accounts, physical cameras, GitHub HACS and Hassfest jobs | Pending |

Run `python tests/ha_alert_smoke.py` in a Core environment with ha-ffmpeg. It uses a temporary configuration, skips video platform dependencies, and exercises actual config entry setup and sensor platforms. It checks opt-in polling, a blocked first response, startup suppression, timestamp and binary states, accelerated expiry, an outage, recovery, reload and cancellation. The simulated outage intentionally produces one error log. The options schema was also checked in Core with a 60-second interval.

The six-denial regression now makes six GET requests with zero logins. The test uses simulated HTTP 403 responses. Live camera classification, empty-list formats, region behavior and delivery delays still need field confirmation. See the [beta checklist](RELEASE_NOTES_0.3.19b1.md).

## Release validation (0.3.18)

Two HTTP tests reproduced an abandoned subscription on 0.3.17. One client disconnected before receiving its first frame while a second remained connected. Another disconnected during a gap in playback. Both tests pass on 0.3.18. They use the integration's loopback endpoint, real HTTP connections and a synthetic camera that lets the test decide when a frame arrives. [Regression tests](tests/test_loopback_disconnect.py)

In a field check on 0.3.17b3, the C301 and Mi 360 Home Security Camera 2K returned a JPEG on the first attempt. A C200 returned HTTP 500 with a snapshot timeout, then returned a JPEG on retry. Version 0.3.18 addresses what happens after a client disconnects. Handshake failures and slow delivery of the first frame can still cause a snapshot timeout. [Snapshot troubleshooting](README.md#diagnostics-and-troubleshooting)

## Release validation (0.3.17)

The stable release promotes the camera and popup implementation tested in `0.3.17b3`. The production package was checked with the Python regression suite, Node frontend tests and Chromium popup checks. The browser fixture exercises the 30-second timer, touch and keyboard restore, dragging, per-camera settings, late module loading, fullscreen, and horizontal-only controls. The historical beta report records six successful FFmpeg snapshots from generated video. [Beta test results](LOCAL_BETA_TEST_RESULTS.txt)

On one Home Assistant Core 2026.11.3 installation, live snapshot requests on the C200, C301 and Mi 360 Home Security Camera 2K returned HTTP 500 during beta testing. The C301 also logged CS2 handshake timeouts and a MISS session credential rejection. The cause of the live snapshot failures remains open. Version 0.3.17 uses the snapshot and streaming implementation from 0.3.16. [Troubleshooting](README.md#diagnostics-and-troubleshooting)

The release workflow runs after the main-branch packaging, HACS and Hassfest jobs pass. [GitHub validation runs](https://github.com/Kosztyk/xiaomi_camera_native/actions/workflows/validate.yml)

## Private beta validation (0.3.17b3)

The private build uses the PR #8 merge tree at `db49928` and the adaptive controls from b2. Chromium tests cover opening the module after the first native-style dialog render, loading the same script twice, fullscreen across nested shadow roots, and camera capability changes. The test uses a simulated Home Assistant dialog and service calls. The C22 physical movement evidence comes from the contributor's camera. [C22 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md)

See `LOCAL_BETA_TEST_RESULTS.txt` for the checks run on this build. The commands below also apply to b3.

## Private beta validation (0.3.17b2)

This beta is based on the uploaded 0.3.16 repository and the PR #8 C22 allowlist. The IMILAB C22 (`chuangmi.camera.060a02`) physical movement evidence is owner-reported on one camera (firmware 5.1.7_0370, Singapore, HA Core 2026.11.3, CS2/TCP); not independently confirmed by video or position telemetry. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md).

Run `python3 tools/validate_package.py`, `python3 -m unittest discover -s tests -v`, `node --test tests/test_ipc020_frontend.js`, and `python3 -m compileall -q custom_components`. For real Chromium layout and timing tests against a synthetic camera popup, install Playwright and Chromium, then run `python3 tests/ptz_browser_check.py` (optionally set `CHROMIUM_PATH` to an existing Chromium executable). These are not physical camera or live HA tests. HACS/Hassfest and mobile Companion app validation remain outstanding for this beta.

## Release validation (0.3.16)

Run from the root of the repository:

```bash
python3 tools/validate_package.py
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components
node --test tests/test_ipc020_frontend.js
```

The Python tests cover packaging, translations, version and license
consistency, device-registry cleanup, Xiaomi request handling and HTTP 426
recovery, media transport, snapshot limits, stream and encoder recovery, and
supported movement directions. The JavaScript test checks popup controls for
both `ipc020` and four-direction CS2 cameras. These checks use synthetic inputs
and test doubles.

The GitHub workflow also runs the `HACS Validation` and
`Hassfest Validation` jobs before publishing the release.

## Hardware and runtime compatibility

In [issue #16](https://github.com/Kosztyk/xiaomi_camera_native/issues/16#issuecomment-8217990122), J3G0 tested one `chuangmi.camera.ipc019` running firmware `4.3.9_0445` over TUTK/25 on v0.3.26b1. The popup D-pad and device page buttons each moved the camera left, right, up and down. Snapshots refreshed and live view resumed after about 60 seconds idle. The owner reported 15,800 frames in total, zero automatic reconnects and zero dropped encoder frames. The two encoder restarts coincided with deliberate close-and-reopen tests. [Hardware report and counters](docs/IPC019.md#hardware-verification)

In [PR #15](https://github.com/Kosztyk/xiaomi_camera_native/pull/15#issuecomment-8173856554), smarg120 confirmed all four directions from the buttons and popup D-pad on one CMSXJ13B (`chuangmi.camera.ipc013d`). The owner tested snapshots and reported zero reconnects on firmware `4.3.4_0509` over CS2/TCP. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md)

In [issue #14](https://github.com/Kosztyk/xiaomi_camera_native/issues/14), mc2343 reported testing C700 pan and tilt (`chuangmi.camera.081ae2`) and CW100 Dual video (`chuangmi.camera.075ae1`) on physical cameras. The owner also reported that an AW300 worked with the integration. The AW300 identifier `mxiang.camera.mod13` comes from go2rtc's camera list. [Report and evidence limits](docs/CAMERA_REPORT_2026-12-26_issue_14.md)

In [issue #13](https://github.com/Kosztyk/xiaomi_camera_native/issues/13), abonyi91 tested one SE+ (`chuangmi.camera.026c02`, firmware `4.6.0_0445`) on a locally modified v0.3.22 with Home Assistant Core 2026.12.3. The [follow-up](https://github.com/Kosztyk/xiaomi_camera_native/issues/13#issuecomment-8040393036) confirms physical pan and tilt, all four popup directions and zero reconnects during testing over CS2/UDP. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-24_026c02.md)

In [issue #12](https://github.com/Kosztyk/xiaomi_camera_native/issues/12), jeannot30-netizen reported physical movement in all four directions on one MJSXJ10CM (`chuangmi.camera.046a01`, firmware `4.5.6_0448`). The owner used the Home Assistant buttons with a locally modified v0.3.21 over CS2/TCP. The report does not establish hardware results for the popup D-pad or a particular video quality. [Hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_046a01.md)

Kravets1996 tested the IMILAB C22 (`chuangmi.camera.060a02`) on firmware `5.1.7_0370` with a Singapore account and Home Assistant Core 2026.11.3. The owner observed left, right, up and down movement and live video over CS2/TCP on one camera. [C22 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-29_060a02.md)

Two Xiaomi Smart Camera C701 units (`chuangmi.camera.079ae2`) were tested on
firmware `5.3.2_0827` with a Europe (`de`) account and Home Assistant Core
2026.12.2. The owner observed left, right, up and down movement from the device
buttons on both cameras, live video over CS2/TCP, H.265 source video converted
to H.264 at 720p, and `last_ptz_error` `null` after every step. Recorder
timestamps for the eight button presses are in the
[C701 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md).

One Xiaomi Smart Camera C300 (`xiaomi.camera.c01a01`) was tested with a
Singapore (`sg`) account on Home Assistant Core 2026.12.2 (Raspberry Pi 3
Container). The owner confirmed live H.265 video with `quality: auto`,
`transport: tcp` (`cs2+tcp`), and `video_mode: original` (no FFmpeg
transcoding), as well as physical left, right, up and down movement via the
popup D-pad with `last_ptz_error` `null`. Recorder timestamps for the eight
button presses are in the
[C300 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md).

The owner of a **Mi 360 Home Security Camera 2K Pro** (`chuangmi.camera.021a04`)
reported MISS/CS2 streaming with a Europe (`de`) account on Home Assistant
Core 2026.11.3, running Home Assistant OS on a Raspberry Pi 4. After adding
the model to the PTZ allowlist in `v0.3.15`, the owner confirmed physical
left, right, up and down movement from both the device buttons and popup
arrows. The existing MISS `0x112` command worked and `last_ptz_error` stayed
`null`. That report covers one camera and is the basis for enabling PTZ by
default on this model in `v0.3.16`. [Issue #7 field report](https://github.com/Kosztyk/xiaomi_camera_native/issues/7)

The reporter for issue #6 verified that the China-region entry loaded with
`v0.3.15b3` and diagnostics disabled. Snapshots, live view and movement worked
on two `ip029a` cameras and an `ipc020`. This is the field test of the cloud
recovery used by `v0.3.15`. [Issue #6 test report](https://github.com/Kosztyk/xiaomi_camera_native/issues/6#issuecomment-7097265445)

On **2026-10-24** the owner tested actual Xiaomi cameras using the native
Home Assistant Xiaomi Camera Native v0.3.8 buttons. Screen
recordings show the scene moving during PTZ button presses. Home Assistant's
recorder logged the same native button entities at the corresponding times.

| Camera | Verified model ID | Recording start (EEST) |
| --- | --- | --- |
| Mi 360 Home Security Camera 2K | `chuangmi.camera.029a02` | 21:55:21 |
| Xiaomi Smart Camera C200 | `chuangmi.camera.046c04` | 21:48:09 |
| Xiaomi Smart Camera C301 | `mxiang.camera.c301` | 22:05:16 |

Detailed timestamp evidence: [PTZ verification report](docs/PTZ_HARDWARE_VERIFICATION_2026-10-24.md).
The three videos and report are publicly attached to the owner's
[review reply on #12439](https://github.com/hacs/default/pull/12439#issuecomment-6388692080)
and remain available after that PR was closed. Direct recording links are in
the report. The tested motor command implementation is unchanged in v0.3.9
through v0.3.14. Firmware identifiers were not available in the HA device registry.
Recorder events alone do not prove motor movement; the changes in the video
provide that separate observation. This does not verify other firmware versions
or provide a motor position/command acknowledgement.

On **2026-11-12**, a separate owner of `chuangmi.camera.ip029a` tested **v0.3.11**
from the integration-only ZIP using Home Assistant **2026.11.1** and Mi Home
**China (`cn`)** account region. The user confirmed actual physical movement
left, right, up and down, including repeated presses, on **one camera**.
Streaming worked on **two** cameras of the model, using CS2/UDP and incoming
H.265 video with H.264 output; **PTZ on the second was not tested**.
The report contained `last_ptz_error: null` and `last_error: null`.
This is **user-reported physical movement, not an independently reviewed video**.
It supports model-level PTZ promotion but cannot guarantee every firmware.
See the [dated ip029a report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md).

For `chuangmi.camera.ipc020`, a user confirmed TUTK/18 streaming,
physical horizontal pan and popup behavior on firmware `4.0.9_0102`
using v0.3.14b5. [Hardware evidence and diagnostics](docs/IPC020.md#hardware-verification)

The release covers the tested protocols and models. The TUTK 25+ recovery
and codec-change checks used synthetic streams. The integration exposes
video only. HomeKit end-to-end playback remains unverified.

## Security and troubleshooting

Do not attach Mi Home passwords, passTokens, authorization cookies, personal
endpoint URLs or session keys to public bug reports. Use sanitized HA logs.

## Private test v0.3.14b3 — ipc020 TUTK PTZ ACK behavior

- Exercises TUTK/18 command/request-ID ACK matching, stale-ACK rejection,
  one-attempt-only motor commands, media retry preservation and sanitized
  counter behavior in offline Python tests.
- Video success is separately reported by a user on v0.3.14b2, documented in
  `docs/IPC020_HARDWARE_TEST_FEEDBACK_2026-11-13.md`.
- Subsequent b3 field testing on 14 November 2026 confirmed 6/6 horizontal movements and
  no vertical movement; see the private b4 section below.

## Private test v0.3.14b4 — ipc020 horizontal-only PTZ

- On 14 November 2026, the owner of an `ipc020` reported b3 TUTK/18 H.265
  video with 5,300 frames, 0 drops, 0 malformed packets and 0 reconnects.
  In a controlled trial, **left 3/3** and **right 3/3** produced physical
  movement; up/down did not (0/3 each) despite matching transport ACKs.
- Official Mi Home UI was independently checked by the user and offers
  left/right only. This is a horizontal-pan-only camera. See the
  [hardware feedback](docs/IPC020_HARDWARE_TEST_FEEDBACK_2026-11-14.md).
- b4 offline tests verify: only two buttons on ipc020, four on verified CS2
  models, explicit protocol rejection of tilt, targeted registry cleanup,
  and frontend suppression of unavailable controls. TUTK media and b3 ACK
  implementations are unchanged.
- Later hardware results use b5.

## Private test v0.3.14b5 — ipc020 recovery

- Offline tests cover automatic IP recovery, fixed addresses, concurrent
  service-token refresh, UDP port negotiation, live-session pan readiness,
  and immediate publication of motor timeouts.
- The owner confirmed H.265 input, H.264 output, and six physical left/right
  moves on TUTK/18. In a fresh browser tab with the b5 asset, both popup arrows
  also moved the camera and live video continued. [b5 hardware report](https://github.com/Kosztyk/xiaomi_camera_native/issues/5#issuecomment-6910597109)
  · [Popup retest](https://github.com/Kosztyk/xiaomi_camera_native/issues/5#issuecomment-6911560788)

## Private test v0.3.14b6 — security and stream recovery

- Regression tests cover snapshot size limits, authenticated redirect
  rejection, cancellation-safe encoder shutdown, byte-limited media queues,
  MPEG-TS payload integrity, codec changes, and TUTK 25+ sequence gaps and
  rollover.
- Device registry tests cover both single-entry ownership and the older
  multi-entry registry.
- Local loopback tests exercised signed TUTK/18 streaming and pan ACKs, a
  concurrent JPEG snapshot while encoding H.264, and H.265-to-H.264
  reconnection in both output modes. A separate test checked that an
  authenticated HTTP 307 sent no request to its destination. Repeated
  cancellation reaped a subprocess that ignored SIGTERM.
- On Home Assistant 2026.11.1, b6 received frames on the C200 and C301
  without reconnects or fresh registry deprecation warnings. The `029a02`
  hit a CS2 handshake timeout before video reception during that check.
  The Home Assistant host used for this check did not have an `ipc020`.

# Publishing Xiaomi Camera Native to HACS

Repository: https://github.com/Kosztyk/xiaomi_camera_native

## Review fixes and hardware evidence

English translations match `strings.json`, runtime and manifest
versions agree, and the root and bundled MIT licenses preserve Kosztyk
and Alexey Khit attribution. Twelve of the fourteen listed CS2 models
have four movement directions enabled by default, including the C700
(`chuangmi.camera.081ae2`). The CW100 Dual exposes two camera entities and
the AW300 exposes one. Neither adds movement buttons.
[Issue #14 hardware report and model IDs](docs/CAMERA_REPORT_2026-12-26_issue_14.md)

The [Xiaomi Smart Camera PTZ report](docs/IPC019.md#hardware-verification)
covers video and movement on `chuangmi.camera.ipc019` over TUTK/25.
The integration uses the offered TUTK or CS2 transport automatically and
enables four movement controls during live video.

The [CMSXJ13B hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-29_ipc013d.md)
covers all four movement directions from the buttons and popup D-pad over CS2/TCP.
The [SE+ hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-24_026c02.md)
covers movement in all four directions and the popup D-pad on one camera over CS2/UDP.
The [Mi 360° Camera (1080p) report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_046a01.md)
covers one MJSXJ10CM tested with the Home Assistant buttons over CS2/TCP.
The [C300 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md)
records the owner's observations on one `xiaomi.camera.c01a01` using Automatic quality.
The [C701 hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-12-13_079ae2.md)
documents the owner's observations on two cameras running the same firmware. The manifest declares the camera category `security_safety.cameras`. [Model and hardware evidence](VALIDATION.md#hardware-and-runtime-compatibility)

The [hardware report](docs/PTZ_HARDWARE_VERIFICATION_2026-10-24.md) links to
the three public recordings already attached to the
[review reply on #12439](https://github.com/hacs/default/pull/12439#issuecomment-6388692080).
The tested CS2 motor implementation remains unchanged in v0.3.14.
The [ip029a report](docs/PTZ_HARDWARE_VERIFICATION_2026-11-12_ip029a.md)
records owner testimony rather than an independently reviewed recording; it
does not claim two PTZ-tested devices or firmware-wide validation.

Version v0.3.14 adds opt-in TUTK direct-LAN video and live left/right
pan for `chuangmi.camera.ipc020`. One owner confirmed video and physical
pan on firmware `4.0.9_0102` with TUTK/18 using the b5 build. See the
[ipc020 hardware results](docs/IPC020.md#hardware-verification).

## GitHub Actions

Open https://github.com/Kosztyk/xiaomi_camera_native/actions

Confirm **HACS Validation**, **Hassfest Validation**, and **Packaging and
Python checks** are successful. Address any findings before releasing.

## GitHub release

The v0.3.26 release workflow publishes after the three validation jobs succeed on
`main` and the validated commit is still the branch head. The release includes
an installable ZIP rooted at `custom_components/xiaomi_camera_native/`.
HACS uses the tagged repository. Confirm that the tag points to the validated commit.

## HACS catalog

Install **Xiaomi Camera Native** from the default HACS catalog, then restart
Home Assistant and configure the integration. [Default catalog](https://github.com/hacs/default/blob/master/integration)

The original submission records earlier review fixes and public hardware
evidence. [HACS review history](https://github.com/hacs/default/pull/12439)

Repository topics should include `homeassistant`,
`homeassistant-custom-component`, `homeassistant-integration`, `xiaomi` and
`xiaomi-camera`.

Reference: https://hacs.xyz/docs/publish/include/

## Xiaomi Smart Camera C300 pan and tilt

The **Xiaomi Smart Camera C300** (`xiaomi.camera.c01a01`) now has four single-step movement buttons and a D-pad in the camera popup. The controls are enabled automatically.

Thanks to [WDvZ](https://github.com/WDvZ) for [PR #11](https://github.com/Kosztyk/xiaomi_camera_native/pull/11) and the [hardware report](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.21/docs/PTZ_HARDWARE_VERIFICATION_2026-12-16_c01a01.md). The owner confirmed live video and all four directions on one camera running firmware `5.1.6_1083` with Automatic quality, TCP and Original H.265 output.

## Camera quality

- The C300 defaults to **Automatic** (quality 0), like the C301.
- Choosing **HD** on this C300 now requests quality 3, including when HD is already saved. This follows [go2rtc's test on the same model](https://github.com/AlexxIT/go2rtc/pull/2649).
- Explicit numeric settings stay unchanged. If your C300 has **Quality 2** saved and shows no video, select **Automatic** or **HD**. If video stalls over UDP, try **TCP** under CS2 transport.

## Upgrade

Update Xiaomi Camera Native through HACS and restart Home Assistant. For manual installation, extract `xiaomi_camera_native-v0.3.21-home-assistant.zip` into `/config/` and restart. Keep your existing integration entry.

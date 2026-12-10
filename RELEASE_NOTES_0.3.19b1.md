# Xiaomi Camera Native 0.3.19b1

This beta builds on 0.3.18 and includes [victorpre’s PR #9](https://github.com/Kosztyk/xiaomi_camera_native/pull/9) at `9de69e3`. It adds optional Mi Home alerts. Existing installations make no additional alert requests until you enable a camera.

## Install and test

1. Back up the current `/config/custom_components/xiaomi_camera_native` folder outside `custom_components`. Extract the install ZIP into `/config` so the manifest is at `/config/custom_components/xiaomi_camera_native/manifest.json`.
2. Restart Home Assistant. Keep your existing integration entry. Check that live video, snapshots and supported movement controls still work.
3. Enable home monitoring in Mi Home and confirm the camera actually records alerts in its event list.
4. Open **Settings → Devices & services → Xiaomi Camera Native → Configure → Configure a camera**. Choose one camera, turn on **Enable Mi Home cloud alerts**, leave the interval at **30 seconds** for the first test and save. Saving camera options reloads the integration and can briefly interrupt video.
5. Wait for the first successful read. Both binary sensors should be off. **Last alert** can show an earlier event or remain unknown if the previous 24 hours were empty.
6. Trigger motion, then a person alert. Compare the timestamp and event type with Mi Home. Each matching sensor should clear 90 seconds after its most recent new detection. Restart while a recent event exists and check that it does not trigger again.
7. Repeat per camera. If reporting problems, include model, region, firmware, the event type and approximate timestamps. Remove credentials, device IDs and private URLs from logs.

To stop polling, disable the option for that camera. Previously registered entities may remain unavailable until re-enabled. To roll back, restore the previous component folder and restart Home Assistant.

## Changes since the submitted PR

- Start independent alert reads after platform setup. An unreachable alert endpoint cannot hold up camera platform registration.
- Use each camera’s first successful response as history, including after an initial failure. Read up to 20 events, merge classifications for matching timestamps and keep Last alert moving forward.
- Give Motion and Person separate 90-second timers. A later motion-only event leaves the person timer intact. Timers expire even during slow polls.
- Mark only the affected camera’s alert entities unavailable on failure. Clear its pulses and double the retry interval up to 15 minutes. Restore normal polling on success.
- Treat an alert HTTP 403 as denied access. For other authentication rejections, check the normal account endpoint before refreshing shared credentials. Limit these alert checks to once per five minutes per client. Save rotated credentials even when video is idle.
- Allow a separate 30–300 second interval for each camera. Polling is off by default.

## Limitations

Xiaomi must supply alerts for the selected camera, account and region. Cloud delays, Mi Home recording intervals, merged events, long outages and busy scenes can hide detections. Person indicates a recent classification. It cannot confirm continued occupancy. Validate your own camera before relying on automations. See the [alert behavior](README.md#motion-and-person-alerts) and [validation record](VALIDATION.md).

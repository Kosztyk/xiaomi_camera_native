# Xiaomi Camera Native v0.3.19

## Optional Mi Home alerts

Thanks to [victorpre for PR #9](https://github.com/Kosztyk/xiaomi_camera_native/pull/9). Each camera can now expose **Motion**, **Person** and **Last alert**. Video continues to travel over the LAN. Alerts require Xiaomi cloud access and home monitoring in Mi Home.

1. Enable home monitoring in Mi Home and confirm the camera records events.
2. In Home Assistant open **Settings → Devices & services → Xiaomi Camera Native → Configure → Configure a camera**.
3. Select a camera, enable **Mi Home cloud alerts** and save. Repeat for other cameras as needed.

Polling defaults to off for new and existing installations. Settings from 0.3.19b1 carry over. The interval is configurable from 30 to 300 seconds per camera. Saving options reloads the entry and may briefly interrupt video.

## What to expect

- The first successful poll establishes history. Existing events can populate Last alert without activating automations. An empty history leaves Last alert unknown.
- Motion and Person have independent 90-second timers. A recognized person event can activate both. A subsequent motion-only alert leaves the person timer unchanged.
- Last alert exposes the latest timestamp, event type and person flag. Unrecognized classifications remain visible there. Sound alone cannot trigger Motion.
- Each camera reads up to 20 recent events. Delayed classifications can update a recent event. Merged, late or high-volume activity can still be missed. Person indicates a recent detection and does not establish continued occupancy.
- Polls start after platform setup. Failures affect only that camera’s alert entities. Retries back off to a maximum interval of 15 minutes.
- An alert permission denial no longer triggers repeated account logins. Account authentication checks are rate limited for alert requests.

## Reliability and security

- Preserve newer credentials when rediscovery finishes, persist token changes while video is idle and avoid duplicate reloads.
- Validate HTTPS login destinations, limit response sizes, reject mismatched account refreshes and keep rejected URLs out of error messages.
- Release stalled loopback clients, close camera sockets during cancellation and avoid duplicate idle timers when viewers disconnect.
- Keep existing camera IDs, video settings, PTZ controls and optional TUTK support.

## Upgrade

Update through HACS once published, or replace the integration folder under `/config/custom_components/` using the install ZIP. Restart Home Assistant. Keep the existing integration entry. Back up the previous folder outside `custom_components` before manual replacement. To roll back, restore that folder and restart.

See [validation and limitations](VALIDATION.md) and [alert configuration](README.md#motion-and-person-alerts).

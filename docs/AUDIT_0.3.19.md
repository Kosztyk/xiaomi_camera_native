# Xiaomi Camera Native 0.3.19 release audit

Reviewed the 0.3.19b1 implementation of [PR #9](https://github.com/Kosztyk/xiaomi_camera_native/pull/9) at contributor revision `9de69e3`, based on stable revision `f0f39e6`. The review covered cloud requests, authentication, camera transports, streaming, snapshot capture, alert processing, setup and teardown, options, diagnostics and the camera controls.

## Findings addressed after beta 1

| Area | Finding and correction |
|---|---|
| Login | CAPTCHA and verification destinations could use an insecure scheme. Require HTTPS, validate authority and reject embedded credentials and unexpected ports. Validate every callback redirect. Suppress sensitive URL details from transport errors. |
| Account isolation | A repeated password attempt could inherit fields from the previous account. Reset the credential object and reject an account mismatch during token login. |
| Resource use | Login and signed API responses could grow without a limit before parsing. Read incrementally and cap decoded bodies at 1 MiB and 8 MiB respectively. |
| Malformed responses | Reject unusable device lists, broken pagination and empty or non-string session signatures. Fail discovery without replacing the prior selection with an incomplete page. |
| Options and reauthentication | Rediscovery could overwrite a concurrent token rotation and trigger two reloads. Preserve newer credentials and update options and devices together. Avoid duplicate reauthentication reloads and release temporary HTTP sessions. |
| Alerts | Unrelated events could fire Motion and partial string matches could fire Person. Match complete tags, preserve unknown event metadata, and process new classifications and delayed uploads from current batches. Retain the history cutoff across backwards clock adjustments. |
| Streaming | A stalled reader could block the initial cached write. Bound the write and abort a stalled transport. Reject malformed loopback tokens and keep only one idle timer. |
| Shutdown | Cancellation could interrupt socket cleanup. Release CS2, MISS and TUTK resources during cancelled teardown. |

## Static security review

Bandit reported 17 findings in the integration. They remain visible in the scan.

- Two high-severity hash warnings concern Xiaomi password request formatting (MD5) and Xiaomi request signatures (SHA-1). The client retains the vendor protocol, including RC4 for the encrypted API fields, over HTTPS. Changing these primitives independently breaks compatibility. The scan does not demonstrate account compromise.
- Two medium-severity findings concern ephemeral UDP sockets bound on all IPv4 interfaces. The protocols negotiate camera ports, filter packets by configured camera address and check the negotiated peer during the session. The HTTP stream endpoint binds to loopback with a random token. Use these cameras on a trusted LAN.
- Twelve low-severity assertions check internal assumptions. The remaining low-severity credential warning flags the literal configuration key `pass_token`. It contains no password value.

Protect HA backups and configuration storage. Avoid sharing raw HTTP traces, login URLs or local stream URLs. Diagnostics can include local IP addresses. The review does not certify third-party binaries, Home Assistant itself, Xiaomi services or camera firmware.

## Evidence and remaining checks

The installed beta on Home Assistant Core 2026.12.1 showed real ObjectMotion on a C301 and PeopleMotion on a C200. The C200 Person sensor cleared after 90 seconds. A Mi 360 Home Security Camera 2K had no known alert at the time of review. Earlier intermittent MISS handshake rejection warnings affected two cameras. Both had received frames subsequently. The cause remains unconfirmed and this release does not claim to resolve the handshake warning.

The final build was tested offline and in isolated Core with simulated cloud responses. The public GitHub workflow, live account challenges, China-region refresh, real TUTK teardown and final-build camera behavior still need verification. See [validation](../VALIDATION.md).

After installing, confirm video and a snapshot on each camera, check PTZ, compare an actual Mi Home event with Last alert, and reload while a sensor is on to verify that the same event is not replayed. If a handshake warning recurs, capture the model, region, time, connection mode and sanitized session error.

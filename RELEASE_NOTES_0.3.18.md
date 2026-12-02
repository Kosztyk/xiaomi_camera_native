# Xiaomi Camera Native v0.3.18

Closing a camera popup, or timing out while taking a snapshot, could leave a disconnected client counted as a viewer until another frame arrived or a server timeout expired. This could keep the camera session retrying after the client had left.

The loopback server now releases that viewer as soon as the connection closes. Other open viewers keep their video. When the last viewer leaves, the configured camera idle timeout takes effect. This patch includes the IMILAB C22 support and adaptive D-pad from 0.3.17.

Two regression tests cover a disconnect before the first frame and a disconnect during a playback gap. A camera that cannot complete a CS2 handshake or deliver a frame in time can still return a snapshot error. [Validation and field results](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.18/VALIDATION.md)

### Installation

Download **0.3.18** in HACS and restart Home Assistant. For manual installation, extract `xiaomi_camera_native-v0.3.18-home-assistant.zip` into the Home Assistant configuration directory and restart. [Installation guide](https://github.com/Kosztyk/xiaomi_camera_native/blob/v0.3.18/README.md#installation)

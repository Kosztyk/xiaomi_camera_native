"""Integration constants."""

DOMAIN = "xiaomi_camera_native"
VERSION = "0.3.26"
CONF_USER_ID = "user_id"
CONF_PASS_TOKEN = "pass_token"
CONF_REGION = "region"
CONF_DEVICES = "devices"
CONF_PROFILES = "profiles"
CONF_ALERTS_ENABLED = "alerts_enabled"
CONF_ALERT_INTERVAL = "alert_interval"
MIN_ALERT_INTERVAL = 30
MAX_ALERT_INTERVAL = 300
DEFAULT_ALERT_INTERVAL = 30
TARGET_MODELS = {
    "chuangmi.camera.029a02": "Mi 360 Home Security Camera 2K",
    "chuangmi.camera.021a04": "Mi 360 Home Security Camera 2K Pro",
    "chuangmi.camera.026c02": "Xiaomi Smart Camera PTZ Version SE+ (China)",
    "chuangmi.camera.ip029a": "Xiaomi Smart Camera PTZ Version 2K (China)",
    "chuangmi.camera.046a01": "Mi 360° Camera (1080p)",
    "chuangmi.camera.ipc019": "Xiaomi Smart Camera PTZ (ipc019)",
    "chuangmi.camera.ipc020": "IMILAB Outdoor PTZ N Series (TEST)",
    "chuangmi.camera.046c04": "Xiaomi Smart Camera C200",
    "xiaomi.camera.c01a01": "Xiaomi Smart Camera C300",
    "mxiang.camera.c301": "Xiaomi Smart Camera C301",
    "chuangmi.camera.060a02": "IMILAB C22",
    "mxiang.camera.mod13": "Xiaomi Outdoor Camera AW300",
    "chuangmi.camera.075ae1": "Xiaomi Outdoor Camera CW100 Dual",
    "chuangmi.camera.079ae2": "Xiaomi Smart Camera C701",
    "chuangmi.camera.081ae2": "Xiaomi Smart Camera C700",
    "chuangmi.camera.ipc013d": "Xiaomi Mijia Smart IP Camera H.265 1080P",
}
# Dual-lens MISS/CS2 cameras exposing a second stream via videoquality2.
DUAL_LENS_MODELS = frozenset({"chuangmi.camera.075ae1"})

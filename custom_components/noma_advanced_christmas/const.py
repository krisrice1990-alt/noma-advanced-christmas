"""Constants for the NOMA Advanced Christmas integration.

All protocol values in this file were taken from the decompiled
NOMA Advanced Christmas Android app (com.echo.noma_christmas, v4.2.2).
The integration talks to the exact same cloud services the app uses.
"""

from __future__ import annotations

DOMAIN = "noma_advanced_christmas"
VERSION = "0.1.0"

CONF_EMAIL = "email"
CONF_PASSWORD = "password"

# ---------------------------------------------------------------------------
# NOMA cloud REST API (MyApp.java / l0/c.java in the app)
# ---------------------------------------------------------------------------
API_BASE_URL = "https://noma-api.echo-xm.com"
API_TOKEN_URL = f"{API_BASE_URL}/oauth/access_token"
API_SEARCHLIST_URL = f"{API_BASE_URL}/device/searchlist"
API_LINELIST_URL = f"{API_BASE_URL}/thing/linelist"
API_ACCEPT_HEADER = "application/vnd.qh.v2+json"

# OAuth2 client credentials hard-coded in the app itself (l0/c.java).
# These are the *app's* credentials, identical for every install of the app;
# they are not any user's personal credentials.
OAUTH_CLIENT_ID = "Smartlightsapp"
OAUTH_CLIENT_SECRET = "Smartlightsapp!@#"

# ---------------------------------------------------------------------------
# AWS IoT / Cognito (res/raw/awsconfiguration.json in the app)
# ---------------------------------------------------------------------------
AWS_REGION = "us-east-1"
COGNITO_IDENTITY_POOL_ID = "us-east-1:6a9bb944-b74f-4939-a3c3-3f7a557bc167"
COGNITO_IDENTITY_URL = f"https://cognito-identity.{AWS_REGION}.amazonaws.com/"
IOT_ENDPOINT = "a9bt9m72hzndo-ats.iot.us-east-1.amazonaws.com"
IOT_PORT = 443

# Hard-coded shared topic prefix used by the app for every account.
TOPIC_PREFIX = "r8kk5u1uw8kpk558za8upvuk5iawav81"
PUBLISH_TOPIC_TEMPLATE = "Mobile/M2C/" + TOPIC_PREFIX + "/{mac}"
SUBSCRIBE_TOPIC_TEMPLATE = "Client/C2M/" + TOPIC_PREFIX + "/{mac}"

# ---------------------------------------------------------------------------
# Binary frame protocol (MyApp.java frame builders)
# ---------------------------------------------------------------------------
FRAME_HEADER = 0xD5
FRAME_TRAILER = 0x5D

OP_POWER = 0xBD  # payload: 0/1
OP_DIMMER = 0xBF  # payload: 1-100 (app sends power-off instead of 0)
OP_THEME = 0xC4  # payload: theme id
OP_LIGHTSHOW = 0xCD  # payload: 0, 1 or 2
OP_SPEED = 0xCE  # payload: speed value
OP_MOTION = 0xA7  # payload: 0/1
OP_READ_STATUS = 0xA6  # empty payload; also the status-report opcode
OP_READ_TYPE = 0xB1  # empty payload; also the product-type report opcode
OP_READ_AIRBLOWN = 0xAC  # empty payload; also the Airblown status opcode
OP_MCU_VERSION = 0xA2  # report only

# aws_type values in /device/searchlist that mean "this device is a hub".
HUB_TYPE_CODES = frozenset({"0", "00"})

# ---------------------------------------------------------------------------
# Themes (res/values/strings.xml in the app: theme01..theme39)
# The device "theme" id is what HA exposes as the light's effect.
# ---------------------------------------------------------------------------
THEME_NAMES: dict[int, str] = {
    1: "Christmas LightShow",
    2: "Rainbow Wave",
    3: "Multi",
    4: "Pure White",
    5: "Warm White",
    6: "Polar White",
    7: "Soft White",
    8: "Antique White",
    9: "Incandescent White",
    10: "Gold",
    11: "Red",
    12: "Orange",
    13: "Golden Yellow",
    14: "Acid Yellow",
    15: "Chartreuse",
    16: "Green",
    17: "Mint",
    18: "Turquoise",
    19: "Blue",
    20: "Royal Blue",
    21: "Lavender",
    22: "Pink",
    23: "Fuchsia",
    24: "Purple",
    25: "Valentine's Day",
    26: "St. Patrick's Day",
    27: "Mardi Gras",
    28: "Easter",
    29: "Independence Day",
    30: "Halloween",
    31: "Thanksgiving",
    32: "Red & White",
    33: "Red & Green",
    34: "White & Blue",
    35: "Red, White & Chartreuse",
    36: "Pink & Purple",
    37: "Pink & Green",
    38: "Red & Turquoise",
    39: "Red, Turquoise & Chartreuse",
}

THEME_ID_BY_NAME: dict[str, int] = {name: tid for tid, name in THEME_NAMES.items()}

# Approximate RGB values for the solid-colour themes. Used in v0.1 only to
# map an HA rgb_color request to the nearest app theme (the app itself sets
# solid colours by theme id; arbitrary per-bulb RGB uses a different, much
# larger frame family that is not implemented in v0.1).
THEME_RGB: dict[int, tuple[int, int, int]] = {
    4: (255, 255, 255),  # Pure White
    5: (255, 209, 160),  # Warm White
    6: (230, 240, 255),  # Polar White
    7: (255, 235, 200),  # Soft White
    8: (255, 220, 170),  # Antique White
    9: (255, 190, 120),  # Incandescent White
    10: (255, 180, 0),  # Gold
    11: (255, 0, 0),  # Red
    12: (255, 100, 0),  # Orange
    13: (255, 200, 0),  # Golden Yellow
    14: (200, 255, 0),  # Acid Yellow
    15: (128, 255, 0),  # Chartreuse
    16: (0, 255, 0),  # Green
    17: (100, 255, 180),  # Mint
    18: (0, 220, 200),  # Turquoise
    19: (0, 0, 255),  # Blue
    20: (40, 80, 220),  # Royal Blue
    21: (180, 140, 255),  # Lavender
    22: (255, 120, 180),  # Pink
    23: (255, 0, 160),  # Fuchsia
    24: (140, 0, 255),  # Purple
}

# Coordinator slow-poll interval (seconds): re-fetch searchlist and re-ask
# every device for a fresh status frame.
DEFAULT_POLL_INTERVAL = 300

# Refresh guest AWS credentials this many seconds before they expire and
# reconnect MQTT with a fresh SigV4-presigned URL (Hatch pattern).
CREDENTIAL_REFRESH_MARGIN = 300

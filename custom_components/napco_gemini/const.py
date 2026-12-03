"""Constants for the Napco Gemini (iSee keypad) integration."""

DOMAIN = "napco_gemini"

CONF_HOST = "host"
CONF_PORT = "port"

DEFAULT_PORT = 8003

CONF_KEYPAD_MODEL = "keypad_model"
DEFAULT_KEYPAD_MODEL = "RP1CAe"
DEFAULT_SCAN_INTERVAL = 15  # seconds; gateway is single-session, poll gently

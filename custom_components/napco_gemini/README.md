# Napco Gemini (iSee) — Home Assistant integration

Local, cloud-free control of a Napco Gemini panel through its iSee gateway
(TCP `:8003`). Built on `src/napco_keypad.py`; protocol in
`docs/KEYPAD_PROTOCOL.md`.

## Status: scaffold (v0.1)
- ✅ `alarm_control_panel` entity: state (disarmed / arming / armed
  home·away·night), arm home (Stay), arm away, arm night, disarm (with code).
- ✅ Config flow (host + port), local polling every 15 s, single-session safe.
- ✅ State from the keypad LCD; `lcd`/`ready`/`mode`/`exit_delay_s` exposed as
  attributes.
- ⏳ `set_time` service — pending the program-mode capture.
- ⏳ Per-zone sensors — pending zone-bitmap decode.
- ⚠️ Not yet run inside Home Assistant; the underlying library is verified
  against captures and live reads. Control paths change panel state — validate
  live before relying on them.

## Install
Copy `custom_components/napco_gemini/` into your HA `config/custom_components/`,
restart HA, then add the integration and enter the gateway IP (e.g.
the gateway IP (e.g. `192.0.2.50`)) and port (`8003`).

Note: the gateway accepts one connection at a time — if the iBridge app is
connected, HA polling will fail until it disconnects (and vice versa).

# Napco Gemini (iSee) — Home Assistant integration

Local, **cloud-free** control of a Napco Gemini alarm panel through its iSee
network gateway. Arm, disarm, and read status over your LAN — no Napco cloud,
no account, no credentials leaving your network.

> Not affiliated with or endorsed by Napco Security Technologies. "Napco",
> "Gemini", and "iBridge/iSee" are trademarks of their owner. This is an
> independent interoperability project for hardware you own. Use at your own
> risk — it can arm and disarm your alarm.

## Features

- `alarm_control_panel` entity with state: disarmed / arming / armed
  **home** (Stay) / **away** / **night**.
- Services: arm home, arm away, arm night, disarm (with user code).
- `sensor` for the keypad **LCD display** text (+ mode/exit-delay attributes).
- `binary_sensor` for **ready-to-arm**.
- Fully local polling; works with no internet.

- `napco_gemini.send_keys` service: send any keypad sequence (portable
  primitive for panel-specific actions like setting the clock).
- Keypad-model option (RP1CAe verified; others extensible).

Planned: per-zone sensors, a packaged set-time helper.

## Requirements

- A Napco Gemini panel with an **iSee gateway** reachable on your LAN
  (the device that the iBridge app talks to). Find its IP in your router;
  the keypad service listens on TCP **8003**.
- The gateway allows **one connection at a time** — if the iBridge app is
  connected, Home Assistant can't poll (and vice versa).

## Install

### Via HACS / Marketplace (custom repository)
1. HACS → three-dot menu → **Custom repositories**.
2. Add `https://github.com/lennysh/hass-napco-gemini`, category **Integration**.
3. Install **Napco Gemini (iSee)**, then **restart Home Assistant**.

### Manual
Copy `custom_components/napco_gemini/` into your HA `config/custom_components/`
and restart.

## Configure

**Settings → Devices & Services → Add Integration → "Napco Gemini"**, then
enter the gateway **IP** and **port** (`8003`).

Disarm uses your panel's **user code**, entered through the Home Assistant alarm
card (it is not stored by the integration). Arming needs no code.

## How it works

The integration speaks the panel's local keypad protocol directly (cleartext,
with a simple checksum) — the same protocol the iBridge app uses, but without
the cloud relay. See [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Safety

This controls a real security system. Test arm/disarm deliberately. There is no
warranty; see `LICENSE`.

## License

MIT — see [`LICENSE`](LICENSE).

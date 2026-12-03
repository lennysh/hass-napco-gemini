# Napco Gemini local keypad protocol (iSee gateway)

The integration speaks the panel's keypad protocol directly to the iSee gateway
over TCP (default port **8003**), in cleartext. This is the same protocol the
iBridge app uses locally — no cloud relay, no encryption, no auth.

Reverse-engineered for interoperability on owned hardware. Addresses below are
placeholders (`192.0.2.50` = your gateway's LAN IP).

## Framing

```
type(1) | length(be16, whole frame incl. checksum) | body | checksum(be16)
checksum = sum(all bytes before the checksum) & 0xFFFF   (big-endian)
```

| Type | Direction | Meaning |
|------|-----------|---------|
| `0xB8` | client → gateway | request status |
| `0xB7` | client → gateway | button press |
| `0xBB` | gateway → client | status / display reply |

A constant marker `49 01` follows a 1-byte sequence number in client frames.

- **Status request** (`0xB8`): body `00 <seq> 49 01`
- **Button press** (`0xB7`): body `00 <seq> 49 01 <button>`

## Status replies (`0xBB`)

```
[0]   0xBB
[1-2] length (be16)
[3]   subtype:  0x02 = LCD text line,  0x00/0x01 = LED/status bitmap
[4]   sequence number
[5]   0x49 marker
[6..] body
[-2..] checksum (be16)
```

- **subtype 0x02** carries one 16-character ASCII LCD line (space-padded). The
  keypad alternates its two lines as separate frames. Examples:
  `SYSTEM READY`, `ARMING STAY   NN SECONDS`, `ARMED STAY`, `ZONE FAULTED`,
  `CAN'T ARM SYSTEM`.
- **subtype 0x00/0x01** is the LED/icon bitmap (armed/ready/fire/trouble/
  bypass/sounder/cadence). Partially decoded; the integration currently derives
  state from the LCD text.

## Button bytes (GEM-RP1CAe)

| Button | Byte | Button | Byte |
|--------|------|--------|------|
| 1..9 | 0x01..0x09 | On/Off/Enter | 0x80 |
| 0 | 0x0A | Reset | 0x81 |
| ★ | 0x0B | Next / Stay | 0x82 |
| Shift 1..0 | 0x11..0x1A | Prev / Away | 0x83 |
| Bypass | 0x84 | Function-Menu | 0x88 |
| F / A / P | 0x85 / 86 / 87 | Stay-Hold | 0x9B |
| Zone-Directory | 0xE0 | Away-Hold | 0x9C |

## Actions (confirmed on hardware)

| Action | Button frame(s) |
|--------|-----------------|
| Arm Stay (home) | one `0x9B` (Stay-Hold) |
| Arm Night | `0x9B` again while already Armed Stay |
| Arm Away | one `0x9C` (Away-Hold) |
| Disarm | user-code digits, then `0x80` (Enter) |

## State mapping

| LCD text | Home Assistant state |
|----------|----------------------|
| `SYSTEM READY` / idle | disarmed (ready) |
| `ZONE FAULTED` / `CAN'T ARM` | disarmed (not ready) |
| `ARMING … NN SECONDS` | arming (+ exit delay) |
| `ARMED STAY` / `… AWAY` / `… NIGHT` | armed home / away / night |

## Notes

- The gateway accepts a single connection at a time; the integration connects,
  does one operation, and disconnects, polling every ~15 s.
- `src/.../napco_keypad.py` is a standalone, dependency-free client for this
  protocol; `tests/test_keypad.py` has byte-exact frame vectors.

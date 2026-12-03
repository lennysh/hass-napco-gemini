#!/usr/bin/env python3
"""
NapcoKeypad — local client for a Napco Gemini panel via the iSee gateway.

Speaks the cleartext keypad channel (TCP <gateway>:8003) reverse-engineered
from the iBridge app and live captures. No cloud, no auth, no encryption.

Frame format:
    type(1) | length(be16, whole frame) | body | checksum(be16)
    checksum = sum(all preceding bytes) & 0xFFFF

    0xB8  status request        body = 00 <seq> 49 01
    0xB7  button press           body = 00 <seq> 49 01 <button>
    0xBB  status/display reply    subtype 0x02 = 16-char LCD line (ASCII)
                                  subtype 0x00/0x01 = LED/status bitmap

Button bytes (GEM-RP1CAe): digits 1..9 = 0x01..09, 0 = 0x0A; Stay(hold)=0x9B,
Away(hold)=0x9C, Enter=0x80 (full table in docs/KEYPAD_PROTOCOL.md).

Reading status is safe. Control methods (arm/disarm/send_keys) CHANGE panel
state — call them deliberately.

See docs/KEYPAD_PROTOCOL.md for the full protocol.
"""
from __future__ import annotations

import re
import socket
import time
from dataclasses import dataclass, field
from typing import List, Optional

DEFAULT_PORT = 8003

# --- button name -> wire byte, per keypad model (decoded from the APK's
#     ServerSerialInterface.Convert<MODEL>KeypadButtonToType tables). Only
#     RP1CAe is verified end-to-end today; other models can be added here. ---
_RP1CAE = {str(d): (d if d else 0x0A) for d in range(10)}  # '1'..'9'->0x01..09, '0'->0x0A
_RP1CAE.update({
    'STAR': 0x0B,
    'ENTER': 0x80, 'ONOFF': 0x80, 'ONOFF2': 0x90, 'RESET': 0x81,
    'NEXT': 0x82, 'STAY': 0x82, 'PREV': 0x83, 'AWAY': 0x83,
    'STAY_HOLD': 0x9B, 'AWAY_HOLD': 0x9C, 'ZONE_DIR': 0xE0,
    'BYPASS': 0x84, 'F': 0x85, 'A': 0x86, 'P': 0x87, 'FUNC_MENU': 0x88,
})

KEYPAD_MODELS = {
    'RP1CAe': _RP1CAE,
}
DEFAULT_MODEL = 'RP1CAe'
BUTTONS = _RP1CAE  # backward-compatible default

FT_STATUS_REQ = 0xB8
FT_BUTTON = 0xB7
FT_REPLY = 0xBB
SUB_LCD = 0x02

_MARKER = bytes([0x49, 0x01])  # constant bytes seen after the sequence number


def button_byte(b, model: str = DEFAULT_MODEL) -> int:
    """Resolve a button to its wire byte: int, '0xNN', a digit, or a name."""
    if isinstance(b, int):
        return b & 0xFF
    s = str(b).strip()
    if s.lower().startswith('0x'):
        return int(s, 16) & 0xFF
    table = KEYPAD_MODELS.get(model, _RP1CAE)
    for key in (s, s.upper()):
        if key in table:
            return table[key]
    raise ValueError(f"unknown button {b!r} for keypad model {model}")


def _cksum(b: bytes) -> bytes:
    return (sum(b) & 0xFFFF).to_bytes(2, 'big')


def build_frame(ftype: int, body: bytes) -> bytes:
    f = bytes([ftype]) + (len(body) + 5).to_bytes(2, 'big') + body
    return f + _cksum(f)


def split_frames(stream: bytes) -> List[bytes]:
    frames, i = [], 0
    while i + 3 <= len(stream):
        ln = (stream[i+1] << 8) | stream[i+2]
        if ln < 5 or i + ln > len(stream):
            break
        frames.append(stream[i:i+ln]); i += ln
    return frames


def frame_ok(f: bytes) -> bool:
    return len(f) >= 5 and _cksum(f[:-2]) == f[-2:]


@dataclass
class PanelState:
    state: str = 'unknown'          # disarmed | arming | armed | unknown
    mode: Optional[str] = None      # stay | away | night | None
    ready: Optional[bool] = None    # ready to arm (disarmed only)
    exit_delay_s: Optional[int] = None
    lcd: List[str] = field(default_factory=list)
    raw_status: Optional[bytes] = None

    @classmethod
    def from_lcd(cls, lcd: List[str], raw_status: Optional[bytes] = None) -> 'PanelState':
        text = ' '.join(lcd).upper()
        st = cls(lcd=list(lcd), raw_status=raw_status)
        if 'ARMING' in text:
            st.state = 'arming'
            st.mode = 'away' if 'AWAY' in text else ('stay' if 'STAY' in text else None)
            m = re.search(r'(\d+)\s*SECOND', text)
            st.exit_delay_s = int(m.group(1)) if m else None
        elif 'ARMED' in text:
            st.state = 'armed'
            st.mode = 'away' if 'AWAY' in text else ('night' if 'NIGHT' in text else 'stay')
        elif "CAN'T ARM" in text or 'ZONE FAULTED' in text or 'NOT READY' in text:
            st.state, st.ready = 'disarmed', False
        else:
            st.state, st.ready = 'disarmed', True
        return st


class NapcoKeypad:
    def __init__(self, host: str, port: int = DEFAULT_PORT, timeout: float = 4.0,
                 keypad_model: str = DEFAULT_MODEL):
        self.host, self.port, self.timeout = host, port, timeout
        self.keypad_model = keypad_model
        self.sock: Optional[socket.socket] = None
        self._seq = 1
        self._rxbuf = b''

    # -- connection --
    def connect(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return self

    def close(self):
        if self.sock:
            self.sock.close(); self.sock = None

    def __enter__(self):
        return self.connect()

    def __exit__(self, *exc):
        self.close()

    def _next_seq(self) -> int:
        self._seq = (self._seq + 1) & 0xFF or 1
        return self._seq

    # -- low level --
    def _send(self, frame: bytes):
        if not self.sock:
            raise ConnectionError("not connected")
        self.sock.sendall(frame)

    def _drain(self, seconds: float) -> List[bytes]:
        """Read for `seconds`, return complete 0xBB frames (keeps partial tail)."""
        frames = []
        self.sock.settimeout(seconds)
        t = time.time()
        while time.time() - t < seconds:
            try:
                d = self.sock.recv(4096)
                if not d:
                    break
                self._rxbuf += d
            except socket.timeout:
                break
            fs = split_frames(self._rxbuf)
            if fs:
                consumed = sum(len(f) for f in fs)
                self._rxbuf = self._rxbuf[consumed:]
                frames.extend(fs)
        return frames

    # -- status --
    def request_status(self):
        self._send(build_frame(FT_STATUS_REQ, b'\x00' + bytes([self._next_seq()]) + _MARKER))

    def get_status(self, settle: float = 2.0, want_lines: int = 2) -> PanelState:
        """Request status; return a classified PanelState.

        Returns as soon as a status bitmap and `want_lines` distinct LCD lines
        have arrived (usually well under a second), capped at `settle`.
        """
        self.request_status()
        lcd, raw = [], None
        deadline = time.time() + settle
        self.sock.settimeout(settle)
        while time.time() < deadline:
            try:
                d = self.sock.recv(4096)
            except socket.timeout:
                break
            if not d:
                break
            self._rxbuf += d
            fs = split_frames(self._rxbuf)
            if fs:
                self._rxbuf = self._rxbuf[sum(len(f) for f in fs):]
            for f in fs:
                if f[0] != FT_REPLY or not frame_ok(f):
                    continue
                if f[3] == SUB_LCD:
                    txt = f[8:-4].decode('ascii', 'replace').rstrip()
                    if txt and txt not in lcd:
                        lcd.append(txt)
                else:
                    raw = f
            if raw is not None and len(lcd) >= want_lines:
                break
        return PanelState.from_lcd(lcd, raw)

    # -- control (changes panel state) --
    def press(self, button, settle: float = 0.15):
        """Send a single button press."""
        b = button_byte(button, self.keypad_model)
        self._send(build_frame(FT_BUTTON, b'\x00' + bytes([self._next_seq()]) + _MARKER + bytes([b])))
        if settle:
            time.sleep(settle)

    def send_keys(self, keys):
        """Send a sequence of buttons (names or digit chars or ints)."""
        for k in keys:
            self.press(k)

    def arm_stay(self):
        self.press('STAY_HOLD')

    def arm_night(self, gap: float = 2.5):
        """Night = two Stay-holds a couple seconds apart (works from disarmed)."""
        self.press('STAY_HOLD')
        time.sleep(gap)
        self.press('STAY_HOLD')

    def arm_away(self):
        self.press('AWAY_HOLD')

    def disarm(self, code: str):
        """Disarm with the user code (digits) followed by Enter."""
        self.send_keys(list(str(code)) + ['ENTER'])


if __name__ == '__main__':
    import sys
    host = sys.argv[1] if len(sys.argv) > 1 else '192.0.2.50'
    with NapcoKeypad(host) as kp:
        st = kp.get_status()
        print("LCD:  ", st.lcd)
        print("state:", st.state, "mode:", st.mode, "ready:", st.ready,
              "exit_delay:", st.exit_delay_s)

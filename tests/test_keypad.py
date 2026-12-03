#!/usr/bin/env python3
"""
Offline tests for src/napco_keypad.py.

Uses fixed byte vectors captured from the iBridge app (no pcap files, no
secrets). Run: python3 tests/test_keypad.py  (or pytest tests/)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'custom_components', 'napco_gemini'))

from napco_keypad import (build_frame, button_byte, frame_ok, split_frames,  # noqa: E402
                          PanelState, BUTTONS, FT_STATUS_REQ, FT_BUTTON, _MARKER)


def _req(seq):
    return build_frame(FT_STATUS_REQ, b'\x00' + bytes([seq]) + _MARKER)


def _btn(seq, b):
    return build_frame(FT_BUTTON, b'\x00' + bytes([seq]) + _MARKER + bytes([button_byte(b)]))


def test_frames_match_capture():
    # exact bytes observed on the wire from the app
    assert _req(1).hex() == 'b8000900014901010c'
    assert _btn(2, '1').hex() == 'b7000a0002490101010e'
    assert _btn(3, '2').hex() == 'b7000a00034901020110'
    assert _btn(0x0c, '0').hex() == 'b7000a000c49010a0121'
    assert _btn(2, 'STAY_HOLD').hex() == 'b7000a000249019b01a8'
    assert _btn(0x24, 'AWAY_HOLD').hex() == 'b7000a002449019c01cb'
    assert _btn(0x1c, 'ENTER').hex() == 'b7000a001c49018001a7'


def test_button_bytes():
    assert [button_byte(str(d)) for d in range(1, 10)] == list(range(1, 10))
    assert button_byte('0') == 0x0A
    assert button_byte('STAY_HOLD') == 0x9B
    assert button_byte('AWAY_HOLD') == 0x9C
    assert button_byte('ENTER') == 0x80
    assert button_byte(0x42) == 0x42


def test_checksum_and_split():
    frames = [_req(1), _btn(2, '1'), _btn(3, 'STAY_HOLD')]
    assert all(frame_ok(f) for f in frames)
    # a corrupted frame fails verification
    bad = bytearray(_req(1)); bad[-1] ^= 0xFF
    assert not frame_ok(bytes(bad))
    # split a concatenated stream back into the same frames
    assert split_frames(b''.join(frames)) == frames


def test_reply_checksums_from_capture():
    # real 0xBB replies seen live (status + LCD) must verify
    for hexs in [
        'bb002101044900000000000000000000000000000000000000000000000000012a',
        'bb002b020549001130322d2046524f4e5420444f4f52202020202020202020202020202020202020010714',
        'bb002b0255490011205a4f4e45204641554c54454420202020202020202020202020202020202020010779',
    ]:
        assert frame_ok(bytes.fromhex(hexs))


def test_state_classification():
    assert PanelState.from_lcd(['SYSTEM READY     SET TIME/DATE']).state == 'disarmed'
    assert PanelState.from_lcd(['SYSTEM READY     SET TIME/DATE']).ready is True
    s = PanelState.from_lcd(['  ARMING STAY       50 SECONDS'])
    assert (s.state, s.mode, s.exit_delay_s) == ('arming', 'stay', 50)
    s = PanelState.from_lcd(['  ARMING AWAY       30 SECONDS'])
    assert (s.state, s.mode, s.exit_delay_s) == ('arming', 'away', 30)
    assert PanelState.from_lcd(['  ARMED STAY     SET TIME/DATE']).mode == 'stay'
    s = PanelState.from_lcd([' ZONE FAULTED', '02- FRONT DOOR'])
    assert s.state == 'disarmed' and s.ready is False
    s = PanelState.from_lcd(["CAN'T ARM SYSTEM ZONE FAULTED"])
    assert s.state == 'disarmed' and s.ready is False



def test_button_byte_hex_and_model():
    assert button_byte('0x9b') == 0x9B
    assert button_byte('0X80') == 0x80
    assert button_byte('STAY') == 0x82
    assert button_byte('stay') == 0x82
    assert button_byte('STAY', model='RP1CAe') == 0x82
    assert button_byte(5) == 5
    assert button_byte('7') == 7

if __name__ == '__main__':
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn(); print(f"PASS {name}")
    print("all keypad tests passed")

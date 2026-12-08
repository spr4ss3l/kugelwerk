#!/usr/bin/env python3
"""Kugelwerk – reference implementation of the Govee H6850 "DIY film" upload over Bluetooth LE.

Standard library only. This file builds the 20-byte packets the ball light accepts; it does not talk
Bluetooth itself (the web page index.html does that). See PROTOCOL.md for the format.

    python kugelwerk.py sparkle --speed 7 --brightness 80   # print the packets of the sparkle template
    python kugelwerk.py film.json                           # print the packets of a film saved by index.html
    python kugelwerk.py --selftest

License: MIT (see LICENSE). Protocol details found together with ideas from govee2mqtt and
smokkelaar/govee-individual-led-control (both MIT).
"""
import json
import random
import sys
import zlib

WIDTH, HEIGHT, MAX_FRAMES = 28, 10, 10          # 28 x 10 image: columns 0-13 = ball 1, 14-27 = ball 2
FILM_HEAD = bytes([0x50, 0x5E, 0x02, 0x01, 0x01, 0x01, 0x0D, 0x01, 0])   # byte 8 = number of frames
SHOW_DIY = bytes([0x33, 0x05, 0x0A, 0xFE])      # "show the uploaded DIY scene"
KEEPALIVE = bytes([0xAA, 0x01])
UPLOAD_PAUSE_MS = 600                            # wait for the ack (a4 58 00) before SHOW_DIY


def xor(data):
    x = 0
    for b in data:
        x ^= b
    return x


def line20(data):
    """Short command: pad to 19 bytes, append the XOR checksum."""
    data = bytes(data)[:19].ljust(19, b"\x00")
    return data + bytes([xor(data)])


def _chunk(kind, data):
    return len(data).to_bytes(4, "big") + kind + data + (zlib.crc32(kind + data) & 0xFFFFFFFF).to_bytes(4, "big")


def png(pixels):
    """pixels: rows of (r, g, b) -> PNG, 8 bit RGB, filter 0 (what the lamp expects)."""
    h, w = len(pixels), len(pixels[0])
    raw = b"".join(b"\x00" + bytes(v & 255 for p in row for v in p) for row in pixels)
    head = w.to_bytes(4, "big") + h.to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", head) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")


def png_pixels(data):
    """Inverse of png() (only filter 0, 8 bit RGB) – used by the self test and decode()."""
    w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    i, idat = 8, b""
    while i + 8 <= len(data):
        n, kind = int.from_bytes(data[i:i + 4], "big"), data[i + 4:i + 8]
        if kind == b"IDAT":
            idat += data[i + 8:i + 8 + n]
        i += 12 + n
    raw, rows = zlib.decompress(idat), []
    for y in range(h):
        line = raw[y * (1 + 3 * w):(y + 1) * (1 + 3 * w)]
        if line[0] != 0:
            raise ValueError("only filter 0 supported here")
        rows.append([tuple(line[1 + 3 * x:4 + 3 * x]) for x in range(w)])
    return rows


def frame_tail(ms, soft):
    """9 bytes after each frame: 00 <transition 00 hard / 32 soft> 64 01 ff <duration ms, u16 LE> 00 00."""
    return bytes([0, 0x32 if soft else 0, 0x64, 0x01, 0xFF, ms & 255, (ms >> 8) & 255, 0, 0])


def scene(frames, ms, soft):
    """frames: list of pixel images. Returns the scene parameter (starts with 0x50)."""
    head = bytearray(FILM_HEAD)
    head[8] = len(frames)
    parts = [bytes(head)]
    for px in frames:
        p, tail = png(px), frame_tail(ms, soft)
        parts.append((3 + len(p) + len(tail)).to_bytes(2, "little") + b"\x00" + len(p).to_bytes(2, "little") + p + tail)
    return b"".join(parts)


def a4_packets(effect, size=20):
    """Multi-packet upload, command 0x58: first packet carries the packet count, the middle ones their index,
    the last one A4 FF FF (may be shorter). Every packet ends with an XOR byte."""
    def with_xor(b):
        return bytes(b) + bytes([xor(bytes(b))])
    first, nxt = size - 8, size - 4
    if len(effect) <= first:
        return [with_xor(bytes([0xA4, 0, 0, 1, 2, 0, 0x58]) + effect), with_xor(bytes([0xA4, 0xFF, 0xFF]))]
    rest = len(effect) - first
    count = rest // nxt + 1 + (1 if rest % nxt else 0)
    out = [with_xor(bytes([0xA4, 0, 0, 1, count & 255, count >> 8, 0x58]) + effect[:first])]
    for i in range(1, count):
        part = effect[first + (i - 1) * nxt:first + i * nxt]
        head = bytes([0xA4, 0xFF, 0xFF]) if i == count - 1 else bytes([0xA4, i & 255, i >> 8])
        out.append(with_xor(head + part))
    return out


def speed_ms(speed):
    """Speed 1 (slow) ... 10 (fast) -> 1500 ... 200 ms per frame."""
    speed = max(1, min(10, int(speed)))
    return int(1500 - (speed - 1) * (1300 / 9))


def film_packets(frames, ms=800, soft=False, brightness=100):
    """Everything to send, in order: hex strings, plus "wait:600" before the show command.
    A single frame is doubled (the lamp wants a film)."""
    if not 1 <= len(frames) <= MAX_FRAMES:
        raise ValueError(f"1 to {MAX_FRAMES} frames")
    f = max(10, min(100, int(brightness))) / 100
    frames = [[[tuple(int(v * f) for v in p) for p in row] for row in px] for px in frames]
    if len(frames) == 1:
        frames = frames * 2
    effect = scene(frames, max(100, min(5000, int(ms))), soft)[1:] + b"\x00"   # without the leading 0x50, plus 00
    return [p.hex() for p in a4_packets(effect)] + [f"wait:{UPLOAD_PAUSE_MS}", line20(SHOW_DIY).hex()]


def decode(packets):
    """Reverse of film_packets(): hex packets -> (frames, ms, soft). Checks every XOR byte."""
    data = [bytes.fromhex(p) for p in packets if not p.startswith("wait")]
    a4 = [p for p in data if p[0] == 0xA4]
    for p in a4:
        if xor(p[:-1]) != p[-1]:
            raise ValueError("bad checksum")
    count = a4[0][4] | a4[0][5] << 8
    if len(a4) != count or a4[0][6] != 0x58 or a4[-1][1:3] != b"\xff\xff":
        raise ValueError("bad packet sequence")
    eff = b"\x50" + a4[0][7:-1] + b"".join(p[3:-1] for p in a4[1:])
    n, i, frames, ms, soft = eff[8], 9, [], 0, False
    for _ in range(n):
        size, plen = int.from_bytes(eff[i:i + 2], "little"), int.from_bytes(eff[i + 3:i + 5], "little")
        frames.append(png_pixels(eff[i + 5:i + 5 + plen]))
        tail = eff[i + 5 + plen:i + 2 + size]
        soft, ms = tail[1] == 0x32, tail[5] | tail[6] << 8
        i += 2 + size
    return frames, ms, soft


# ----------------------------------------------------------------------------------------- templates
def sparkle(brightness=100, seed=7):
    """Warm star field: every lit point has its own envelope and phase over 10 frames, below a faint glow.
    Each frame holds about the same amount of light, so the ball itself never blinks."""
    rnd, n = random.Random(seed), MAX_FRAMES
    envelope = (0, 0, 0, 0, 0, .12, .4, 1, .55, .22)
    phases = [i % n for i in range(WIDTH * HEIGHT)]
    rnd.shuffle(phases)
    frames = [[[(0, 0, 0)] * WIDTH for _ in range(HEIGHT)] for _ in range(n)]
    for y in range(HEIGHT):
        for x in range(WIDTH):
            base = (40, 14, 0) if rnd.random() < .5 else (0, 0, 0)
            star = rnd.random() < .55
            colour = (255, rnd.randint(110, 200), rnd.randint(0, 30))
            ph = phases[y * WIDTH + x]
            for k in range(n):
                a = envelope[(k + ph) % n] if star else 0
                c = tuple(int(v * a) for v in colour)
                frames[k][y][x] = c if sum(c) > sum(base) else base
    return frames


def load_film(path):
    """Film file saved by index.html: {"format": "kugelwerk-film", "frames": [hex, ...], "ms", "soft", "brightness"}."""
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    if d.get("format") != "kugelwerk-film":
        raise ValueError("not a kugelwerk film")
    frames = []
    for h in d["frames"]:
        v = bytes.fromhex(h)
        if len(v) != WIDTH * HEIGHT * 3:
            raise ValueError("frame has the wrong size")
        px = [tuple(v[i:i + 3]) for i in range(0, len(v), 3)]
        frames.append([px[y * WIDTH:(y + 1) * WIDTH] for y in range(HEIGHT)])
    return frames, int(d.get("ms", 800)), bool(d.get("soft")), int(d.get("brightness", 100))


def selftest():
    ok = True

    def check(name, cond):
        nonlocal ok
        print(("ok    " if cond else "FAIL  ") + name)
        ok = ok and cond

    frames = sparkle(100)
    pk = film_packets(frames, speed_ms(7), False, 100)
    check("all packets at most 20 bytes", all(len(bytes.fromhex(p)) <= 20 for p in pk if not p.startswith("wait")))
    check("first packet: a4 00 00 01 <count> 58", pk[0][:6] == "a40000" and pk[0][6:8] == "01" and pk[0][12:14] == "58")
    check("ends with wait + 33 05 0a fe", pk[-2] == "wait:600" and pk[-1].startswith("33050afe"))
    back, ms, soft = decode(pk)
    check("round trip: same pixels, ms, hard cut", back == frames and ms == speed_ms(7) and not soft)
    one = film_packets([frames[0]], 500, True, 50)
    b2, ms2, soft2 = decode(one)
    check("single frame is doubled, soft, dimmed", len(b2) == 2 and soft2 and ms2 == 500 and max(max(c) for r in b2[0] for c in r) <= 128)
    light = [sum(sum(c) for r in f for c in r) for f in frames]
    check("sparkle: even light in every frame", max(light) < min(light) * 1.35)
    check("speed 1 = 1500 ms, speed 10 = 200 ms", speed_ms(1) == 1500 and speed_ms(10) == 200)
    return ok


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    if argv[0] == "--selftest":
        return 0 if selftest() else 1
    opts = {"--speed": 7, "--brightness": 80}
    rest = []
    it = iter(argv)
    for a in it:
        if a in opts:
            opts[a] = int(next(it))
        else:
            rest.append(a)
    if rest[0] == "sparkle":
        packets = film_packets(sparkle(), speed_ms(opts["--speed"]), False, opts["--brightness"])
    else:
        frames, ms, soft, bright = load_film(rest[0])
        packets = film_packets(frames, ms, soft, bright)
    print("\n".join(packets))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

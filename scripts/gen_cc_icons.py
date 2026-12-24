#!/usr/bin/env python3
"""
Generates crisp white template Crab glyph PNGs for the iOS Control Center tile:
  tweak/cc/Icon@2x.png (72x72)
  tweak/cc/Icon@3x.png (108x108)
  tweak/cc/SettingsIcon@2x.png (58x58)
  tweak/cc/SettingsIcon@3x.png (87x87)
"""
import math
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cc")
os.makedirs(OUT, exist_ok=True)

def render_crab_glyph(size, pad_frac=0.14):
    buf = bytearray(size * size * 4)
    # Draw clean solid white crab silhouette on transparent background (with eye cutouts!)
    # Normalized coordinates [-1, 1] x [-1, 1]
    scale = (1.0 - 2.0 * pad_frac) * (size / 2.0)
    ox = size / 2.0
    oy = size / 2.0 + size * 0.04

    def put_px(px, py, val):
        if 0 <= px < size and 0 <= py < size:
            idx = (py * size + px) * 4
            if val > 0:
                buf[idx] = 255; buf[idx+1] = 255; buf[idx+2] = 255; buf[idx+3] = val
            else:
                buf[idx+3] = 0

    def fill_ellipse(cx, cy, rx, ry, ang=0.0, alpha=255):
        ca, sa = math.cos(-ang), math.sin(-ang)
        for py in range(size):
            ny = (py - oy) / scale
            for px in range(size):
                nx = (px - ox) / scale
                dx, dy = nx - cx, ny - cy
                lx = dx * ca - dy * sa
                ly = dx * sa + dy * ca
                if (lx / rx) ** 2 + (ly / ry) ** 2 <= 1.0:
                    put_px(px, py, alpha)

    def draw_seg(x0, y0, x1, y1, rad):
        steps = max(8, int(math.hypot(x1 - x0, y1 - y0) * scale * 2))
        for s in range(steps + 1):
            t = s / steps
            fill_ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rad, rad)

    # 6 legs
    for side in (-1, 1):
        draw_seg(side * 0.40, 0.16, side * 0.72, 0.08, 0.06)
        draw_seg(side * 0.72, 0.08, side * 0.88, 0.34, 0.055)
        draw_seg(side * 0.38, 0.25, side * 0.66, 0.26, 0.055)
        draw_seg(side * 0.66, 0.26, side * 0.78, 0.56, 0.05)
        draw_seg(side * 0.32, 0.32, side * 0.52, 0.44, 0.05)
        draw_seg(side * 0.52, 0.44, side * 0.58, 0.68, 0.048)

    # 2 raised claws
    for side in (-1, 1):
        draw_seg(side * 0.42, 0.02, side * 0.74, -0.22, 0.068)
        draw_seg(side * 0.74, -0.22, side * 0.64, -0.56, 0.068)
        # Pincer halves
        fill_ellipse(side * 0.54, -0.62, 0.20, 0.13, side * -0.55)
        fill_ellipse(side * 0.72, -0.56, 0.16, 0.10, side * 0.45)

    # Main shell
    fill_ellipse(0.0, 0.12, 0.52, 0.30)

    # Eye stalks
    for side in (-1, 1):
        draw_seg(side * 0.18, -0.10, side * 0.22, -0.34, 0.055)
        fill_ellipse(side * 0.22, -0.38, 0.10, 0.10)
        # Transparent pupil cutout for clean Apple glyph look
        fill_ellipse(side * 0.22, -0.38, 0.045, 0.045, 0.0, alpha=0)

    # Cute smiling cutout
    for i in range(-10, 11):
        t = i / 10.0
        sx = t * 0.14
        sy = 0.18 + (1.0 - t * t) * 0.045
        fill_ellipse(sx, sy, 0.028, 0.028, 0.0, alpha=0)

    raw = bytearray()
    stride = size * 4
    for y in range(size):
        raw.append(0)
        raw.extend(buf[y * stride:(y + 1) * stride])
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )

for name, sz in [
    ("Icon@2x.png", 72),
    ("Icon@3x.png", 108),
    ("SettingsIcon@2x.png", 58),
    ("SettingsIcon@3x.png", 87),
]:
    p = os.path.join(OUT, name)
    with open(p, "wb") as f:
        f.write(render_crab_glyph(sz))
    print("Generated:", p, os.path.getsize(p), "bytes")

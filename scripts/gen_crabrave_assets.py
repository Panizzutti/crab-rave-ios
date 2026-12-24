#!/usr/bin/env python3
"""
Generates assets for the native iOS SpringBoard tweak (CrabRaveOS.dylib):
1. tweak/assets/crabrave.mp3 — Authentic 8-bit Noisestorm "Crab Rave" drop (125 BPM, D minor)
2. tweak/assets/crab_0.png .. crab_5.png — Transparent 6-frame dancing Crab Rave crab sprites
"""
import math
import os
import struct
import subprocess
import tempfile
import wave
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "assets")
os.makedirs(OUT_DIR, exist_ok=True)

# -------------------------------------------------------------------------
# 1. Synthesize 8-Bit CRAB RAVE (125 BPM, D Minor, 8 bars = 15.36s loop)
# -------------------------------------------------------------------------
SR = 44100
BPM = 125.0
STEP_DUR = (60.0 / BPM) / 4.0  # 16th note = 0.12s
STEPS_PER_2BARS = 32
TOTAL_STEPS = 128  # 8 bars (4 repetitions of the iconic 2-bar hook with variation)

def midi_to_freq(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))

def pulse_wave(phase, duty=0.25):
    return 1.0 if (phase % 1.0) < duty else -1.0

def triangle_wave(phase):
    p = phase % 1.0
    return 4.0 * p - 1.0 if p < 0.5 else 3.0 - 4.0 * p

# Exact 32-step (2-bar) Noisestorm Crab Rave hook in D Minor:
# D5=74, Bb5=82, G5=79, A5=81, F5=77, C5=72, E5=76, A4=69
HOOK_A = [
    74, 0, 82, 0,  79, 0, 79, 74,   0, 74, 81, 0,  77, 0, 77, 74,
     0, 74, 81, 0,  77, 0, 77, 0,   72, 0, 72, 0,  76, 0, 76, 77,
]
HOOK_B = [
    74, 0, 82, 0,  79, 0, 79, 74,   0, 74, 81, 0,  77, 0, 77, 74,
     0, 74, 81, 0,  77, 0, 77, 0,   72, 0, 72, 0,  76, 0, 77, 76,
]
MELODY = HOOK_A + HOOK_B + HOOK_A + HOOK_B

# 2-bar chord progression: Dm (bar 0 beats 1-2.5) -> Bb (bar 0 beats 2.5-4) -> Gm (bar 1 beats 1-2.5) -> C/A (bar 1 beats 2.5-4)
def bass_midi_for_step(step32):
    if step32 < 9:
        return 38  # D2
    elif step32 < 16:
        return 46  # Bb2
    elif step32 < 24:
        return 43  # G2
    elif step32 < 28:
        return 36  # C2
    else:
        return 45  # A2

def chord_for_step(step32):
    if step32 < 9:
        return [62, 65, 69]  # Dm
    elif step32 < 16:
        return [58, 62, 65]  # Bb
    elif step32 < 24:
        return [55, 58, 62]  # Gm
    else:
        return [60, 64, 67]  # C

samples_per_step = int(round(SR * STEP_DUR))
total_samples = samples_per_step * TOTAL_STEPS

lfsr = 0x5A5A
def nes_noise():
    global lfsr
    bit = ((lfsr >> 0) ^ (lfsr >> 1)) & 1
    lfsr = (lfsr >> 1) | (bit << 14)
    return 1.0 if (lfsr & 1) else -1.0

p_lead = 0.0
p_lead2 = 0.0
p_arp = 0.0
p_bass = 0.0
cur_note = 0
note_age = 0

pcm = bytearray()
for i in range(total_samples):
    step = i // samples_per_step
    step32 = step % 32
    step4 = step % 4  # 1 beat = 4 sixteenth notes (4-on-the-floor kick!)
    pos_in_step = (i % samples_per_step) / samples_per_step
    pos_in_beat = ((i % (samples_per_step * 4))) / (samples_per_step * 4)

    if i % samples_per_step == 0:
        n = MELODY[step]
        if n > 0:
            cur_note = n
            note_age = 0
    note_age += 1

    # Tropical plucked 8-bit steel-pan pulse lead (dual detuned square + fast decay!)
    s_lead = 0.0
    if cur_note > 0:
        t_note = note_age / SR
        env = math.exp(-t_note * 7.5) * 0.85 + 0.15 * max(0.0, 1.0 - t_note * 3.5)
        # tiny pitch-pluck attack transient like steel drum
        pluck = 1.0 + 0.03 * math.exp(-t_note * 90.0)
        f1 = midi_to_freq(cur_note) * pluck
        p_lead += f1 / SR
        p_lead2 += (f1 * 1.004) / SR
        s_lead = (pulse_wave(p_lead, 0.25) * 0.65 + pulse_wave(p_lead2, 0.5) * 0.35) * env * 0.36

    # Sidechain pump envelope (ducks on every quarter-note kick, classic Crab Rave bounce!)
    sidechain = min(1.0, 0.2 + pos_in_beat * 1.6)

    # 8-bit chord shimmer arpeggio
    ch = chord_for_step(step32)
    arp_m = ch[(i // int(SR / 60)) % 3] + 12
    p_arp += midi_to_freq(arp_m) / SR
    s_arp = pulse_wave(p_arp, 0.125) * sidechain * 0.11

    # Pumping sub + octave 8-bit bass
    bm = bass_midi_for_step(step32) + (12 if (step4 == 2) else 0)
    p_bass += midi_to_freq(bm) / SR
    s_bass = (triangle_wave(p_bass) * 0.75 + pulse_wave(p_bass, 0.5) * 0.25) * sidechain * 0.34

    # 4-on-the-floor house kick + clap on beats 2 & 4 + offbeat hi-hat
    s_drum = 0.0
    if step4 == 0 and pos_in_step < 0.45:
        u = pos_in_step / 0.45
        kf = 155.0 * ((1.0 - u) ** 2.4) + 44.0
        s_drum += math.sin(2.0 * math.pi * kf * (pos_in_step * STEP_DUR)) * (1.0 - u) * 0.44
    if (step % 8 == 4) and pos_in_step < 0.42:
        u = pos_in_step / 0.42
        s_drum += nes_noise() * ((1.0 - u) ** 1.4) * 0.26
    if step4 == 2 and pos_in_step < 0.22:
        u = pos_in_step / 0.22
        s_drum += nes_noise() * (1.0 - u) * 0.13

    mix = max(-0.98, min(0.98, s_lead + s_arp + s_bass + s_drum))
    pcm += struct.pack("<h", int(mix * 32000))

wav_path = os.path.join(tempfile.gettempdir(), "crabrave.wav")
mp3_path = os.path.join(OUT_DIR, "crabrave.mp3")
with wave.open(wav_path, "wb") as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes(bytes(pcm))

subprocess.run([
    "ffmpeg", "-y", "-loglevel", "error",
    "-i", wav_path,
    "-codec:a", "libmp3lame", "-b:a", "128k",
    mp3_path
], check=True)
print("Generated 8-bit Crab Rave MP3:", mp3_path, os.path.getsize(mp3_path), "bytes")

# -------------------------------------------------------------------------
# 2. Render 6-Frame Animated Crab Rave Crab (Transparent RGBA PNGs, 220x170)
# -------------------------------------------------------------------------
W, H = 220, 170

def draw_crab_frame(frame_idx, total_frames=6):
    # Smooth dance phase [0, 2*pi)
    ph = (2.0 * math.pi * frame_idx) / total_frames
    # Side-to-side sway + energetic up-and-down rave squat!
    sway_x = math.sin(ph) * 14.0
    bob_y = abs(math.sin(ph * 2.0)) * 11.0 - 4.0
    tilt = math.sin(ph) * 0.11  # body rock angle

    # Buffer RGBA
    buf = bytearray(W * H * 4)

    def put_px(x, y, r, g, b, a=255):
        if 0 <= x < W and 0 <= y < H:
            idx = (y * W + x) * 4
            if a == 255 or buf[idx + 3] == 0:
                buf[idx] = r; buf[idx+1] = g; buf[idx+2] = b; buf[idx+3] = a

    # Quantize coordinates onto a 2x2 crisp retro pixel-art grid so it looks badass 8-bit!
    GRID = 3

    def fill_circle(cx, cy, rad, col, outline=(45, 12, 8)):
        r_out = rad + GRID
        x0 = max(0, int((cx - r_out) // GRID) * GRID)
        x1 = min(W - 1, int((cx + r_out) // GRID) * GRID)
        y0 = max(0, int((cy - r_out) // GRID) * GRID)
        y1 = min(H - 1, int((cy + r_out) // GRID) * GRID)
        for gy in range(y0, y1 + 1, GRID):
            for gx in range(x0, x1 + 1, GRID):
                d = math.hypot(gx - cx, gy - cy)
                c = None
                if d <= rad:
                    c = col
                elif outline and d <= rad + GRID * 0.95:
                    c = outline
                if c:
                    for dy in range(GRID):
                        for dx in range(GRID):
                            put_px(gx + dx, gy + dy, c[0], c[1], c[2], 255)

    def fill_ellipse(cx, cy, rx, ry, angle, col, hi_col=None, sh_col=None, outline=(45, 12, 8)):
        ca, sa = math.cos(-angle), math.sin(-angle)
        pad = max(rx, ry) + GRID * 2
        x0 = max(0, int((cx - pad) // GRID) * GRID)
        x1 = min(W - 1, int((cx + pad) // GRID) * GRID)
        y0 = max(0, int((cy - pad) // GRID) * GRID)
        y1 = min(H - 1, int((cy + pad) // GRID) * GRID)
        for gy in range(y0, y1 + 1, GRID):
            for gx in range(x0, x1 + 1, GRID):
                dx0, dy0 = gx - cx, gy - cy
                lx = dx0 * ca - dy0 * sa
                ly = dx0 * sa + dy0 * ca
                norm = math.hypot(lx / rx, ly / ry)
                norm_out = math.hypot(lx / (rx + GRID), ly / (ry + GRID))
                c = None
                if norm <= 1.0:
                    c = col
                    if hi_col and (ly / ry < -0.35) and (abs(lx / rx) < 0.65):
                        c = hi_col
                    elif sh_col and (ly / ry > 0.42):
                        c = sh_col
                elif outline and norm_out <= 1.0:
                    c = outline
                if c:
                    for dy in range(GRID):
                        for dx in range(GRID):
                            put_px(gx + dx, gy + dy, c[0], c[1], c[2], 255)

    def draw_seg(x0, y0, x1, y1, rad, col):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / (GRID * 0.7)))
        for s in range(steps + 1):
            t = s / steps
            fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rad + GRID, (45, 12, 8), outline=None)
        for s in range(steps + 1):
            t = s / steps
            fill_circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, rad, col, outline=None)

    cx = W / 2.0 + sway_x
    cy = 96.0 + bob_y

    C_MAIN = (239, 68, 35)      # Crab Rave vibrant red-orange
    C_DARK = (185, 38, 20)      # Deep crab red shadow
    C_HIGH = (253, 146, 72)     # Tropical sun highlight
    C_BELLY = (251, 191, 116)   # Warm underbelly

    # 1. Six jointed dancing crab legs (3 left, 3 right) anchoring toward ground while body sways
    for side in (-1, 1):
        for leg_i in range(3):
            hip_x = cx + side * (30 + leg_i * 7)
            hip_y = cy + 16 + leg_i * 4
            step_lift = max(0.0, math.sin(ph * 2.0 + leg_i * 1.3 + (0 if side < 0 else math.pi))) * 9.0
            knee_x = cx + side * (58 + leg_i * 11)
            knee_y = cy + 6 + leg_i * 7 - step_lift
            foot_x = (W / 2.0) + side * (56 + leg_i * 15) + sway_x * 0.35
            foot_y = 152.0 - leg_i * 3 - step_lift
            draw_seg(hip_x, hip_y, knee_x, knee_y, 5.0, C_DARK)
            draw_seg(knee_x, knee_y, foot_x, foot_y, 4.0, C_MAIN)

    # 2. Two big pumping rave claws! (Alternating/pumping high in the air!)
    for side in (-1, 1):
        pump = math.sin(ph * 2.0 + (0.0 if side < 0 else math.pi)) * 14.0
        sh_x = cx + side * 34
        sh_y = cy - 6
        el_x = cx + side * 62
        el_y = cy - 26 - pump * 0.5
        cl_x = cx + side * 56
        cl_y = cy - 56 - pump
        draw_seg(sh_x, sh_y, el_x, el_y, 6.0, C_DARK)
        draw_seg(el_x, el_y, cl_x, cl_y, 6.0, C_MAIN)
        # Pincer outer & inner jaws snapping open/shut!
        snap = 0.25 + 0.22 * abs(math.sin(ph * 2.0))
        fill_ellipse(cl_x - side * 5, cl_y, 17, 12, side * (-0.5 - snap), C_MAIN, C_HIGH, C_DARK)
        fill_ellipse(cl_x + side * 8, cl_y + 2, 14, 9, side * (0.45 + snap), C_MAIN, C_HIGH, C_DARK)

    # 3. Crab shell carapace
    fill_ellipse(cx, cy + 8, 44, 24, tilt, C_BELLY, None, C_DARK)
    fill_ellipse(cx, cy, 48, 28, tilt, C_MAIN, C_HIGH, C_DARK)

    # 4. Tall Crab Rave eye stalks + expressive eyes
    for side in (-1, 1):
        ex0 = cx + side * 15
        ey0 = cy - 20
        ex1 = ex0 + math.sin(ph) * 3.0 + side * 2
        ey1 = ey0 - 18
        draw_seg(ex0, ey0, ex1, ey1, 4.0, C_DARK)
        fill_circle(ex1, ey1 - 3, 7.5, (20, 20, 25))
        fill_circle(ex1 - 2, ey1 - 5, 2.8, (255, 255, 255), outline=None)

    # 5. Happy Crab Rave smile
    for sx in range(-10, 11, GRID):
        sy = int(4.0 - (sx * sx) / 36.0)
        fill_circle(cx + sx, cy + 9 + sy, 1.8, (45, 12, 8), outline=None)

    return bytes(buf)

def save_rgba_png(path, w, h, rgba_bytes):
    raw = bytearray()
    stride = w * 4
    for y in range(h):
        raw.append(0)
        raw.extend(rgba_bytes[y * stride:(y + 1) * stride])
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as f:
        f.write(png)

for idx in range(6):
    p = os.path.join(OUT_DIR, f"crab_{idx}.png")
    save_rgba_png(p, W, H, draw_crab_frame(idx, 6))
    print("Generated sprite:", p, os.path.getsize(p), "bytes")

#!/usr/bin/env python3
"""Generate AppIcon.icns (dark rounded square, coral camera lens). stdlib only; needs macOS sips + iconutil."""
import zlib, struct, math, subprocess, os, sys, tempfile
N = 512
def px(x, y):
    cx = cy = N / 2; u, v = x - cx, y - cy
    # rounded square mask
    r = N * 0.22; a = N * 0.44
    dx, dy = max(abs(u) - (a - r), 0), max(abs(v) - (a - r), 0)
    if math.hypot(dx, dy) > r: return (0, 0, 0, 0)
    d = math.hypot(u, v)
    bg = (22, 24, 27)
    if d < N * 0.30 and d > N * 0.23: return (217, 119, 87, 255)       # coral ring
    if d <= N * 0.23:
        t = d / (N * 0.23); g = int(46 - 24 * t)
        if math.hypot(u + N * 0.06, v + N * 0.06) < N * 0.05: return (255, 255, 255, 230)  # highlight
        if d < N * 0.11: return (217, 119, 87, 255)                      # pupil
        return (g, g + 2, g + 6, 255)
    return bg + (255,)
rows = []
for y in range(N):
    row = bytearray([0])
    for x in range(N): row += bytes(px(x, y))
    rows.append(bytes(row))
raw = b"".join(rows)
def chunk(t, d): c = struct.pack(">I", len(d)) + t + d; return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", N, N, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
out = sys.argv[1]
with tempfile.TemporaryDirectory() as t:
    base = os.path.join(t, "base.png"); open(base, "wb").write(png)
    iset = os.path.join(t, "AppIcon.iconset"); os.mkdir(iset)
    for s in (16, 32, 128, 256, 512):
        for scale in (1, 2):
            px_ = s * scale
            if px_ > N: continue
            name = f"icon_{s}x{s}{'@2x' if scale == 2 else ''}.png"
            subprocess.run(["sips", "-z", str(px_), str(px_), base, "--out", os.path.join(iset, name)], check=True, capture_output=True)
    subprocess.run(["iconutil", "-c", "icns", iset, "-o", out], check=True)

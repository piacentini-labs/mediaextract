"""Génère l'icône MediaExtract (PNG + ICO multi-tailles) sans aucune dépendance."""
import math
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "img")


def lerp(a, b, t):
    return a + (b - a) * t


def rr_sdf(x, y, cx, cy, hw, hh, r):
    qx, qy = abs(x - cx) - hw + r, abs(y - cy) - hh + r
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def in_poly(x, y, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def render(size, ss=4):
    S = size * ss
    px = bytearray()
    # Formes en coordonnées unitaires (0..1)
    arrow = [(0.43, 0.20), (0.57, 0.20), (0.57, 0.47), (0.69, 0.47), (0.50, 0.66), (0.31, 0.47), (0.43, 0.47)]
    for py in range(size):
        for pxl in range(size):
            acc = [0.0, 0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    x = (pxl * ss + sx + 0.5) / S
                    y = (py * ss + sy + 0.5) / S
                    d = rr_sdf(x, y, 0.5, 0.5, 0.46, 0.46, 0.22)
                    if d > 0:
                        continue
                    t = (x + y) / 2
                    # Dégradé violet → magenta → rose
                    if t < 0.55:
                        k = t / 0.55
                        c = (lerp(109, 168, k), lerp(40, 54, k), lerp(217, 233, k))
                    else:
                        k = (t - 0.55) / 0.45
                        c = (lerp(168, 236, k), lerp(54, 72, k), lerp(233, 153, k))
                    # Reflet doux en haut
                    if y < 0.5:
                        g = (0.5 - y) * 0.35
                        c = tuple(lerp(v, 255, g * 0.5) for v in c)
                    white = in_poly(x, y, arrow) or (abs(rr_sdf(x, y, 0.5, 0.775, 0.24, 0.045, 0.045)) < 1 and rr_sdf(x, y, 0.5, 0.775, 0.24, 0.045, 0.045) <= 0)
                    if white:
                        c = (255, 255, 255)
                    acc[0] += c[0]
                    acc[1] += c[1]
                    acc[2] += c[2]
                    acc[3] += 255
            n = ss * ss
            a = acc[3] / n
            if a > 0:
                px += bytes((int(acc[0] / (acc[3] / 255)), int(acc[1] / (acc[3] / 255)), int(acc[2] / (acc[3] / 255)), int(a)))
            else:
                px += b"\0\0\0\0"
    return bytes(px)


def png(size, rgba):
    raw = b"".join(b"\0" + rgba[y * size * 4:(y + 1) * size * 4] for y in range(size))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    os.makedirs(OUT, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    pngs = {s: png(s, render(s, 4 if s <= 64 else 3)) for s in sizes}
    with open(os.path.join(OUT, "icon.png"), "wb") as f:
        f.write(pngs[256])
    with open(os.path.join(OUT, "icon-64.png"), "wb") as f:
        f.write(pngs[64])
    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries, data = b"", b""
    for s in sizes:
        d = pngs[s]
        entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(d), offset + len(data))
        data += d
    with open(os.path.join(OUT, "icon.ico"), "wb") as f:
        f.write(header + entries + data)
    print("icônes écrites dans", OUT)


if __name__ == "__main__":
    main()

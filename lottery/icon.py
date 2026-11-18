"""
Generates the home-screen icon as a PNG, with no third-party imaging library.

iOS wants a real raster apple-touch-icon; it will not take an SVG. Pillow is
not installed and is not worth a dependency for one flat graphic, so this
writes the PNG by hand: raw RGB scanlines, filter byte 0, zlib deflate, three
chunks. The artwork is an owl with two gold coins for eyes: "wise" for the
name ScratchWise, coins for the money a ticket does or does not return.
Shapes are drawn from signed distances, so edges are smooth at any size.
"""

import base64
import struct
import zlib

PINE = (46, 107, 94)
PINE_DK = (30, 74, 65)
TAIL = (157, 179, 172)
EDGE = (207, 206, 197)
PAPER = (245, 245, 241)
GOLD = (224, 169, 59)


def _chunk(tag, data):
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def png(width, height, pixel):
    """pixel(x, y) -> (r, g, b). Returns PNG bytes."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # filter: none
        for x in range(width):
            raw.extend(pixel(x, y))
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + _chunk(b"IEND", b"")
    )


# Artwork on a 160-unit square. Each layer is painted over the one before.
_BROW = [(32, 42), (58, 58), (80, 50), (102, 58), (128, 42), (124, 76), (36, 76)]
_BEAK = [(70, 108), (90, 108), (80, 128)]
_EYES = (52, 108)  # x of each eye centre; both sit at y = 84
_EYE_Y = 84


def _circle(x, y, cx, cy, r):
    """Signed distance to a circle: negative inside."""
    return ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 - r


def _polygon(x, y, pts):
    """Signed distance to a simple polygon: negative inside."""
    inside = False
    best = 1e18
    n = len(pts)
    for i in range(n):
        ax, ay = pts[i]
        bx, by = pts[(i + 1) % n]
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            inside = not inside
        ex, ey = bx - ax, by - ay
        t = ((x - ax) * ex + (y - ay) * ey) / (ex * ex + ey * ey)
        t = 0.0 if t < 0 else 1.0 if t > 1 else t
        d = (x - ax - t * ex) ** 2 + (y - ay - t * ey) ** 2
        if d < best:
            best = d
    return -(best ** 0.5) if inside else best ** 0.5


def app_icon(size=180):
    """An owl with gold coin eyes on a dark pine ground."""
    scale = size / 160.0

    def layers(x, y):
        yield _polygon(x, y, _BROW), PINE
        for cx in _EYES:
            yield _circle(x, y, cx, _EYE_Y, 30), GOLD
            yield _circle(x, y, cx, _EYE_Y, 19), PAPER
            yield _circle(x, y, cx, _EYE_Y, 9), PINE_DK
            yield _circle(x, y, cx + 3.5, _EYE_Y - 3.5, 2.6), PAPER
        yield _polygon(x, y, _BEAK), PAPER

    def pixel(px, py):
        x = (px + 0.5) / scale
        y = (py + 0.5) / scale
        if not (20 < x < 140 and 40 < y < 130):
            return PINE_DK
        r, g, b = PINE_DK
        for dist, (cr, cg, cb) in layers(x, y):
            cover = 0.5 - dist * scale  # one pixel of smoothing at the edge
            if cover <= 0:
                continue
            if cover > 1:
                cover = 1.0
            r += (cr - r) * cover
            g += (cg - g) * cover
            b += (cb - b) * cover
        return (int(r + 0.5), int(g + 0.5), int(b + 0.5))

    return png(size, size, pixel)


def data_uri(size=180):
    return "data:image/png;base64," + base64.b64encode(app_icon(size)).decode("ascii")


if __name__ == "__main__":
    import os

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for s in (180, 192, 512):
        path = os.path.join(root, "pwa", "icon-%d.png" % s)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(app_icon(s))
        print("wrote %s (%d bytes)" % (path, os.path.getsize(path)))

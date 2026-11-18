"""
Generates the home-screen icon as a PNG, with no third-party imaging library.

iOS wants a real raster apple-touch-icon; it will not take an SVG. Pillow is
not installed and is not worth a dependency for one flat graphic, so this
writes the PNG by hand: raw RGB scanlines, filter byte 0, zlib deflate, three
chunks. The artwork is the same stacked return bar the app is built around -
reachable, tail, edge - so the icon says what the app measures.
"""

import base64
import struct
import zlib

PINE = (46, 107, 94)
PINE_DK = (30, 74, 65)
TAIL = (157, 179, 172)
EDGE = (207, 206, 197)
PAPER = (245, 245, 241)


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


def app_icon(size=180):
    """Three stacked bars of decreasing reach on a dark pine ground."""
    unit = size / 180.0
    pad = 30 * unit
    bar_h = 22 * unit
    gap = 14 * unit
    top = (size - (3 * bar_h + 2 * gap)) / 2
    full = size - 2 * pad
    # each row: how far the reachable segment runs, and where tail ends
    rows = [(0.86, 0.94), (0.68, 0.88), (0.46, 0.72)]

    def pixel(x, y):
        for i, (reach, tail) in enumerate(rows):
            y0 = top + i * (bar_h + gap)
            if y0 <= y < y0 + bar_h and pad <= x < pad + full:
                t = (x - pad) / full
                if t < reach:
                    return PINE
                if t < tail:
                    return TAIL
                return EDGE
        return PINE_DK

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

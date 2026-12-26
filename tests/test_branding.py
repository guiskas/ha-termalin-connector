"""Check the app's two transparent PNG files without third-party dependencies."""
from pathlib import Path
import struct
import zlib

root = Path(__file__).resolve().parents[1] / "termalin"
for name, expected in (("icon.png", (128, 128)), ("logo.png", (250, 100))):
    data = (root / name).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", name
    pos = 8
    types = []
    while pos < len(data):
        size = struct.unpack_from(">I", data, pos)[0]
        kind = data[pos+4:pos+8]
        payload = data[pos+8:pos+8+size]
        crc = struct.unpack_from(">I", data, pos+8+size)[0]
        assert zlib.crc32(kind + payload) & 0xFFFFFFFF == crc, (name, kind)
        if kind == b"IHDR":
            w, h, depth, color, *_ = struct.unpack(">IIBBBBB", payload)
            assert (w, h) == expected and depth == 8 and color == 6, (name, w, h)
        types.append(kind)
        pos += size + 12
    assert pos == len(data) and types[0] == b"IHDR" and b"IDAT" in types and types[-1] == b"IEND", name
    print(f"PASS {name}: {expected[0]}x{expected[1]} RGBA PNG")

"""Generate the original neutral fallback icon; never overwrite the permitted brand artwork."""
from pathlib import Path
import math
import struct
import zlib

SIZE = 128
SAMPLES = 4


def segment_distance(x, y, ax, ay, bx, by):
    t = max(0, min(1, ((x-ax)*(bx-ax)+(y-ay)*(by-ay))/((bx-ax)**2+(by-ay)**2)))
    return math.hypot(x-ax-t*(bx-ax), y-ay-t*(by-ay))


def rounded(x, y, x1, y1, x2, y2, r):
    px = abs(x-(x1+x2)/2)-(x2-x1)/2+r
    py = abs(y-(y1+y2)/2)-(y2-y1)/2+r
    return math.hypot(max(px,0), max(py,0)) + min(max(px,py),0) <= r


def pixel(x, y):
    if not rounded(x,y,4,4,124,124,25):
        return (0,0,0,0)
    c = (17,30,47,255)
    if rounded(x,y,20,24,108,104,11):
        c = (76,169,186,255)
    if rounded(x,y,24,28,104,100,8):
        c = (30,49,66,255)
    if min(segment_distance(x,y,39,48,57,64),segment_distance(x,y,57,64,39,80)) < 3.2:
        c = (142,239,222,255)
    if segment_distance(x,y,66,80,87,80) < 3.0:
        c = (142,239,222,255)
    return c


def chunk(name, data):
    return struct.pack('>I',len(data))+name+data+struct.pack('>I',zlib.crc32(name+data)&0xffffffff)


rows=[]
for y in range(SIZE):
    row=bytearray([0])
    for x in range(SIZE):
        samples=[pixel(x+(sx+.5)/SAMPLES,y+(sy+.5)/SAMPLES) for sy in range(SAMPLES) for sx in range(SAMPLES)]
        alpha=sum(s[3] for s in samples)
        rgb=[round(sum(s[k]*s[3] for s in samples)/alpha) if alpha else 0 for k in range(3)]
        row.extend((*rgb,round(alpha/len(samples))))
    rows.append(row)
png=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',SIZE,SIZE,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b'')
(Path(__file__).resolve().parent/'neutral-icon.png').write_bytes(png)

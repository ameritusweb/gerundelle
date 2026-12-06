"""Check the STLs print3d.py writes: every edge shared by exactly two triangles in opposite directions (watertight, consistently
oriented), positive signed volume, bounding box. Usage: python check_stl.py stl/tiles/*.stl"""
import glob
import struct
import sys
from collections import Counter


def read_stl(path):
    with open(path, "rb") as f:
        f.read(80)
        n = struct.unpack("<I", f.read(4))[0]
        tris = []
        for _ in range(n):
            data = struct.unpack("<12fH", f.read(50))
            tris.append(((data[3], data[4], data[5]), (data[6], data[7], data[8]), (data[9], data[10], data[11])))
    return tris


def check(path):
    tris = read_stl(path)
    edges = Counter()
    vol = 0.0
    lo = [1e9] * 3
    hi = [-1e9] * 3
    for a, b, c in tris:
        for p, q in ((a, b), (b, c), (c, a)):
            edges[(p, q)] += 1
        vol += (a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])) / 6
        for p in (a, b, c):
            for k in range(3):
                lo[k] = min(lo[k], p[k])
                hi[k] = max(hi[k], p[k])
    bad = 0
    for (p, q), n in edges.items():
        if n != 1 or edges.get((q, p), 0) != 1:
            bad += 1
    size = tuple(round(hi[k] - lo[k], 2) for k in range(3))
    return len(tris), bad, vol / 1000.0, size


if __name__ == "__main__":
    paths = [p for a in sys.argv[1:] for p in glob.glob(a)]
    total_bad = 0
    vols = []
    for p in paths:
        n, bad, vol, size = check(p)
        total_bad += bad
        vols.append(vol)
        if bad or len(paths) <= 12:
            print(f"{p}: {n} triangles, {bad} bad edges, {vol:.2f} cm3, {size} mm")
    print(f"{len(paths)} files, {total_bad} bad edges in all, volume {sum(vols):.1f} cm3 (min {min(vols):.2f}, max {max(vols):.2f})")

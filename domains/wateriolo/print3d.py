"""Wateriolo as a 3-D printed tabletop set: STL files for the 126 directed tiles, print plates, and a tray.

The game (PLAN.md sec. 1): an 11 x 11 grid of tiles, each a 3 x 3 of sub-cells holding one pipe with an entrance and an exit on
different sides; a tile can be turned a quarter turn or mirrored left to right; water fills every pipe connected to the outside; a
pipe scores 1.2 a sub-cell along its grain (entrance to exit) and 0.8 against it.

The physical version (the user's design, 2026-12-05): a tile is the pipe's negative space, a flat 5 mm slab of the brick with the
pipe's sub-cells cut right through. String laid in the open channel is the water. Turned over, the slab is its own mirror image, so
the game's flip is a physical flip, and every tile prints flat with no supports.

What the slab needs beyond brick and void, each from the game's rules:

- Lips. A pipe cell on the tile's edge that is not a port would be open to that edge, and a corner port opens to one side only; so a
  2.8 mm lip closes every such side. Only the entrance and the exit open.
- Partitions. Two pipe cells side by side that are not consecutive in the path are separate lengths of pipe with a wall between them;
  without it a spiral or snake is one open pit. A 2.8 mm wall stands astride every such shared edge.
- Dams. A pipe from one side to another cuts the brick into two banks, so every tile would fall into pieces. A dam 2.8 mm thick
  crosses the channel at the pipe's middle cell, square to the flow there, running through any parallel pipe cells until it lands on
  solid both ways (with the partitions one dam joins every tile). Where the dam crosses a pipe cell's middle an arched notch, 5 mm
  wide and 1.5 mm high at the crown, is cut on both faces: the string crosses there, and the notch marks it as a dam, not a wall. The
  arch is a half-ellipse, vertical where it springs from the dam, so the bottom face's notch ceiling prints as a steep overhang that
  flattens only at the crown, no flat bridge.
- The exit. The grain needs marking and must survive the flip, so the exit mouth narrows to a nozzle (two teeth, full height) for its
  last 4 mm; the entrance mouth is the channel's full width.

Everything is a height map on a 27 x 27 grid per tile (1.41 mm a pixel), written as a watertight binary STL with no library. A
pixel is solid (0 to 5 mm), void, or part of a notch, whose height map is refined to 0.24 mm steps across the arch. The tray is 11 x 11 pockets in nine sections (4+4+3 tiles a side).

Usage (from this folder, C:/python311/python print3d.py):
    --out DIR          output folder (default stl/)
    --tiles            one STL per directed tile (tile_001.stl .. tile_126.stl)
    --tray             the nine tray sections
    --preview          catalog.txt (every tile drawn, numbered) and catalog.png (top view of each tile)
    --deal SEED        deal_SEED.txt: the 11 x 11 layout of the game's seed as tile numbers, turns and flips
    --all              tiles, tray, preview
Print plates (3MF, one object a part, packed for the A1 mini): build_plates.py.
"""
import argparse
import math
import os
import random
import struct
from collections import deque

import tiles

INCH = 25.4
TILE = 1.5 * INCH                 # 38.1 mm
PX_PER_CELL = 9                   # pixels across a sub-cell
PX = tiles.N * PX_PER_CELL        # 27 pixels across a tile
PIX = TILE / PX                   # 1.411 mm
THICK = 5.0
LIP_PX = 2                        # 2.8 mm
DAM_PX = 2                        # 2.8 mm
PARTITION_PX = 2                  # 2.8 mm, the pipe wall between side-by-side runs
NOTCH_W = 5.0                     # the arch's span along the dam, mm
NOTCH_DEPTH = 1.5                 # the arch's rise, each face; 2 mm left between
NOTCH_SUB = 6                     # height-map steps per pixel across the arch
NOZZLE = ((2, 2, 1),)             # teeth: pixels taken from each side of the exit mouth, by depth from the edge

SOLID, VOID, DAM, NOTCH_NS, NOTCH_EW = 0, 1, 2, 3, 4      # a notch on a dam running N-S (its arch spans y) or E-W (x)
NOTCHES = (NOTCH_NS, NOTCH_EW)

# Tray
POCKET_CLEAR = 0.5                # a pocket is TILE + this
WALL = 1.6
WALL_HALF = 0.8                   # the wall at a seam between sections (two sections meet, half each)
TRAY_FLOOR = 1.2
TRAY_WALL_H = 1.5
GRID = 11
SECTIONS = (4, 4, 3)



# ----------------------------------------------------------------------------------------------------------------------------
# Height-map mesh: columns on an irregular grid, each a box from zlo to zhi (or None), written as a watertight STL.

def _quad(a, b, c, d):
    """Two triangles for the quad a-b-c-d (counter-clockwise seen from the outside)."""
    return [(a, b, c), (a, c, d)]


def heightmap_mesh(xs, ys, cols):
    """xs, ys: breakpoints (len nx+1, ny+1); cols[i][j]: (zlo, zhi) for the column xs[i]..xs[i+1], ys[j]..ys[j+1], or None."""
    nx, ny = len(xs) - 1, len(ys) - 1
    tris = []
    # every wall is split at every height in the model, so vertical edges match edge for edge (no T-junctions)
    levels = sorted({z for row in cols for c in row if c is not None for z in c})

    def col(i, j):
        if 0 <= i < nx and 0 <= j < ny:
            return cols[i][j]
        return None

    for i in range(nx):
        x0, x1 = xs[i], xs[i + 1]
        for j in range(ny):
            c = col(i, j)
            if c is None:
                continue
            zlo, zhi = c
            y0, y1 = ys[j], ys[j + 1]
            tris += _quad((x0, y0, zhi), (x1, y0, zhi), (x1, y1, zhi), (x0, y1, zhi))
            tris += _quad((x0, y0, zlo), (x0, y1, zlo), (x1, y1, zlo), (x1, y0, zlo))
            for di, dj in ((1, 0), (0, 1)):
                tris += _wall(c, col(i + di, j + dj), x0, x1, y0, y1, di, dj, levels)
            if col(i - 1, j) is None:
                tris += _wall(c, None, x0, x1, y0, y1, -1, 0, levels)
            if col(i, j - 1) is None:
                tris += _wall(c, None, x0, x1, y0, y1, 0, -1, levels)
    return tris


def _wall(c, n, x0, x1, y0, y1, di, dj, levels):
    """The exposed wall between column c and its neighbour n (None: air) on the side (di, dj) of c."""
    alo, ahi = c
    blo, bhi = n if n is not None else (0.0, 0.0)
    pieces = []
    for z0, z1 in zip(levels, levels[1:]):
        ina = alo <= z0 and z1 <= ahi
        inb = n is not None and blo <= z0 and z1 <= bhi
        if ina and not inb:
            pieces.append((z0, z1, +1))      # material on c's side, air on n's: normal points toward n
        elif inb and not ina:
            pieces.append((z0, z1, -1))      # normal points back toward c
    out = []
    for z0, z1, sgn in pieces:
        if di == 1:        # plane x = x1
            q = ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))
        elif di == -1:     # plane x = x0, facing -x
            q = ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
        elif dj == 1:      # plane y = y1
            q = ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
        else:              # plane y = y0, facing -y
            q = ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
        if sgn < 0:
            q = (q[1], q[0], q[3], q[2])
        out += _quad(*q)
    return out


def write_stl(path, tris):
    with open(path, "wb") as f:
        f.write(b"wateriolo".ljust(80, b"\0"))
        f.write(struct.pack("<I", len(tris)))
        for a, b, c in tris:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
            m = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
            f.write(struct.pack("<3f", n[0] / m, n[1] / m, n[2] / m))
            for p in (a, b, c):
                f.write(struct.pack("<3f", *p))
            f.write(b"\0\0")


def translate(tris, dx, dy, dz=0.0):
    return [tuple((x + dx, y + dy, z + dz) for x, y, z in t) for t in tris]


# ----------------------------------------------------------------------------------------------------------------------------
# A tile as a 27 x 27 pixel map.

def _side_between(a, b):
    return {(-1, 0): "N", (1, 0): "S", (0, -1): "W", (0, 1): "E"}[(b[0] - a[0], b[1] - a[1])]


def _fill(pix, r0, r1, c0, c1, v):
    for r in range(r0, r1):
        for c in range(c0, c1):
            pix[r][c] = v


def _pieces(pix, solid):
    """The number of 4-connected pieces among pixels for which solid(value) holds."""
    seen = set()
    n = 0
    for r in range(PX):
        for c in range(PX):
            if solid(pix[r][c]) and (r, c) not in seen:
                n += 1
                q = deque([(r, c)])
                seen.add((r, c))
                while q:
                    a, b = q.popleft()
                    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        t = (a + dr, b + dc)
                        if 0 <= t[0] < PX and 0 <= t[1] < PX and solid(pix[t[0]][t[1]]) and t not in seen:
                            seen.add(t)
                            q.append(t)
    return n


def _dam_pixels(pix, cell, orient):
    """A bar DAM_PX wide along the cell's middle line (orient 'NS' or 'EW'), run both ways through void until it meets solid.
    None if it would run off the tile (through a mouth)."""
    r, c = cell
    lo = PX_PER_CELL // 2 - DAM_PX // 2
    lanes = tuple(range(lo, lo + DAM_PX))
    out = []
    for d in (-1, 1):
        k = (r if orient == "NS" else c) * PX_PER_CELL + PX_PER_CELL // 2
        while True:
            if not 0 <= k < PX:
                return None
            cells = [((k, (c * PX_PER_CELL + L)) if orient == "NS" else ((r * PX_PER_CELL + L), k)) for L in lanes]
            if all(pix[a][b] == SOLID for a, b in cells):
                break
            out += cells
            k += d
    return out


def tile_pixels(tile):
    """pix[r][c] over the 27 x 27 tile: SOLID, VOID, DAM or NOTCH. Also returns the dams placed: [(cell, orient)]."""
    path, side_in, side_out = tile
    pipe = set(path)
    P = PX_PER_CELL
    pix = [[VOID if (r // P, c // P) in pipe else SOLID for c in range(PX)] for r in range(PX)]

    # lips: every edge side of a pipe cell that is not its port
    for k, (r, c) in enumerate(path):
        port = side_in if k == 0 else (side_out if k == len(path) - 1 else None)
        for side in tiles.sides_of((r, c)):
            if side == port:
                continue
            if side == "N":
                _fill(pix, r * P, r * P + LIP_PX, c * P, c * P + P, SOLID)
            elif side == "S":
                _fill(pix, r * P + P - LIP_PX, r * P + P, c * P, c * P + P, SOLID)
            elif side == "W":
                _fill(pix, r * P, r * P + P, c * P, c * P + LIP_PX, SOLID)
            else:
                _fill(pix, r * P, r * P + P, c * P + P - LIP_PX, c * P + P, SOLID)

    # partitions: the pipe's wall between two pipe cells that are neighbours but not consecutive in the path (else parallel runs
    # merge into one pit); a wall PARTITION_PX wide astride the shared edge
    consecutive = {frozenset((path[k], path[k + 1])) for k in range(len(path) - 1)}
    half = PARTITION_PX // 2
    for (r, c) in path:
        for (rr, cc) in ((r, c + 1), (r + 1, c)):
            if (rr, cc) in pipe and frozenset(((r, c), (rr, cc))) not in consecutive:
                if rr == r:
                    _fill(pix, r * P, r * P + P, cc * P - half, cc * P + PARTITION_PX - half, SOLID)
                else:
                    _fill(pix, rr * P - half, rr * P + PARTITION_PX - half, c * P, c * P + P, SOLID)

    # the exit nozzle: teeth narrowing the mouth, by depth from the edge
    r, c = path[-1]
    for depth, take in enumerate(NOZZLE[0]):
        for side_px in range(take):
            if side_out == "N":
                cells = ((r * P + depth, c * P + side_px), (r * P + depth, c * P + P - 1 - side_px))
            elif side_out == "S":
                cells = ((r * P + P - 1 - depth, c * P + side_px), (r * P + P - 1 - depth, c * P + P - 1 - side_px))
            elif side_out == "W":
                cells = ((r * P + side_px, c * P + depth), (r * P + P - 1 - side_px, c * P + depth))
            else:
                cells = ((r * P + side_px, c * P + P - 1 - depth), (r * P + P - 1 - side_px, c * P + P - 1 - depth))
            for a, b in cells:
                pix[a][b] = SOLID

    _fix_corners(pix)

    # dams: until one piece, the dam that joins most, crossing the fewest straight cells lengthwise, nearest the pipe's middle;
    # square to the flow in a straight cell, either way in a bend
    is_solid = lambda v: v != VOID
    mid = (len(path) - 1) / 2
    flow = {}
    for k, cell in enumerate(path):
        into = side_in if k == 0 else _side_between(cell, path[k - 1])
        out = side_out if k == len(path) - 1 else _side_between(cell, path[k + 1])
        flow[cell] = "NS" if tiles.OPPOSITE[into] == out and into in "NS" else ("EW" if tiles.OPPOSITE[into] == out else None)
    dams = []
    while (n_now := _pieces(pix, is_solid)) > 1:
        best = None
        for k, cell in enumerate(path):
            for o in (["NS", "EW"] if flow[cell] is None else [{"NS": "EW", "EW": "NS"}[flow[cell]]]):
                bar = _dam_pixels(pix, cell, o)
                if bar is None:
                    continue
                trial = [row[:] for row in pix]
                for a, b in bar:
                    trial[a][b] = DAM
                n = _pieces(trial, is_solid)
                if n >= n_now:
                    continue
                lengthwise = len({(a // P, b // P) for a, b in bar if flow.get((a // P, b // P)) == o})
                cost = (n, lengthwise, abs(k - mid), k)
                if best is None or cost < best[0]:
                    best = (cost, o, bar, cell)
        assert best is not None, "no dam joins this tile"
        for a, b in best[2]:
            pix[a][b] = DAM
        dams.append((best[3], best[1], best[0][1], best[2]))

    # notches: an arch NOTCH_W wide centred on the middle of each pipe cell a dam crosses, spanning along the dam
    for cell, orient, _, bar in dams:
        for a, b in bar:
            if (a // P, b // P) not in pipe:
                continue
            k = a if orient == "NS" else b                       # the pixel index along the dam
            centre = ((a // P if orient == "NS" else b // P) * P + P / 2) * PIX
            if k * PIX < centre + NOTCH_W / 2 and (k + 1) * PIX > centre - NOTCH_W / 2:
                pix[a][b] = NOTCH_NS if orient == "NS" else NOTCH_EW
    _fix_corners(pix)
    return pix, dams


def _fix_corners(pix):
    """Two solids meeting only at a corner make a non-manifold edge; fill one of the two empty corners. Checked at every z level:
    full height (SOLID, DAM) and the notch level (SOLID, DAM, NOTCH)."""
    changed = True
    while changed:
        changed = False
        for level, fill_with in (({SOLID, DAM}, SOLID), ({SOLID, DAM, NOTCH_NS, NOTCH_EW}, DAM)):
            for r in range(PX - 1):
                for c in range(PX - 1):
                    q = ((r, c), (r, c + 1), (r + 1, c), (r + 1, c + 1))
                    inl = [pix[a][b] in level for a, b in q]
                    if inl in ([True, False, False, True], [False, True, True, False]):
                        empties = [q[i] for i in range(4) if not inl[i]]
                        a, b = min(empties, key=lambda t: pix[t[0]][t[1]] in NOTCHES)   # keep a string notch if there is a choice
                        pix[a][b] = fill_with
                        changed = True


def _arch_depth(u):
    """The arch's rise at distance u (mm) from its centre line: a half-ellipse NOTCH_W wide and NOTCH_DEPTH high, vertical at
    its springing so the bottom face's ceiling grows from the dam at a steep angle and flattens only at the crown."""
    s = 1.0 - (u / (NOTCH_W / 2)) ** 2
    return round(NOTCH_DEPTH * math.sqrt(s), 3) if s > 0 else 0.0


def tile_mesh(tile):
    pix, _ = tile_pixels(tile)
    # breakpoints: every pixel edge, and NOTCH_SUB steps across each pixel band an arch spans
    xs = {i * PIX for i in range(PX + 1)}
    ys = {j * PIX for j in range(PX + 1)}
    for r in range(PX):
        for c in range(PX):
            if pix[r][c] == NOTCH_EW:
                xs.update(c * PIX + s * PIX / NOTCH_SUB for s in range(1, NOTCH_SUB))
            elif pix[r][c] == NOTCH_NS:
                j = PX - 1 - r
                ys.update(j * PIX + s * PIX / NOTCH_SUB for s in range(1, NOTCH_SUB))
    xs, ys = sorted(xs), sorted(ys)
    cols = []
    for i in range(len(xs) - 1):
        col = []
        xc = (xs[i] + xs[i + 1]) / 2
        for j in range(len(ys) - 1):
            yc = (ys[j] + ys[j + 1]) / 2
            r, c = PX - 1 - int(yc / PIX), int(xc / PIX)          # row 0 is north: the top of the tile in +y
            v = pix[r][c]
            if v == VOID:
                col.append(None)
            elif v in NOTCHES:
                if v == NOTCH_NS:
                    cell_r = r // PX_PER_CELL
                    centre = (PX - cell_r * PX_PER_CELL - PX_PER_CELL / 2) * PIX
                    d = _arch_depth(yc - centre)
                else:
                    centre = (c // PX_PER_CELL * PX_PER_CELL + PX_PER_CELL / 2) * PIX
                    d = _arch_depth(xc - centre)
                col.append((d, THICK - d))
            else:
                col.append((0.0, THICK))
        cols.append(col)
    return heightmap_mesh(xs, ys, cols)


def tile_pieces():
    return [(f"tile_{i:03d}", t) for i, t in enumerate(tiles.TILES, 1)]


# ----------------------------------------------------------------------------------------------------------------------------
# Tray: nine sections of pockets.

def tray_section(nx, ny, west_seam, east_seam, south_seam, north_seam):
    """A section nx x ny pockets; a wall at a seam is half thickness so two sections make one wall."""
    pocket = TILE + POCKET_CLEAR
    xs, ys = [0.0], [0.0]
    wx = [WALL_HALF if west_seam else WALL] + [WALL] * (nx - 1) + [WALL_HALF if east_seam else WALL]
    wy = [WALL_HALF if south_seam else WALL] + [WALL] * (ny - 1) + [WALL_HALF if north_seam else WALL]
    kinds_x, kinds_y = [], []
    for i in range(nx):
        xs.append(xs[-1] + wx[i]); kinds_x.append("wall")
        xs.append(xs[-1] + pocket); kinds_x.append("pocket")
    xs.append(xs[-1] + wx[nx]); kinds_x.append("wall")
    for j in range(ny):
        ys.append(ys[-1] + wy[j]); kinds_y.append("wall")
        ys.append(ys[-1] + pocket); kinds_y.append("pocket")
    ys.append(ys[-1] + wy[ny]); kinds_y.append("wall")
    cols = []
    for kx in kinds_x:
        row = []
        for ky in kinds_y:
            if kx == "pocket" and ky == "pocket":
                row.append((0.0, TRAY_FLOOR))
            else:
                row.append((0.0, TRAY_FLOOR + TRAY_WALL_H))
        cols.append(row)
    return heightmap_mesh(xs, ys, cols), xs[-1], ys[-1]


def write_tray(out):
    paths = []
    for a, nx in enumerate(SECTIONS):
        for b, ny in enumerate(SECTIONS):
            tris, w, h = tray_section(nx, ny, a > 0, a < len(SECTIONS) - 1, b > 0, b < len(SECTIONS) - 1)
            name = f"tray_col{a + 1}_row{b + 1}_{nx}x{ny}.stl"
            write_stl(os.path.join(out, name), tris)
            paths.append((name, w, h, len(tris)))
    return paths


# ----------------------------------------------------------------------------------------------------------------------------
# Catalog and deal layout.

def write_catalog(out, pieces):
    lines = [f"Wateriolo tiles: {len(pieces)} pieces, each a 5 mm slab of the brick with the pipe cut through; turn it over for the "
             "mirror. '#' brick, 'o' pipe, 'A' entrance (full-width mouth), 'B' exit (nozzle); the grain runs A -> B (1.2 a "
             "sub-cell), B -> A scores 0.8. Dams: the cells crossed, with the string notch at each pipe cell's middle.", ""]
    for name, t in pieces:
        _, dams = tile_pixels(t)
        rows = tiles.text(t).split("\n")
        lines.append(f"{name}  length {tiles.length(t)}  in {t[1]} out {t[2]}  dams {len(dams)}"
                     + ("  grain-reversible" if tiles.grain_reversible(t) else ""))
        lines += ["    " + r for r in rows]
        lines.append("")
    with open(os.path.join(out, "catalog.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return False
    per_row = 14
    cell = PX * 2 + 14
    rows = (len(pieces) + per_row - 1) // per_row
    img = Image.new("RGB", (per_row * cell, rows * cell), "white")
    draw = ImageDraw.Draw(img)
    shade = {SOLID: (70, 70, 70), VOID: (215, 235, 255), DAM: (120, 120, 120), NOTCH_NS: (160, 185, 215), NOTCH_EW: (160, 185, 215)}
    for k, (name, t) in enumerate(pieces):
        ox, oy = (k % per_row) * cell + 4, (k // per_row) * cell + 12
        pix, _ = tile_pixels(t)
        for r in range(PX):
            for c in range(PX):
                draw.rectangle([ox + 2 * c, oy + 2 * r, ox + 2 * c + 1, oy + 2 * r + 1], fill=shade[pix[r][c]])
        draw.text((ox, oy - 11), name[5:], fill="black")
    img.save(os.path.join(out, "catalog.png"))
    return True


def placement(placed):
    """(tile number, quarter turns clockwise, flipped) that places the canonical tile as `placed`."""
    canon = tiles.canon(placed)
    num = tiles.TILES.index(canon) + 1
    for flipped in (False, True):
        cur = tiles.flip(canon) if flipped else canon
        for turns in range(4):
            if cur == placed:
                return num, turns, flipped
            cur = tiles.rotate(cur)
    raise AssertionError("placement not found")


def write_deal(out, seed):
    board = tiles.deal(random.Random(f"wateriolo:{seed}"), GRID)
    lines = [f"Wateriolo deal, seed {seed}: tile number / quarter turns clockwise / F = flipped (turned over), from the "
             "catalogue placement; rows north to south, columns west to east.", ""]
    for r in range(GRID):
        cells = []
        for c in range(GRID):
            num, turns, flipped = placement(board[(r, c)])
            cells.append(f"{num:3d}/{turns}{'F' if flipped else ' '}")
        lines.append(" ".join(cells))
    lines.append("")
    lines.append("Each tile as placed ('A' entrance, 'B' exit, 'o' pipe, '#' brick):")
    for r in range(GRID):
        rows = [tiles.text(board[(r, c)]).split("\n") for c in range(GRID)]
        for k in range(tiles.N):
            lines.append("  ".join(rows[c][k] for c in range(GRID)))
        lines.append("")
    with open(os.path.join(out, f"deal_{seed}.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return board


# ----------------------------------------------------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="stl")
    ap.add_argument("--tiles", action="store_true")
    ap.add_argument("--tray", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--deal", type=int, default=None)
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if args.all:
        args.tiles = args.tray = args.preview = True
    out = args.out
    os.makedirs(out, exist_ok=True)
    pieces = tile_pieces()
    dams = [len(tile_pixels(t)[1]) for _, t in pieces]
    print(f"{len(pieces)} tiles, {TILE:.1f} mm square, {THICK:.1f} mm thick; lips {LIP_PX * PIX:.1f} mm, dams {DAM_PX * PIX:.1f} mm "
          f"with arched notches {NOTCH_W:.1f} mm wide, {NOTCH_DEPTH:.1f} mm rise; dams per tile: "
          + ", ".join(f"{n} on {dams.count(n)} tiles" for n in sorted(set(dams))))

    if args.tiles:
        d = os.path.join(out, "tiles")
        os.makedirs(d, exist_ok=True)
        for name, t in pieces:
            write_stl(os.path.join(d, name + ".stl"), tile_mesh(t))
        print(f"tiles: {len(pieces)} STL files in {d}")

    if args.tray:
        d = os.path.join(out, "tray")
        os.makedirs(d, exist_ok=True)
        for name, w, h, n in write_tray(d):
            print(f"tray: {name}  {w:.1f} x {h:.1f} mm, {n} triangles")

    if args.preview:
        png = write_catalog(out, pieces)
        print(f"catalog: catalog.txt{' and catalog.png' if png else ''} in {out}")

    if args.deal is not None:
        write_deal(out, args.deal)
        print(f"deal: deal_{args.deal}.txt in {out}")


if __name__ == "__main__":
    main()

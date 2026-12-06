"""Wateriolo as a 3-D printed tabletop set: STL files for the 126 directed tiles, print plates, and a tray.

The game (PLAN.md sec. 1): an 11 x 11 grid of tiles, each a 3 x 3 of sub-cells holding one pipe with an entrance and an exit on
different sides; a tile can be turned a quarter turn or mirrored left to right; water fills every pipe connected to the outside; a
pipe scores 1.2 a sub-cell along its grain (entrance to exit) and 0.8 against it.

The physical version:

- A tile is 1.5 x 1.5 inch (38.1 mm), 7 mm thick. The pipe is a groove 4.2 mm wide and 2.5 mm deep that runs from the entrance side
  through the pipe's sub-cells to the exit side, so a piece of craft string laid in it runs from tile to tile and shows the water.
- The groove is cut into both faces, directly beneath itself. Turned over about a vertical axis, the tile shows its mirror image: the
  game's flip is the physical flip, and one piece gives all eight placements. A 2 mm web is left between the two grooves.
- The grain is marked by chevrons raised 0.6 mm from the groove floor, pointing from entrance to exit (the 1.2x direction), on
  both faces. String lies over them.
- Everything is a height map on a 27 x 27 grid per tile (1.41 mm a pixel), written as a watertight binary STL with no library.
- The tray is 11 x 11 pockets in nine sections (4+4+3 tiles a side), walls lower than the groove floor so string crosses them.

Usage (from this folder, C:/python311/python print3d.py):
    --out DIR          output folder (default stl/)
    --tiles            one STL per directed tile (tile_001.stl .. tile_126.stl)
    --plates           tiles arranged 5 x 5 per STL for a 200 x 200 mm bed (plate_1.stl ..)
    --tray             the nine tray sections
    --preview          catalog.txt (every tile drawn, numbered) and catalog.png (top view of each tile)
    --deal SEED        deal_SEED.txt: the 11 x 11 layout of the game's seed as tile numbers, turns and flips
    --one-sided        grooves on the top face only, with a separate mirrored piece where the mirror is not a turn
    --all              tiles, plates, tray, preview
"""
import argparse
import math
import os
import random
import struct

import tiles

INCH = 25.4
TILE = 1.5 * INCH                 # 38.1 mm
PX_PER_CELL = 9                   # pixels across a sub-cell
PX = tiles.N * PX_PER_CELL        # 27 pixels across a tile
PIX = TILE / PX                   # 1.411 mm
THICK = 7.0
GROOVE_DEPTH = 2.5
CHEVRON = 0.6                     # chevrons raised from the groove floor
GROOVE_PX = 3                     # 4.23 mm wide

# Tray
POCKET_CLEAR = 0.5                # a pocket is TILE + this
WALL = 1.6
WALL_HALF = 0.8                   # the wall at a seam between sections (two sections meet, half each)
TRAY_FLOOR = 1.2
TRAY_WALL_H = 2.0                 # wall top 3.2 mm; the groove floor of a seated tile is at 1.2 + 2.5 = 3.7 mm
GRID = 11
SECTIONS = (4, 4, 3)

# Plates
PLATE_COLS = 5
PLATE_GAP = 2.0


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
            # top (+z) and bottom (-z)
            tris += _quad((x0, y0, zhi), (x1, y0, zhi), (x1, y1, zhi), (x0, y1, zhi))
            tris += _quad((x0, y0, zlo), (x0, y1, zlo), (x1, y1, zlo), (x1, y0, zlo))
            # walls toward +x and +y neighbours (each shared plane handled once), and -x/-y at the boundary
            for di, dj in ((1, 0), (0, 1)):
                n = col(i + di, j + dj)
                tris += _wall(c, n, x0, x1, y0, y1, di, dj, levels)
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
# A tile as a 27 x 27 pixel map: 0 brick, 1 groove floor, 2 chevron.

DIRS = {"N": (-1, 0), "S": (1, 0), "W": (0, -1), "E": (0, 1)}

# A bold chevron in a 3 x 3 block, pointing each way: (row, col) offsets within the block (row 0 north). Its pixels are
# 4-connected so the raised shape is one solid (pixels touching only at corners would make a non-manifold edge).
CHEVRONS = {
    "E": ((0, 0), (0, 1), (1, 1), (1, 2), (2, 0), (2, 1)),
    "W": ((0, 2), (0, 1), (1, 1), (1, 0), (2, 2), (2, 1)),
    "N": ((2, 0), (1, 0), (1, 1), (0, 1), (2, 2), (1, 2)),
    "S": ((0, 0), (1, 0), (1, 1), (2, 1), (0, 2), (1, 2)),
}


def _side_between(a, b):
    dr, dc = b[0] - a[0], b[1] - a[1]
    return {(-1, 0): "N", (1, 0): "S", (0, -1): "W", (0, 1): "E"}[(dr, dc)]


def tile_pixels(tile):
    """pix[r][c] over the 27 x 27 tile: 0 brick, 1 groove floor, 2 chevron."""
    path, side_in, side_out = tile
    pix = [[0] * PX for _ in range(PX)]
    mid = PX_PER_CELL // 2 - GROOVE_PX // 2          # 3: the groove's first pixel in a sub-cell band

    def block(cell, br, bc, arrow=None):
        """Carve the 3 x 3 block (br, bc) in units of GROOVE_PX within the sub-cell; a chevron pointing `arrow` if given."""
        r0 = cell[0] * PX_PER_CELL + br * GROOVE_PX
        c0 = cell[1] * PX_PER_CELL + bc * GROOVE_PX
        for dr in range(GROOVE_PX):
            for dc in range(GROOVE_PX):
                pix[r0 + dr][c0 + dc] = 1
        if arrow:
            for dr, dc in CHEVRONS[arrow]:
                pix[r0 + dr][c0 + dc] = 2

    arm = {"N": (0, 1), "S": (2, 1), "W": (1, 0), "E": (1, 2)}      # the block toward each side; (1, 1) is the centre

    for k, cell in enumerate(path):
        into = side_in if k == 0 else _side_between(cell, path[k - 1])          # the side water comes in by
        out = side_out if k == len(path) - 1 else _side_between(cell, path[k + 1])   # the side it leaves by
        block(cell, *arm[into])
        block(cell, 1, 1, out)                 # one chevron a cell, at its centre, pointing the way the water leaves
        block(cell, *arm[out])
    return pix


def tile_mesh(tile, two_sided=True):
    pix = tile_pixels(tile)
    xs = [i * PIX for i in range(PX + 1)]
    ys = [j * PIX for j in range(PX + 1)]
    cols = [[None] * PX for _ in range(PX)]
    for r in range(PX):
        for c in range(PX):
            v = pix[r][c]
            j = PX - 1 - r                    # row 0 is north: the top of the tile in +y
            if v == 0:
                zlo, zhi = 0.0, THICK
            else:
                raise_ = CHEVRON if v == 2 else 0.0
                zhi = THICK - GROOVE_DEPTH + raise_
                zlo = (GROOVE_DEPTH - raise_) if two_sided else 0.0
            cols[c][j] = (zlo, zhi)
    return heightmap_mesh(xs, ys, cols)


def mirror_is_a_turn(tile):
    f = tiles.flip(tile)
    cur = tile
    for _ in range(4):
        if cur == f:
            return True
        cur = tiles.rotate(cur)
    return False


def tile_pieces(two_sided):
    """(name, tile) for every piece to print."""
    out = []
    for i, t in enumerate(tiles.TILES, 1):
        out.append((f"tile_{i:03d}", t))
        if not two_sided and not mirror_is_a_turn(t):
            out.append((f"tile_{i:03d}m", tiles.flip(t)))
    return out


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

def write_catalog(out, pieces, two_sided):
    lines = [f"Wateriolo tiles: {len(pieces)} pieces ({'two-sided' if two_sided else 'one-sided'}). "
             "'#' brick, 'o' pipe, 'A' entrance, 'B' exit; the grain runs A -> B (1.2 a sub-cell), B -> A scores 0.8.", ""]
    for name, t in pieces:
        rows = tiles.text(t).split("\n")
        lines.append(f"{name}  length {tiles.length(t)}  in {t[1]} out {t[2]}" + ("  grain-reversible" if tiles.grain_reversible(t) else ""))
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
    shade = {0: (70, 70, 70), 1: (200, 225, 255), 2: (40, 90, 200)}
    for k, (name, t) in enumerate(pieces):
        ox, oy = (k % per_row) * cell + 4, (k // per_row) * cell + 12
        pix = tile_pixels(t)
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
    ap.add_argument("--plates", action="store_true")
    ap.add_argument("--tray", action="store_true")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--deal", type=int, default=None)
    ap.add_argument("--one-sided", action="store_true")
    ap.add_argument("--all", action="store_true")
    args = ap.parse_args()
    if args.all:
        args.tiles = args.plates = args.tray = args.preview = True
    out = args.out
    os.makedirs(out, exist_ok=True)
    two_sided = not args.one_sided
    pieces = tile_pieces(two_sided)
    print(f"{len(pieces)} tile pieces, {TILE:.1f} mm square, {THICK:.1f} mm thick; groove {GROOVE_PX * PIX:.2f} mm wide, "
          f"{GROOVE_DEPTH:.1f} mm deep{' on both faces' if two_sided else ''}; chevrons {CHEVRON:.1f} mm")

    if args.tiles:
        d = os.path.join(out, "tiles")
        os.makedirs(d, exist_ok=True)
        n = 0
        for name, t in pieces:
            write_stl(os.path.join(d, name + ".stl"), tile_mesh(t, two_sided))
            n += 1
        print(f"tiles: {n} STL files in {d}")

    if args.plates:
        d = os.path.join(out, "plates")
        os.makedirs(d, exist_ok=True)
        per = PLATE_COLS * PLATE_COLS
        for p in range(0, len(pieces), per):
            tris = []
            for k, (name, t) in enumerate(pieces[p:p + per]):
                dx = (k % PLATE_COLS) * (TILE + PLATE_GAP)
                dy = (k // PLATE_COLS) * (TILE + PLATE_GAP)
                tris += translate(tile_mesh(t, two_sided), dx, dy)
            write_stl(os.path.join(d, f"plate_{p // per + 1}.stl"), tris)
        side = PLATE_COLS * TILE + (PLATE_COLS - 1) * PLATE_GAP
        print(f"plates: {(len(pieces) + per - 1) // per} plates of up to {per} tiles, {side:.0f} x {side:.0f} mm, in {d}")

    if args.tray:
        d = os.path.join(out, "tray")
        os.makedirs(d, exist_ok=True)
        for name, w, h, n in write_tray(d):
            print(f"tray: {name}  {w:.1f} x {h:.1f} mm, {n} triangles")

    if args.preview:
        png = write_catalog(out, pieces, two_sided)
        print(f"catalog: catalog.txt{' and catalog.png' if png else ''} in {out}")

    if args.deal is not None:
        write_deal(out, args.deal)
        print(f"deal: deal_{args.deal}.txt in {out}")


if __name__ == "__main__":
    main()

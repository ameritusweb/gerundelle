"""Pack the Wateriolo tiles and tray sections onto printer plates and write one 3MF per plate, as contraption-junction's
engineering/scripts/build_plates.py does (ported: the same shelf packing, bed, margin, manifest columns and read-back check; the
3MF is written here without trimesh, since this project has only numpy).

Every tile is a flat 5 mm slab already in its print orientation, so no part needs a brim; the default gap is 4 mm rather than
that script's 8 (which was room for brims). Each part is a separate, named object in the 3MF.

    C:/python311/python build_plates.py                  # A1 mini, 180 x 180 mm: full-set (one of each tile) and tray
    C:/python311/python build_plates.py --bed 256        # X1 / P1 / A1
    C:/python311/python build_plates.py --deal 0         # also deal-0: the 121 tiles the game's seed 0 deals, duplicates included
    C:/python311/python build_plates.py --sets full-set  # only some sets

Output in stl/plates/: <set>-plate-NN.3mf, plates.csv (every object with its plate, position, size and, for a deal, the cell it
goes to with its turns and flip), plates.json (the settings and the count per set).
"""
import argparse
import csv
import json
import os
import random
import uuid
import zipfile
import xml.etree.ElementTree as ET

import print3d
import tiles

OUT = os.path.join("stl", "plates")

NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
CONTENT_TYPES = ('<?xml version="1.0" encoding="utf-8"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
RELS = ('<?xml version="1.0" encoding="utf-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model" Id="rel0"/>'
        '</Relationships>')


# ----------------------------------------------------------------------------------------------------------------------------
# Parts: (name, triangles, info)

def bounds(tris):
    xs = [p[0] for t in tris for p in t]
    ys = [p[1] for t in tris for p in t]
    zs = [p[2] for t in tris for p in t]
    return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def tile_parts():
    out = []
    for i, t in enumerate(tiles.TILES, 1):
        out.append(dict(name=f"tile_{i:03d}", tile=i, tris=print3d.tile_mesh(t), cell="", turns="", flip=""))
    return out


def tray_parts():
    out = []
    for a, nx in enumerate(print3d.SECTIONS):
        for b, ny in enumerate(print3d.SECTIONS):
            tris, w, h = print3d.tray_section(nx, ny, a > 0, a < len(print3d.SECTIONS) - 1, b > 0,
                                              b < len(print3d.SECTIONS) - 1)
            out.append(dict(name=f"tray_col{a + 1}_row{b + 1}_{nx}x{ny}", tile="", tris=tris, cell="", turns="", flip=""))
    return out


def deal_parts(seed, meshes):
    """The 121 tiles of the game's deal, each copy named for the cell it goes to."""
    board = tiles.deal(random.Random(f"wateriolo:{seed}"), print3d.GRID)
    out = []
    for r in range(print3d.GRID):
        for c in range(print3d.GRID):
            num, turns, flipped = print3d.placement(board[(r, c)])
            out.append(dict(name=f"tile_{num:03d} r{r}c{c}", tile=num, tris=meshes[num], cell=f"r{r}c{c}", turns=turns,
                            flip="yes" if flipped else "no"))
    return out


# ----------------------------------------------------------------------------------------------------------------------------
# Packing and writing (the engineering script's pack(), write_plate() and verify(), kept in shape)

def pack(parts, bed, margin, gap, depth=None):
    """Shelf packing: deepest footprints first, rows across the bed, new plate when full. Returns plates of (part, x, y),
    the part's min corner."""
    usable = bed - 2 * margin
    usable_y = (depth if depth else bed) - 2 * margin
    for p in parts:
        lo, hi = bounds(p["tris"])
        p["size"] = (hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2])
        p["lo"] = lo
    items = sorted(parts, key=lambda p: (-p["size"][1], -p["size"][0], p["name"]))
    plates, plate, x, y, shelf = [], [], 0.0, 0.0, 0.0
    for p in items:
        w, d = p["size"][0], p["size"][1]
        if w > usable or d > usable_y:
            raise ValueError(f"{p['name']} ({w:.0f} x {d:.0f} mm) does not fit the usable {usable:.0f} x {usable_y:.0f} mm")
        if x + w > usable:                      # next shelf
            x, y, shelf = 0.0, y + shelf + gap, 0.0
        if y + d > usable_y:                    # next plate
            plates.append(plate)
            plate, x, y, shelf = [], 0.0, 0.0, 0.0
        plate.append((p, margin + x, margin + y))
        x += w + gap
        shelf = max(shelf, d)
    if plate:
        plates.append(plate)
    return plates


def mesh_xml(obj_id, name, tris, dx, dy, dz):
    """One <object> with the mesh translated so its min corner is at (dx, dy, dz)."""
    verts, index = [], {}
    tri_idx = []
    for t in tris:
        ids = []
        for p in t:
            key = (round(p[0] + dx, 4), round(p[1] + dy, 4), round(p[2] + dz, 4))
            if key not in index:
                index[key] = len(verts)
                verts.append(key)
            ids.append(index[key])
        tri_idx.append(ids)
    v = "".join(f'<vertex x="{x}" y="{y}" z="{z}"/>' for x, y, z in verts)
    f = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tri_idx)
    return (f'<object id="{obj_id}" name="{name}" type="model" p:UUID="{uuid.uuid4()}">'
            f'<mesh><vertices>{v}</vertices><triangles>{f}</triangles></mesh></object>')


def write_plate(name, placed, bed, path, set_name):
    objects, items, rows = [], [], []
    for k, (p, x, y) in enumerate(placed, 1):
        lo = p["lo"]
        objects.append(mesh_xml(k, p["name"], p["tris"], x - lo[0], y - lo[1], -lo[2]))
        items.append(f'<item objectid="{k}" p:UUID="{uuid.uuid4()}"/>')
        rows.append(dict(plate=name, set=set_name, object=p["name"], tile=p["tile"], x_mm=round(x, 2), y_mm=round(y, 2),
                         size_mm="x".join(f"{s:.1f}" for s in p["size"]), rests_on="flat", brim="no", cell=p["cell"],
                         turns=p["turns"], flip=p["flip"]))
    model = ('<?xml version="1.0" encoding="utf-8"?>'
             f'<model unit="millimeter" xml:lang="en-US" xmlns="{NS}" '
             'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06">'
             f'<metadata name="Title">{name}</metadata><metadata name="Application">wateriolo build_plates.py</metadata>'
             f'<metadata name="bed_mm">{bed}</metadata>'
             f'<resources>{"".join(objects)}</resources><build>{"".join(items)}</build></model>')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("3D/3dmodel.model", model)
    return rows


def verify(path, bed, depth=None):
    """Read the 3MF back: every object on the bed, within the plate, none overlapping; every triangle's edge shared twice."""
    depth = depth or bed
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    boxes = []
    for obj in root.iter(f"{{{NS}}}object"):
        verts = [(float(v.get("x")), float(v.get("y")), float(v.get("z"))) for v in obj.iter(f"{{{NS}}}vertex")]
        faces = [(int(t.get("v1")), int(t.get("v2")), int(t.get("v3"))) for t in obj.iter(f"{{{NS}}}triangle")]
        edges = {}
        for a, b, c in faces:
            for e in ((a, b), (b, c), (c, a)):
                edges[e] = edges.get(e, 0) + 1
        assert all(n == 1 and edges.get((q, p), 0) == 1 for (p, q), n in edges.items()), f"open mesh in {obj.get('name')}"
        lo = tuple(min(v[i] for v in verts) for i in range(3))
        hi = tuple(max(v[i] for v in verts) for i in range(3))
        assert lo[2] > -0.01 and hi[0] <= bed + 0.01 and hi[1] <= depth + 0.01 and lo[0] >= -0.01 and lo[1] >= -0.01, obj.get("name")
        boxes.append((lo, hi))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            (a0, a1), (b0, b1) = boxes[i], boxes[j]
            assert a1[0] <= b0[0] or b1[0] <= a0[0] or a1[1] <= b0[1] or b1[1] <= a0[1], f"overlap in {path}"
    return len(boxes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bed", type=float, default=180.0, help="square bed size in mm (A1 mini 180, X1/P1/A1 256)")
    ap.add_argument("--margin", type=float, default=6.0, help="keep-out from the bed edge, mm")
    ap.add_argument("--gap", type=float, default=4.0, help="space between parts, mm (no brims needed: 4)")
    ap.add_argument("--depth", type=float, default=None, help="use only the front DEPTH mm of the bed (y)")
    ap.add_argument("--sets", default="all", help="comma list of sets to build (full-set, tray, deal-SEED)")
    ap.add_argument("--deal", type=int, action="append", default=[], help="add the set deal-SEED: the tiles the game deals")
    ap.add_argument("--out", default=OUT)
    args = ap.parse_args()

    tile_list = tile_parts()
    meshes = {p["tile"]: p["tris"] for p in tile_list}
    sets = {"full-set": tile_list, "tray": tray_parts()}
    for seed in args.deal:
        sets[f"deal-{seed}"] = deal_parts(seed, meshes)
    if args.sets != "all":
        wanted = [w.strip() for w in args.sets.split(",")]
        sets = {k: v for k, v in sets.items() if k in wanted}

    manifest, summary = [], {}
    for set_name, parts in sets.items():
        plates = pack(parts, args.bed, args.margin, args.gap, args.depth)
        for i, placed in enumerate(plates, 1):
            name = f"{set_name}-plate-{i:02}"
            path = os.path.join(args.out, f"{name}.3mf")
            manifest += write_plate(name, placed, args.bed, path, set_name)
            n = verify(path, args.bed, args.depth)
            assert n == len(placed), (name, n, len(placed))
        summary[set_name] = dict(parts=len(parts), plates=len(plates))
        print(f"{set_name:12} {len(parts):4} parts on {len(plates)} plate(s)")
    with open(os.path.join(args.out, "plates.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(manifest[0]))
        w.writeheader()
        w.writerows(manifest)
    with open(os.path.join(args.out, "plates.json"), "w", encoding="utf-8") as f:
        json.dump(dict(bed_mm=args.bed, usable_depth_mm=args.depth or args.bed, margin_mm=args.margin, gap_mm=args.gap,
                       tile_mm=print3d.TILE, thick_mm=print3d.THICK, sets=summary), f, indent=2)
    print(f"-> {args.out}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
dwg_dump.py -- read a DXF (or DWG) model without Rhino and write the same
JSON that rhino_dump.py writes inside Rhino, for check_model.py.

    DXF  --dxf2mpr.parse_structure--> each 3DSOLID's ACIS data + XDATA
         (SAT text up to AutoCAD 2010; SAB / ASM "BinaryFile4" binary in
         the AcDs section from 2013 / 2018 on, matched by entity handle)
    DWG  --LibreDWG dwgread--> the same
    ACIS --dxf2mpr (parse_sat / parse_sab, build_shapes)--> bores
    ACIS --occt_mesh.py: Open CASCADE B-rep, BRepMesh--> triangle mesh for
         the 3D view (without OCCT: this file + mapbox-earcut)

The DXF route needs nothing outside this folder but a mesher. Open tools
only:
  * LibreDWG, for DWG only (GPL-3, https://www.gnu.org/software/libredwg/) -- dwgread.exe,
    looked for in %LOCALAPPDATA%\CNC-fitting\libredwg\<version>\ or on PATH.
    Its own DWG -> DXF writer is NOT used: converting ACIS 4.00 binary to
    DXF's text SAT it loses the cylinders. dwgread -O JSON hands over the
    binary SAB untouched, and dxf2mpr reads that.
  * Open CASCADE (LGPL-2.1, https://github.com/Open-Cascade-SAS/OCCT;
    pip install cadquery-ocp) -- the body rebuilt from its ACIS curves and
    surfaces and meshed by BRepMesh_IncrementalMesh (occt_mesh.py). A body
    OCCT cannot rebuild falls back to:
  * mapbox-earcut (ISC, pip install mapbox-earcut) -- triangulates a face
    from its boundary loops. With neither the body is drawn as its bounding
    box and the dump says so ("mesh": null).

Per object: type, layer, name, user (XDATA key/value pairs -- the Rhino app
writes ID, Banding, BandType, ...), bbox, solid, volume, cylinders (merged
bores: centre point "c" on the axis, "axis", "r", extent "t0".."t1" along the
axis from "c") and mesh {"v": [x, y, z, ...], "f": [a, b, c, ...]}, each
face meshed on its own so its outline is an open edge of the mesh.

The fittings (hinges, handles, legs, runners ...) come as meshes, not solids:
a polyface POLYLINE or a MESH becomes {"type": "Mesh"} with no bores, its
user text with ObjectName, and its triangles cut into smooth patches along
the edges sharper than CREASE, so the view draws those edges as lines.

Usage:
    python dwg_dump.py model.dxf out.json
"""

from __future__ import annotations

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dxf2mpr as D  # noqa: E402

try:
    import mapbox_earcut as _ec
    import numpy as _np
except ImportError:          # the view falls back to bounding boxes
    _ec = None

try:
    import occt_mesh as _occt
    if not _occt.available():
        _occt = None
except ImportError:
    _occt = None


def mesher():
    """What meshes the bodies: "occt", "earcut" or None."""
    return "occt" if _occt else "earcut" if _ec is not None else None

APPDATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CNC-fitting")
SOLID_TYPES = ("3DSOLID", "BODY", "REGION")
MESH_TYPES = ("POLYLINE", "MESH")     # polyface meshes and AutoCAD meshes: the fittings
VERSION = 2          # of the dump: 2 reads the fittings' meshes; a cached older dump is made again
CREASE = 30.0        # degrees: a mesh is cut along its edges sharper than this, so they show as lines


# ---------------------------------------------------------------------------
# LibreDWG
# ---------------------------------------------------------------------------

def dwgread():
    """Path to LibreDWG's dwgread.exe, newest unpacked version first."""
    found = sorted(glob.glob(os.path.join(APPDATA, "libredwg", "*", "dwgread.exe")),
                   key=lambda p: [int(x) if x.isdigit() else x
                                  for x in os.path.basename(os.path.dirname(p)).split(".")])
    if found:
        return found[-1]
    return shutil.which("dwgread")


def read_dwg(path, timeout=300):
    """[(handle, layer, user, kind, acis bytes)] for every solid in a DWG."""
    exe = dwgread()
    if not exe:
        raise RuntimeError("LibreDWG (dwgread.exe) не найден")
    fd, tmp = tempfile.mkstemp(suffix=".json")
    os.close(fd)
    try:
        flags = 0x08000000 if os.name == "nt" else 0       # CREATE_NO_WINDOW
        subprocess.run([exe, "-O", "JSON", "-o", tmp, path], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=timeout, creationflags=flags)
        with open(tmp, encoding="utf-8", errors="replace") as fh:
            data = json.load(fh)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    objs = data.get("OBJECTS", [])
    names = {}
    for o in objs:
        if o.get("object") in ("LAYER", "APPID") and o.get("handle"):
            names[o["handle"][-1]] = o.get("name")
    out = []
    for o in objs:
        if o.get("entity") not in SOLID_TYPES:
            continue
        lay = o.get("layer")
        layer = names.get(lay[-1]) if isinstance(lay, list) and lay else None
        out.append(("%X" % o["handle"][-1] if o.get("handle") else "", layer or "0",
                    _user_from_eed(o.get("eed") or [], names), o["entity"], _acis_bytes(o)))
    return out


def _acis_bytes(o):
    """The solid's ACIS data as LibreDWG hands it over: a binary SAB as the
    signature plus hex, or SAT text lines (older files)."""
    ad = o.get("acis_data")
    if not ad:
        return None
    if isinstance(ad, list) and ad and ad[0] == "ACIS BinaryFile":
        try:
            return ad[0].encode("latin-1") + bytes.fromhex("".join(ad[1:]))
        except ValueError:
            return None
    text = "\n".join(ad) if isinstance(ad, list) else str(ad)
    return text.encode("latin-1", errors="replace")


def _user_from_eed(eed, names):
    """XDATA as key/value pairs: Rhino writes each user string as a
    {key value} brace group under its application."""
    user, group = {}, None
    for it in eed:
        code, val = it.get("code"), it.get("value")
        if code == 2:                       # control string: 0 = "{", 1 = "}"
            if val == 0:
                group = []
            else:
                if group is not None and len(group) == 2 and group[0] not in user:
                    user[group[0]] = group[1]
                group = None
        elif code == 0 and group is not None:
            group.append(val if isinstance(val, str) else str(val))
    return user


def read_dxf(path):
    """The same list for a DXF, through dxf2mpr's own reader."""
    entities, _blocks, acds = D.parse_structure(D.read_tags(path))
    out = []
    for k, e in enumerate(entities):
        if e.type in MESH_TYPES:
            mesh = _polyface(entities, k) if e.type == "POLYLINE" else _mesh_entity(e)
            if mesh:
                out.append(((e.first(5) or "").strip(), e.layer or "0", _xdata(e), "MESH", mesh))
            continue
        if e.type not in SOLID_TYPES:
            continue
        handle = (e.first(5) or "").strip()
        sat = D.acis_sat_text(e)
        data = sat.encode("latin-1", errors="replace") if sat else acds.get(handle)
        out.append((handle, e.layer or "0", _xdata(e), e.type, data))
    return out


def _xdata(e):
    """The entity's XDATA as key/value pairs: Rhino writes each user string
    as a {key value} brace group."""
    user, group = {}, None
    for c, v in e.tags:
        if c == 1002:
            if v.strip() == "{":
                group = []
            else:
                if group is not None and len(group) == 2 and group[0] not in user:
                    user[group[0]] = group[1]
                group = None
        elif c == 1000 and group is not None:
            group.append(v)
    return user


def _polyface(entities, k):
    """A polyface mesh (POLYLINE flag 64) and the VERTEX entities after it:
    vertices (flag 192) and face records (flag 128, 1-based indices in
    71..74, negative where the edge is hidden)."""
    if not entities[k].ints(70) & 64:
        return None
    pts, faces = [], []
    for e in entities[k + 1:]:
        if e.type != "VERTEX":
            break
        fl = e.ints(70)
        if fl & 128 and not fl & 64:
            idx = [abs(e.ints(c)) for c in (71, 72, 73, 74)]
            idx = [i - 1 for i in idx if i]
            if len(idx) >= 3:
                faces.append(idx)
        else:
            pts.append((e.num(10), e.num(20), e.num(30)))
    return _triangles(pts, faces)


def _mesh_entity(e):
    """An AutoCAD MESH: the vertex count in 92 and as many points in 10/20/30,
    then the face list size in 93 and 90s, each face "n, i1 .. in"."""
    pts, flat, mode, left, cur = [], [], None, 0, None
    for c, v in e.tags:
        if c == 92 and mode is None:
            mode, left = "v", int(float(v))
        elif mode == "v" and c in (10, 20, 30):
            cur = [float(v)] if c == 10 else (cur or []) + [float(v)]
            if c == 30 and len(cur) == 3:
                pts.append(tuple(cur))
                left -= 1
                if left <= 0:
                    mode = "v-done"
        elif c == 93 and mode == "v-done":
            mode, left = "f", int(float(v))
        elif c == 90 and mode == "f" and left > 0:
            flat.append(int(float(v)))
            left -= 1
    faces, j = [], 0
    while j < len(flat):
        n = flat[j]
        if n < 3 or j + 1 + n > len(flat):
            break
        faces.append(flat[j + 1:j + 1 + n])
        j += 1 + n
    return _triangles(pts, faces)


def _triangles(pts, faces):
    """Polygons fanned into triangles: {"v": [...], "f": [...]}, or None."""
    f, n = [], len(pts)
    for poly in faces:
        poly = [i for j, i in enumerate(poly) if 0 <= i < n and (j == 0 or i != poly[j - 1])]
        if len(poly) > 1 and poly[0] == poly[-1]:
            poly.pop()
        for j in range(1, len(poly) - 1):
            f += [poly[0], poly[j], poly[j + 1]]
    if not f:
        return None
    v = []
    for p in pts:
        v += [round(p[0], 3), round(p[1], 3), round(p[2], 3)]
    return {"v": v, "f": f}


def crease_split(mesh, angle=CREASE):
    """The mesh cut into its smooth patches: triangles that share an edge and
    bend less than `angle` stay joined, every patch gets vertices of its own.
    The viewer draws a body's lines as each patch's open edges -- for a
    fitting, its outline and its sharp edges."""
    v, f = mesh["v"], mesh["f"]
    key, ids = {}, []
    for k in range(0, len(v), 3):            # weld first: a mesh may repeat its points
        ids.append(key.setdefault((round(v[k], 2), round(v[k + 1], 2), round(v[k + 2], 2)), len(key)))
    tris, nrm = [], []
    for k in range(0, len(f), 3):
        a, b, c = f[k], f[k + 1], f[k + 2]
        if len({ids[a], ids[b], ids[c]}) < 3:
            continue
        p, q, r = v[3 * a:3 * a + 3], v[3 * b:3 * b + 3], v[3 * c:3 * c + 3]
        n = D.vcross(D.vsub(q, p), D.vsub(r, p))
        ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
        if ln < 1e-12:
            continue
        tris.append((a, b, c))
        nrm.append((n[0] / ln, n[1] / ln, n[2] / ln))
    up = list(range(len(tris)))

    def root(x):
        while up[x] != x:
            up[x] = up[up[x]]
            x = up[x]
        return x
    edges = {}
    for t, (a, b, c) in enumerate(tris):
        for e in ((ids[a], ids[b]), (ids[b], ids[c]), (ids[c], ids[a])):
            edges.setdefault((min(e), max(e)), []).append(t)
    cos = math.cos(math.radians(angle))
    for ts in edges.values():
        if len(ts) == 2:
            n1, n2 = nrm[ts[0]], nrm[ts[1]]
            if n1[0] * n2[0] + n1[1] * n2[1] + n1[2] * n2[2] > cos:
                up[root(ts[0])] = root(ts[1])
    out_v, out_f, new = [], [], {}
    for t, tri in enumerate(tris):
        r = root(t)
        for a in tri:
            k = (r, ids[a])
            if k not in new:
                new[k] = len(out_v) // 3
                out_v += v[3 * a:3 * a + 3]
            out_f.append(new[k])
    return {"v": out_v, "f": out_f} if out_f else None


def acis_records(data):
    if not data:
        return {}
    if D.sab_start(data) >= 0:
        return D.parse_sab(data)
    return D.parse_sat(data.decode("latin-1"))


# ---------------------------------------------------------------------------
# tessellation
# ---------------------------------------------------------------------------

def _close(a, b, tol=1e-6):
    return abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < tol and abs(a[2] - b[2]) < tol


def _frame(n):
    ref = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = D.vnorm(D.vsub(ref, D.vmul(n, D.vdot(ref, n))))
    return u, D.vcross(n, u)


def _edge_points(recs, er, xform, cache):
    """dxf2mpr.edge_points, once per edge: both faces of an edge get the
    same points, so the welded mesh closes."""
    if er.idx not in cache:
        cache[er.idx] = D.edge_points(recs, er, xform)
    return cache[er.idx]


def _loop_points(recs, loop_rec, xform, cache):
    """One face loop as a closed polygon (last point not repeated)."""
    start = D.ptr(loop_rec.f(2))
    out, ce, g = [], start, 0
    while ce is not None and ce in recs and g < 20000:
        g += 1
        cr = recs[ce]
        ei = D.ptr(cr.f(4))
        if ei is not None and ei in recs:
            pts = _edge_points(recs, recs[ei], xform, cache)
            if pts:
                if (cr.f(5) or "forward") != "forward":
                    pts = pts[::-1]
                for p in pts:
                    if not out or not _close(out[-1], p):
                        out.append(p)
        ce = D.ptr(cr.f(1))
        if ce == start:
            break
    if len(out) > 1 and _close(out[0], out[-1]):
        out.pop()
    return out


def _face_loops(recs, fr, xform, cache):
    loops, lp, g = [], D.ptr(fr.f(2)), 0
    while lp is not None and lp in recs and g < 10000:
        g += 1
        pts = _loop_points(recs, recs[lp], xform, cache)
        if len(pts) >= 2:
            loops.append(pts)
        lp = D.ptr(recs[lp].f(1))
    return loops


def _area2(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) / 2.0


def _earcut(rings2d):
    """Triangles over 2D rings: the largest is the outline, the rest holes."""
    rings = [r for r in rings2d if len(r) >= 3]
    if not rings or _ec is None:
        return [], []
    rings.sort(key=lambda r: -abs(_area2(r)))
    verts, ends, order = [], [], []
    for k, r in enumerate(rings):
        # earcut wants the outline one way round and the holes the other
        a = _area2(r)
        if (k == 0) != (a > 0):
            r = r[::-1]
        order.append(r)
        verts.extend(r)
        ends.append(len(verts))
    idx = _ec.triangulate_float64(_np.array(verts, dtype=_np.float64).reshape(-1, 2),
                                      _np.array(ends, dtype=_np.uint32))
    return order, [int(i) for i in idx]


def _planar(loops, normal):
    u, v = _frame(normal)
    rings3 = loops
    rings2 = [[(D.vdot(p, u), D.vdot(p, v)) for p in lp] for lp in loops]
    # earcut reorders the rings; rebuild the matching 3D list the same way
    pairs = sorted(zip(rings2, rings3), key=lambda t: -abs(_area2(t[0])) if len(t[0]) >= 3 else 0)
    pairs = [t for t in pairs if len(t[0]) >= 3]
    if not pairs:
        return [], []
    order2, idx = _earcut([t[0] for t in pairs])
    pts = []
    for (r2, r3), o2 in zip(pairs, order2):
        pts.extend(r3 if o2 is r2 else r3[::-1])
    return pts, idx


def _cyl_param(p, axis, base, u, v):
    d = D.vsub(p, base)
    return math.atan2(D.vdot(d, v), D.vdot(d, u)), D.vdot(d, axis)


def _zip_rings(a, b):
    """Triangles between two closed rings round the same axis, given as
    (angle, t, point); both rings start at the smallest angle. Advances along
    whichever ring's next point comes first, so the rings' own points -- the
    ones the neighbouring faces use -- are all kept."""
    pts = [x[2] for x in a] + [x[2] for x in b]
    na, nb = len(a), len(b)
    tri = []
    i = j = 0
    while i < na or j < nb:
        an = a[(i + 1) % na][0] + (2 * math.pi if i + 1 >= na else 0)
        bn = b[(j + 1) % nb][0] + (2 * math.pi if j + 1 >= nb else 0)
        if j >= nb or (i < na and an <= bn):
            tri += [i % na, (i + 1) % na, na + j % nb]
            i += 1
        else:
            tri += [i % na, na + (j + 1) % nb, na + j % nb]
            j += 1
    return pts, tri


def _unwrap_ring(lp, axis, base, u, v):
    out = [(_cyl_param(p, axis, base, u, v)) + (p,) for p in lp]
    k = min(range(len(out)), key=lambda i: out[i][0])
    out = out[k:] + out[:k]
    # unwrapped so that angles grow along the ring
    if len(out) > 2:
        span = sum(((out[(i + 1) % len(out)][0] - out[i][0] + math.pi) % (2 * math.pi)) - math.pi
                   for i in range(len(out)))
        if span < 0:
            out = [out[0]] + out[1:][::-1]
    base_a = out[0][0]
    res, prev = [], None
    for a, t, p in out:
        a = base_a + ((a - base_a) % (2 * math.pi))
        if prev is not None and a < prev - 1e-9:
            a += 2 * math.pi
        res.append((a, t, p))
        prev = a
    return res


TWO_PI = 2 * math.pi


def _continuous(lp, axis, base, u, v):
    """(angle, t) along a ring with the angle unwrapped as it goes."""
    out, prev = [], None
    for p in lp:
        a, t = _cyl_param(p, axis, base, u, v)
        if prev is not None:
            a = prev + ((a - prev + math.pi) % TWO_PI) - math.pi
        prev = a
        out.append((a, t))
    return out


def _cylindrical(loops, axis, base):
    """A cylinder face, flattened to (angle x radius, t) and cut by earcut.

    A loop that goes once round the axis (the rim of a whole bore) cannot be
    flattened on its own: two such rims are cut open at a seam angle that
    misses every other loop, and become one outline. The other loops (where
    another bore breaks in) are moved by whole turns onto the outline's.
    Two rims and nothing else are simply zipped together."""
    u, v = _frame(axis)
    flat = [_continuous(lp, axis, base, u, v) for lp in loops]
    winding = [abs(abs(f[-1][0] - f[0][0] + (((f[0][0] - f[-1][0]) + math.pi) % TWO_PI - math.pi)) - TWO_PI) < 0.5
               for f in flat]
    rims = [k for k, w in enumerate(winding) if w]
    rest = [k for k, w in enumerate(winding) if not w]
    if len(rims) == 2 and not rest:
        a = _unwrap_ring(loops[rims[0]], axis, base, u, v)
        b = _unwrap_ring(loops[rims[1]], axis, base, u, v)
        return _zip_rings(a, b)
    p0 = loops[0][0]
    r = D.vlen(D.vsub(p0, D.vadd(base, D.vmul(axis, D.vdot(D.vsub(p0, base), axis))))) or 1.0
    def bend(a, t):
        # A rim runs at one t: flattened, its points would be collinear and
        # earcut drops collinear points, leaving gaps against the next face.
        # A hair of curvature keeps every one of them.
        return (a * r, t + 1e-3 * a * a)

    pairs = []
    if len(rims) == 2:
        # the seam: the middle of the widest angle no other loop touches
        angs = sorted(a % TWO_PI for k in rest for a, _t in flat[k])
        if angs:
            gaps = [(angs[i + 1] - angs[i], i) for i in range(len(angs) - 1)]
            gaps.append((angs[0] + TWO_PI - angs[-1], len(angs) - 1))
            g, i = max(gaps)
            s = angs[i] + g / 2.0
        else:
            s = 0.0
        sides = []
        for k in rims:
            ring = [(s + ((a - s) % TWO_PI), t, p) for (a, t), p in zip(flat[k], loops[k])]
            j = min(range(len(ring)), key=lambda i: ring[i][0])
            ring = ring[j:] + ring[:j]
            if len(ring) > 2 and ring[1][0] > ring[-1][0]:
                ring = [ring[0]] + ring[1:][::-1]       # angles growing
            sides.append(ring + [(ring[0][0] + TWO_PI, ring[0][1], ring[0][2])])
        a, b = sides
        outline = a + b[::-1]
        pairs.append(([bend(x, t) for x, t, _p in outline], [p for _x, _t, p in outline]))
        lo, hi = s, s + TWO_PI
    else:
        rest = list(range(len(loops)))
        lo = hi = None
    ref = None
    for k in sorted(rest, key=lambda k: -len(loops[k])):
        ring = flat[k]
        mid = sum(a for a, _t in ring) / len(ring)
        if lo is not None:
            shift = TWO_PI * math.floor((lo - mid) / TWO_PI + 1.0) if mid < lo else \
                -TWO_PI * math.ceil((mid - hi) / TWO_PI) if mid > hi else 0.0
        elif ref is None:
            ref, shift = mid, 0.0
        else:
            shift = TWO_PI * round((ref - mid) / TWO_PI)
        pairs.append(([bend(a + shift, t) for a, t in ring], loops[k]))
    pairs = [t for t in pairs if len(t[0]) >= 3]
    pairs.sort(key=lambda t: -abs(_area2(t[0])))
    order2, idx = _earcut([t[0] for t in pairs])
    pts = []
    for (r2, r3), o2 in zip(pairs, order2):
        pts.extend(r3 if o2 is r2 else r3[::-1])
    return pts, idx


def _newell(lp):
    n = [0.0, 0.0, 0.0]
    for i in range(len(lp)):
        a, b = lp[i], lp[(i + 1) % len(lp)]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    return D.vnorm(tuple(n))


def mesh_body(recs, body):
    """The body as triangles, face by face: {"v": [...], "f": [...]}."""
    xform = D._identity()
    tp = D.ptr(body.f(3))
    if tp is not None and tp in recs and recs[tp].type == "transform":
        xform = D._parse_transform(recs[tp])
    v, f, cache = [], [], {}
    for fr in D._body_faces(recs, body):
        loops = _face_loops(recs, fr, xform, cache)
        if not loops:
            continue
        si = D.ptr(fr.f(5))
        sr = recs.get(si) if si is not None else None
        pts, idx = [], []
        cyl = None
        if sr is not None and sr.type == "cone-surface":
            cyl = D._cyl_from_cone(sr, [[{"p0": p, "p1": p, "r": None, "c": None, "n": None, "m": None}
                                         for p in lp] for lp in loops], xform, [])
        elif sr is not None and sr.type == "spline-surface":
            cyl = D._cyl_from_spline(sr, xform)
            if cyl is None:
                # a spline surface dxf2mpr cannot read (ASM 2xx writes some
                # differently): the cylinder from the face's circular edges,
                # as dxf2mpr does for the bores
                cyl = D._cyl_from_loops(D._face_loops(recs, fr, xform))
        if cyl is not None:
            pts, idx = _cylindrical(loops, cyl.axis, cyl.base)
        else:
            normal = None
            if sr is not None and sr.type == "plane-surface":
                pl = D._plane_of(sr, xform)
                normal = pl[1] if pl else None
            if normal is None:
                normal = _newell(max(loops, key=len))
            pts, idx = _planar(loops, normal)
        if not idx:
            continue
        b = len(v) // 3
        for p in pts:
            v += [round(p[0], 3), round(p[1], 3), round(p[2], 3)]
        f += [b + i for i in idx]
    return {"v": v, "f": f} if f else None


def _closed(mesh):
    """Every edge of the welded mesh is shared by two triangles."""
    key = {}
    vv = mesh["v"]
    ids = []
    for k in range(0, len(vv), 3):
        q = (round(vv[k], 2), round(vv[k + 1], 2), round(vv[k + 2], 2))
        ids.append(key.setdefault(q, len(key)))
    count = {}
    ff = mesh["f"]
    for k in range(0, len(ff), 3):
        a, b, c = ids[ff[k]], ids[ff[k + 1]], ids[ff[k + 2]]
        for e in ((a, b), (b, c), (c, a)):
            if e[0] == e[1]:
                continue
            e = (min(e), max(e))
            count[e] = count.get(e, 0) + 1
    return bool(count) and all(n % 2 == 0 for n in count.values())


# ---------------------------------------------------------------------------
# dump
# ---------------------------------------------------------------------------

def dump(src, with_mesh=True):
    ext = os.path.splitext(src)[1].lower()
    items = read_dwg(src) if ext == ".dwg" else read_dxf(src)
    objects = []
    for handle, layer, user, kind, data in items:
        rec = {"type": "Brep" if kind == "3DSOLID" else kind, "layer": layer, "name": "",
               "user": user, "handle": handle}
        if kind == "MESH":
            # a fitting: no ACIS, the mesh is all there is
            vs = data["v"]
            rec.update({"type": "Mesh", "bbox": [[min(vs[0::3]), min(vs[1::3]), min(vs[2::3])],
                                                  [max(vs[0::3]), max(vs[1::3]), max(vs[2::3])]],
                        "solid": _closed(data), "volume": None, "cylinders": [],
                        "mesh": crease_split(data) if with_mesh else None})
            objects.append(rec)
            continue
        recs = acis_records(data)
        shapes = D.build_shapes(recs) if recs else []
        if not shapes:
            rec["note"] = "ACIS не прочитан"
            objects.append(rec)
            continue
        pts, cyls, meshes = [], [], []
        for sh in shapes:
            bb = sh.bbox()
            if bb:
                pts += [bb[:3], bb[3:]]
            for h in sh.holes:
                cyls.append({"c": [round(x, 4) for x in h.base],
                             "axis": [round(x, 6) for x in h.axis],
                             "r": round(h.radius, 4), "t0": round(h.tmin, 4), "t1": round(h.tmax, 4)})
        if with_mesh:
            for bi in sorted(i for i, r in recs.items() if r.type == "body"):
                m = _occt.mesh_body(recs, recs[bi]) if _occt else None
                if m is None:
                    m = mesh_body(recs, recs[bi])
                if m:
                    meshes.append(m)
        mesh = None
        if meshes:
            mesh = {"v": [], "f": []}
            for m in meshes:
                b = len(mesh["v"]) // 3
                mesh["v"] += m["v"]
                mesh["f"] += [b + i for i in m["f"]]
            vs = mesh["v"]
            pts += [(min(vs[0::3]), min(vs[1::3]), min(vs[2::3])),
                    (max(vs[0::3]), max(vs[1::3]), max(vs[2::3]))]
        lo = [round(min(p[k] for p in pts), 4) for k in range(3)]
        hi = [round(max(p[k] for p in pts), 4) for k in range(3)]
        rec.update({"bbox": [lo, hi], "solid": _closed(mesh) if mesh else kind == "3DSOLID",
                    "volume": None, "cylinders": cyls, "mesh": mesh})
        objects.append(rec)
    return {"source": os.path.abspath(src), "imported": True, "units": "Millimeters", "version": VERSION,
            "reader": "libredwg+dxf2mpr" if ext == ".dwg" else "dxf2mpr",
            "mesher": mesher() if with_mesh else None, "objects": objects}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    data = dump(argv[0])
    tmp = argv[1] + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    os.replace(tmp, argv[1])
    n = len(data["objects"])
    print("%d objects, %d bores, %d not closed" % (
        n, sum(len(o.get("cylinders", [])) for o in data["objects"]),
        sum(1 for o in data["objects"] if o.get("solid") is False)))
    return 0


if __name__ == "__main__":
    sys.exit(main())

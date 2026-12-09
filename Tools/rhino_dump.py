#! python3
# -*- coding: utf-8 -*-
r"""
rhino_dump.py -- runs INSIDE Rhino 8: read a model (DWG, DXF, 3DM ...) and
dump every solid to JSON for check_model.py.

Binary DWG cannot be read with plain Python; Rhino reads it natively. This
script is sent to a running Rhino by check_order.py through RhinoCode:

    "C:\Program Files\Rhino 8\System\RhinoCode.exe" --rhino <id> script rhino_dump.py

It imports the model into a headless document (RhinoDoc.CreateHeadless), so
the model the user has open is never touched, and writes per object: layer,
name, user text (Rhino carries a DWG's "Rhino" XDATA in as user text: ID,
Banding, ...), bounding box, whether it is a closed solid, its volume, and
every cylindrical face -- centre, axis, radius and its extent along the axis --
and the body as a triangle mesh, which check_model.py turns into a GLB for the
3D view on the check page.

RhinoCode passes no arguments, so they come from a file:

    %LOCALAPPDATA%\CNC-fitting\rhino_dump_args.json   {"in": ..., "out": ...}

On failure it writes <out>.err with the traceback instead.
"""
import json
import math
import os
import traceback

import Rhino

ARGS = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                    "CNC-fitting", "rhino_dump_args.json")
TOL = 0.01


def pt(p):
    return [round(p.X, 4), round(p.Y, 4), round(p.Z, 4)]


def cylinders(brep):
    out = []
    for f in brep.Faces:
        ok, cyl = f.TryGetFiniteCylinder(TOL)
        if not ok:
            ok, cyl = f.TryGetCylinder(TOL)
        if not ok:
            continue
        ax, c0 = cyl.Axis, cyl.Center
        ts = []
        for ei in f.AdjacentEdges():
            e = brep.Edges[ei]
            for t in (e.Domain.T0, e.Domain.Mid, e.Domain.T1):
                v = e.PointAt(t) - c0
                ts.append(v.X * ax.X + v.Y * ax.Y + v.Z * ax.Z)
        if not ts:
            continue
        out.append({"c": pt(c0), "axis": [round(ax.X, 6), round(ax.Y, 6), round(ax.Z, 6)],
                    "r": round(cyl.Radius, 4), "t0": round(min(ts), 4), "t1": round(max(ts), 4)})
    return out


def mesh_of(brep):
    """The body as triangles, each Brep face meshed on its own (not welded
    to its neighbours), so the viewer can draw the Brep's edges as the
    mesh's open edges: {"v": [x, y, z, ...], "f": [a, b, c, ...]}."""
    parts = Rhino.Geometry.Mesh.CreateFromBrep(brep, Rhino.Geometry.MeshingParameters.Default)
    if not parts:
        return None
    m = Rhino.Geometry.Mesh()
    for p in parts:
        m.Append(p)
    m.Faces.ConvertQuadsToTriangles()
    v = []
    for p in m.Vertices:
        v += [round(p.X, 2), round(p.Y, 2), round(p.Z, 2)]
    f = []
    for i in range(m.Faces.Count):
        q = m.Faces[i]
        f += [q.A, q.B, q.C]
    return {"v": v, "f": f}


def mesh_of_mesh(mesh):
    """A mesh object as triangles, unwelded along its edges sharper than 30
    degrees, so its sharp edges are open edges the viewer draws."""
    m = mesh.DuplicateMesh()
    m.Faces.ConvertQuadsToTriangles()
    m.Unweld(math.radians(30.0), True)
    v = []
    for p in m.Vertices:
        v += [round(p.X, 2), round(p.Y, 2), round(p.Z, 2)]
    f = []
    for i in range(m.Faces.Count):
        q = m.Faces[i]
        f += [q.A, q.B, q.C]
    return {"v": v, "f": f} if f else None


def dump(src, dst):
    doc = Rhino.RhinoDoc.CreateHeadless(None)
    try:
        ok = doc.Import(src)
        out = []
        for obj in doc.Objects:
            geo = obj.Geometry
            brep = None
            if isinstance(geo, Rhino.Geometry.Brep):
                brep = geo
            elif isinstance(geo, Rhino.Geometry.Extrusion):
                brep = geo.ToBrep()
            rec = {"type": str(obj.ObjectType),
                   "layer": doc.Layers[obj.Attributes.LayerIndex].FullPath,
                   "name": obj.Attributes.Name, "user": {}}
            us = obj.Attributes.GetUserStrings()
            for k in us.AllKeys:
                rec["user"][k] = us[k]
            if brep is not None:
                bb = brep.GetBoundingBox(True)
                rec["bbox"] = [pt(bb.Min), pt(bb.Max)]
                rec["solid"] = bool(brep.IsSolid)
                rec["volume"] = round(brep.GetVolume(), 2) if brep.IsSolid else None
                rec["cylinders"] = cylinders(brep)
                rec["mesh"] = mesh_of(brep)
            elif isinstance(geo, Rhino.Geometry.Mesh):
                # a fitting (hinge, handle, runner ...): drawn, not checked
                rec["type"] = "Mesh"
                bb = geo.GetBoundingBox(True)
                rec["bbox"] = [pt(bb.Min), pt(bb.Max)]
                rec["solid"] = bool(geo.IsClosed)
                rec["volume"] = None
                rec["cylinders"] = []
                rec["mesh"] = mesh_of_mesh(geo)
            out.append(rec)
        data = {"source": src, "imported": bool(ok),
                "units": str(doc.ModelUnitSystem), "objects": out}
    finally:
        doc.Dispose()
    tmp = dst + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    if os.path.exists(dst):
        os.remove(dst)
    os.rename(tmp, dst)


def run():
    dst = None
    try:
        with open(ARGS, encoding="utf-8") as fh:
            a = json.load(fh)
        dst = a["out"]
        dump(a["in"], dst)
    except Exception:
        if dst:
            with open(dst + ".err", "w", encoding="utf-8") as fh:
                fh.write(traceback.format_exc())


run()

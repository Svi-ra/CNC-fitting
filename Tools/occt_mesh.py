#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
occt_mesh.py -- an ACIS body rebuilt as an Open CASCADE B-rep and meshed by
OCCT's BRepMesh_IncrementalMesh, for the checker's 3D view (GLB).

    ACIS records (dxf2mpr.parse_sat / parse_sab)
      vertex           -> TopoDS_Vertex, one per ACIS vertex
      intcurve / exactcur, ellipse, straight
                       -> Geom_BSplineCurve / Geom_Circle / Geom_Line, an edge
                          shared by both its faces
      spline-surface (exactsur), plane, cone (cylinder)
                       -> Geom_BSplineSurface / Geom_Plane / Geom_Cylindrical-
                          or Geom_ConicalSurface
      loop / coedge    -> wires; ShapeFix puts in the p-curves and turns the
                          wires and faces the right way
    shell -> solid -> BRepMesh_IncrementalMesh -> triangles per face

Because the edges are shared, BRepMesh discretises each one once and both of
its faces end on the same points: the mesh closes. Each face still keeps its
own vertices (as the earcut mesher did), so its outline stays an open edge
of the mesh for the viewer's outlines.

Needs Open CASCADE's Python bindings, OCP (LGPL-2.1 OCCT,
https://github.com/Open-Cascade-SAS/OCCT): pip install cadquery-ocp.
Without them available() is False and dwg_dump.py meshes with earcut.
"""

from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dxf2mpr as D  # noqa: E402

try:
    from OCP.BRep import BRep_Builder, BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeSolid
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.Geom import (Geom_BSplineCurve, Geom_BSplineSurface, Geom_Circle,
                          Geom_ConicalSurface, Geom_CylindricalSurface, Geom_Line, Geom_Plane)
    from OCP.GeomAPI import GeomAPI_ProjectPointOnCurve
    from OCP.ShapeFix import ShapeFix_Shape, ShapeFix_Solid
    try:                        # OCCT 8: NCollection arrays under their own names
        from OCP.OCP.collections import Array1_int as TColStd_Array1OfInteger,             Array1_double as TColStd_Array1OfReal, Array2_double as TColStd_Array2OfReal,             Array1_gp_Pnt as TColgp_Array1OfPnt, Array2_gp_Pnt as TColgp_Array2OfPnt
    except ImportError:         # OCCT 7
        from OCP.TColStd import TColStd_Array1OfInteger, TColStd_Array1OfReal, TColStd_Array2OfReal
        from OCP.TColgp import TColgp_Array1OfPnt, TColgp_Array2OfPnt
    from OCP.TopAbs import TopAbs_FACE, TopAbs_FORWARD, TopAbs_REVERSED, TopAbs_SHELL
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS, TopoDS_Edge, TopoDS_Face, TopoDS_Shell, \
        TopoDS_Vertex, TopoDS_Wire
    from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Pnt
    _OK = True
except ImportError:
    _OK = False

# Mesh fineness: chord off the true surface at most LIN mm, and at most ANG
# radians between neighbouring facets round a curve (a small bore gets ~13
# sides, a large one more, by LIN). 0.05 / 0.35 doubles the triangles for
# no visible gain.
LIN = 0.1
ANG = 0.5
TOL = 1e-4          # vertex / edge / face tolerance, mm


def _cast_face(s):
    return TopoDS.Face_s(s) if hasattr(TopoDS, "Face_s") else TopoDS.Face(s)


def _cast_shell(s):
    return TopoDS.Shell_s(s) if hasattr(TopoDS, "Shell_s") else TopoDS.Shell(s)


def available():
    return _OK


# ---------------------------------------------------------------------------
# ACIS -> OCCT geometry
# ---------------------------------------------------------------------------

def _knots_mults(flat, deg):
    """ACIS writes each knot as value + multiplicity, leaving out one at each
    end; OCCT wants the clamped multiplicities."""
    ks, ms = [], []
    for k in flat:
        if ks and abs(k - ks[-1]) < 1e-12:
            ms[-1] += 1
        else:
            ks.append(k)
            ms.append(1)
    if ks:
        ms[0] += 1
        ms[-1] += 1
        ms = [min(m, deg + 1) for m in ms]
    return ks, ms


def _arr1(vals, cls):
    a = cls(1, len(vals))
    for i, x in enumerate(vals):
        a.SetValue(i + 1, x)
    return a


def _pnt(p):
    return gp_Pnt(float(p[0]), float(p[1]), float(p[2]))


def _dir(d):
    return gp_Dir(float(d[0]), float(d[1]), float(d[2]))


def _bspline_curve(cur, xform):
    sc = D.parse_spline_curve(cur.raw)
    if not sc or not sc.get("knots"):
        return None
    deg, cps = sc["deg"], sc["cps"]
    ks, ms = _knots_mults(sc["knots"][1:-1], deg)
    if sum(ms) != len(cps) + deg + 1:
        return None
    poles = _arr1([_pnt(D._apply(xform, c[:3])) for c in cps], TColgp_Array1OfPnt)
    weights = _arr1([c[3] for c in cps], TColStd_Array1OfReal)
    try:
        return Geom_BSplineCurve(poles, weights, _arr1(ks, TColStd_Array1OfReal),
                                 _arr1(ms, TColStd_Array1OfInteger), deg)
    except Exception:
        return None


def _spline_surface(sr, xform):
    """exactsur nubs / nurbs -> Geom_BSplineSurface (u runs fastest in the
    control points)."""
    toks = D._blob(sr.raw)
    if not toks:
        return None
    p = 1 if toks[0] == "exactsur" else 3 if toks[0] == "exact_spl_sur" else None
    if p is None:
        return None
    try:
        kind = toks[p]
        if kind not in ("nubs", "nurbs"):
            return None
        du, dv = int(toks[p + 1]), int(toks[p + 2])
        p += 3 + (1 if kind == "nurbs" else 0) + 4
        nku, nkv = int(toks[p]), int(toks[p + 1])
        p += 2
        ku, kv = [], []
        _mu, p = D._read_knots(toks, p, nku, ku)
        _mv, p = D._read_knots(toks, p, nkv, kv)
        uk, um = _knots_mults(ku, du)
        vk, vm = _knots_mults(kv, dv)
        nu, nv = sum(um) - du - 1, sum(vm) - dv - 1
        wide = 4 if kind == "nurbs" else 3
        if nu < 2 or nv < 2 or p + nu * nv * wide > len(toks):
            return None
        poles = TColgp_Array2OfPnt(1, nu, 1, nv)
        weights = TColStd_Array2OfReal(1, nu, 1, nv)
        for v in range(nv):
            for u in range(nu):
                b = p + (v * nu + u) * wide
                q = (float(toks[b]), float(toks[b + 1]), float(toks[b + 2]))
                poles.SetValue(u + 1, v + 1, _pnt(D._apply(xform, q)))
                weights.SetValue(u + 1, v + 1, float(toks[b + 3]) if wide == 4 else 1.0)
        return Geom_BSplineSurface(poles, weights, _arr1(uk, TColStd_Array1OfReal),
                                   _arr1(vk, TColStd_Array1OfReal), _arr1(um, TColStd_Array1OfInteger),
                                   _arr1(vm, TColStd_Array1OfInteger), du, dv)
    except Exception:
        return None


def _surface(sr, xform):
    if sr is None:
        return None
    if sr.type == "plane-surface":
        pl = D._plane_of(sr, xform)
        return Geom_Plane(_pnt(pl[0]), _dir(pl[1])) if pl else None
    if sr.type == "spline-surface":
        return _spline_surface(sr, xform)
    if sr.type == "cone-surface":
        try:
            c = tuple(float(sr.f(i)) for i in (1, 2, 3))
            ax = tuple(float(sr.f(i)) for i in (4, 5, 6))
            mj = tuple(float(sr.f(i)) for i in (7, 8, 9))
            ratio, sine, cosine = float(sr.f(10)), float(sr.f(11)), float(sr.f(12))
        except (TypeError, ValueError):
            return None
        if abs(ratio - 1.0) > 1e-6:
            return None
        r = D.vlen(mj) * xform[4]
        a3 = gp_Ax3(_pnt(D._apply(xform, c)), _dir(D._apply_dir(xform, ax)),
                    _dir(D._apply_dir(xform, mj)))
        if abs(sine) < 1e-9:
            return Geom_CylindricalSurface(a3, r)
        return Geom_ConicalSurface(a3, math.atan2(abs(sine), abs(cosine)), r)
    return None


def _curve(cur, xform):
    if cur is None or cur.type == "straight-curve":
        return None                     # a line between the vertices
    if cur.type == "ellipse-curve":
        arc = D._arc_of_curve(cur, xform)
        if arc:
            try:
                mj = tuple(float(cur.f(i)) for i in (7, 8, 9))
                ax = gp_Ax2(_pnt(arc[0]), _dir(arc[2]), _dir(D._apply_dir(xform, mj)))
            except (TypeError, ValueError, Exception):
                ax = gp_Ax2(_pnt(arc[0]), _dir(arc[2]))
            return Geom_Circle(gp_Circ(ax, arc[1]))
        return None
    if cur.type in ("intcurve-curve", "curve"):
        return _bspline_curve(cur, xform)
    return None


# ---------------------------------------------------------------------------
# topology
# ---------------------------------------------------------------------------

class _Builder:
    def __init__(self, recs, xform):
        self.recs, self.xform = recs, xform
        self.b = BRep_Builder()
        self.verts, self.edges = {}, {}

    def vertex(self, vi):
        if vi not in self.verts:
            p = D._vertex_point(self.recs, vi, self.xform)
            if p is None:
                return None, None
            v = TopoDS_Vertex()
            self.b.MakeVertex(v, _pnt(p), TOL)
            self.verts[vi] = (v, p)
        return self.verts[vi]

    def edge(self, ei):
        """The ACIS edge as a TopoDS_Edge running from its start vertex to
        its end vertex, built once and shared by both faces."""
        if ei in self.edges:
            return self.edges[ei]
        er = self.recs[ei]
        v0, p0 = self.vertex(D.ptr(er.f(1)))
        v1, p1 = self.vertex(D.ptr(er.f(2)))
        if v0 is None or v1 is None:
            self.edges[ei] = None
            return None
        ci = D.ptr(er.f(4))
        cur = self.recs.get(ci) if ci is not None else None
        curve = _curve(cur, self.xform)
        closed = v0.IsSame(v1)
        if curve is None:
            if closed:
                self.edges[ei] = None
                return None
            d = D.vsub(p1, p0)
            ln = D.vlen(d)
            if ln < 1e-9:
                self.edges[ei] = None
                return None
            curve, t0, t1 = Geom_Line(_pnt(p0), _dir(d)), 0.0, ln
        else:
            t0, t1 = self._range(curve, p0, p1, closed, er, cur)
            if t0 is None:
                self.edges[ei] = None
                return None
            if t0 > t1:
                curve = curve.Reversed()
                t0, t1 = self._range(curve, p0, p1, closed, er, cur)
        e = TopoDS_Edge()
        self.b.MakeEdge(e, curve, TOL)
        self.b.Add(e, v0.Oriented(TopAbs_FORWARD))
        self.b.Add(e, v1.Oriented(TopAbs_REVERSED))
        self.b.Range(e, t0, t1)
        self.edges[ei] = e
        return e

    @staticmethod
    def _range(curve, p0, p1, closed, er, cur):
        f, l = curve.FirstParameter(), curve.LastParameter()
        if closed:
            # once round: the edge runs with the curve unless one of the two
            # (edge, curve record) is reversed
            rev = ((er.f(5) or "forward") != "forward") != ((cur.f(1) or "forward") == "reversed")
            return (l, f) if rev else (f, l)
        try:
            pr0 = GeomAPI_ProjectPointOnCurve(_pnt(p0), curve)
            pr1 = GeomAPI_ProjectPointOnCurve(_pnt(p1), curve)
            if pr0.NbPoints() == 0 or pr1.NbPoints() == 0:
                return None, None
            t0, t1 = pr0.LowerDistanceParameter(), pr1.LowerDistanceParameter()
        except Exception:
            return None, None
        if curve.IsPeriodic() or isinstance(curve, Geom_Circle):
            per = curve.Period()
            fwd = (er.f(5) or "forward") == "forward"
            if fwd:
                while t1 <= t0 + 1e-9:
                    t1 += per
            else:
                while t0 <= t1 + 1e-9:
                    t0 += per
        return t0, t1

    def face(self, fr):
        surf = _surface(self.recs.get(D.ptr(fr.f(5))), self.xform)
        if surf is None:
            return None
        f = TopoDS_Face()
        self.b.MakeFace(f, surf, TOL)
        lp, g, n = D.ptr(fr.f(2)), 0, 0
        while lp is not None and lp in self.recs and g < 10000:
            g += 1
            w = self.wire(self.recs[lp])
            if w is None:
                return None
            self.b.Add(f, w)
            n += 1
            lp = D.ptr(self.recs[lp].f(1))
        if not n:
            return None
        return f.Reversed() if (fr.f(6) or "forward") == "reversed" else f

    def wire(self, loop_rec):
        w = TopoDS_Wire()
        self.b.MakeWire(w)
        start = D.ptr(loop_rec.f(2))
        ce, g, n = start, 0, 0
        while ce is not None and ce in self.recs and g < 20000:
            g += 1
            cr = self.recs[ce]
            e = self.edge(D.ptr(cr.f(4)))
            if e is None:
                return None
            self.b.Add(w, e if (cr.f(5) or "forward") == "forward" else e.Reversed())
            n += 1
            ce = D.ptr(cr.f(1))
            if ce == start:
                break
        return w if n else None


def body_shape(recs, body):
    """The ACIS body as a fixed OCCT solid (or shell, if it will not close),
    or None when a face cannot be rebuilt."""
    xform = D._identity()
    tp = D.ptr(body.f(3))
    if tp is not None and tp in recs and recs[tp].type == "transform":
        xform = D._parse_transform(recs[tp])
    bd = _Builder(recs, xform)
    shell = TopoDS_Shell()
    bd.b.MakeShell(shell)
    n = 0
    for fr in D._body_faces(recs, body):
        f = bd.face(fr)
        if f is None:
            return None
        bd.b.Add(shell, f)
        n += 1
    if not n:
        return None
    fix = ShapeFix_Shape(shell)
    fix.SetPrecision(TOL)
    fix.SetMaxTolerance(0.05)
    fix.Perform()
    shape = fix.Shape()
    # a closed shell becomes a solid, faces turned outwards
    try:
        ex = TopExp_Explorer(shape, TopAbs_SHELL)
        if ex.More():
            sh = _cast_shell(ex.Current())
            if BRep_Tool.IsClosed_s(sh):
                ms = BRepBuilderAPI_MakeSolid(sh)
                if ms.IsDone():
                    sf = ShapeFix_Solid(ms.Solid())
                    sf.Perform()
                    shape = sf.Shape()
    except Exception:
        pass
    return shape


# ---------------------------------------------------------------------------
# mesh
# ---------------------------------------------------------------------------

def mesh_shape(shape, lin=LIN, ang=ANG):
    """BRepMesh_IncrementalMesh over the shape; triangles face by face:
    {"v": [x, y, z, ...], "f": [a, b, c, ...]} or None."""
    mesher = BRepMesh_IncrementalMesh(shape, lin, False, ang, True)
    mesher.Perform()
    v, f = [], []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        face = _cast_face(ex.Current())
        ex.Next()
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        b = len(v) // 3
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(trsf)
            v += [round(p.X(), 3), round(p.Y(), 3), round(p.Z(), 3)]
        rev = face.Orientation() == TopAbs_REVERSED
        for i in range(1, tri.NbTriangles() + 1):
            t = tri.Triangle(i)
            a, c, d = t.Value(1), t.Value(2), t.Value(3)
            if rev:
                c, d = d, c
            f += [b + a - 1, b + c - 1, b + d - 1]
    return {"v": v, "f": f} if f else None


def mesh_body(recs, body):
    """The ACIS body meshed by OCCT, or None (the caller falls back)."""
    if not _OK:
        return None
    try:
        shape = body_shape(recs, body)
        return mesh_shape(shape) if shape is not None else None
    except Exception:
        return None

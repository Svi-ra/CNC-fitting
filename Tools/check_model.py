#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
check_model.py -- check an order's 3D model against itself, the cut list
and the MPR programs.

The model is <order>\3d_model\*.dxf (a .dwg, .3dm or STEP there is taken
only when there is no DXF). It becomes a JSON dump, cached under
%LOCALAPPDATA%\CNC-fitting\cache by the model file's path, size and time,
read one of two ways:

  * open tools, no Rhino: dwg_dump.py -- a DXF is read by dxf2mpr itself
    (solids as ACIS SAT, ACIS SAB or ASM binary; XDATA -- ID, Banding, ...
    -- straight from the entity); a DWG first goes through LibreDWG's
    dwgread; Open CASCADE (occt_mesh.py) meshes the bodies for the 3D view,
    mapbox-earcut where OCCT is missing
  * Rhino 8 (other formats, and the fallback): rhino_dump.py is sent to a
    running Rhino through RhinoCode

With neither the model is reported as not checked.

Checks (messages in Russian, for the shop):

  model itself
    * every object is a closed solid; it carries an ID
    * every body of one material has the same thickness
    * banding on a panel thinner than 6 mm
    * banding only on open edges: a banded face that other bodies cover
      all over (touching it or sunk past it) is a warning; covered in part
      it is open
    * bounding boxes that overlap; a thin panel sunk <= 10 mm into another by
      its full thickness stands in a groove: the other body has to be empty
      there (points tested against its mesh), and its program has to saw
      that groove -- a <109 Nuten> holding the spot, as the program lies by
      its bores, from the face it works, deep enough. Nothing is said when
      both hold
    * a bore that opens onto another part has a coaxial bore there (pairs of
      fittings); marks under 1.5 mm deep are left out, and so are Ø15
      Rastex housings, whose bolt goes into the other part's edge, and two
      through bores of one diameter up to 3 mm apart (confirmats of two
      modules side by side, screwed in towards each other off one axis)
  model <-> cut list
    * every cut-list line has its bodies, by material (= layer), name (= ID
      without "-N") and size; their count is cant.; no body is left over
    * the banding, read as gh_brep2mpr reads BAND / BANDTYPE: Banding's
      left + right (the edges along the grain) are the cut list's L-1/L-2,
      bottom + top are W-1/W-2, pair by pair; one BandType code is one
      banding material throughout the cut list. With the panel's plane in
      the model (Bbox / Plane as JSON) the banded faces are compared with
      the programs' banding marks too
    * for the 3D view, each body's banded faces: from the plane, else laid
      on through the programs' bores; a pair with one banded edge that
      neither settles is drawn on both, as "one of two"
  model <-> MPR
    * a body with bores has a program, a body without none
    * the bores per (vertical/horizontal, diameter, depth) in the model are
      the bores in its programs, face and back together. Lines that share
      name and size (two identical-looking dividers) split the bodies
      between them by this bore set.

Fittings -- hinges, handles, legs, runners ... -- are meshes (or bodies) on
a fittings layer ("furnitura"), each named by its ObjectName. They are not
parts: none of the checks above sees them. They go to the 3D view and to
the assembly scheme, and the scheme lists them on its last page.

Rhino cuts a cylinder at its seam into two faces; the halves share both end
points and are counted once. Coaxial bores across a gap are never merged
(dxf2mpr folds patches the way gh_brep2mpr does).

Usage:
    python check_model.py C:\orders\1863-A [--json model.json]

Standard library, plus what dwg_dump.py uses when it reads the model.
"""

from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
import unicodedata

from msgs import M, cat, join, same  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_banding as CB  # noqa: E402

try:
    import dwg_dump as DD  # noqa: E402
except Exception:                       # its reader is optional
    DD = None

HERE = os.path.dirname(os.path.abspath(__file__))
APPDATA = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CNC-fitting")
RHINO_DIRS = [r"C:\Program Files\Rhino 8\System"]
MODEL_EXT = (".dxf", ".dwg", ".3dm", ".stp", ".step")     # in order of preference
THIN = 6.0          # mm: no edge banding on anything thinner
GROOVE = 10.0       # mm: a thin panel sunk this deep is taken as grooved in
MARK_DEPTH = 1.5    # mm: shallower bores are marks, not fittings
COAX = 0.1          # mm: axes closer than this are one bore
NEAR = 3.0          # mm: closer than this but not coaxial -> misaligned
NO_MATE = (15.0,)   # mm: bore diameters that need no mating bore (Ø15: the Rastex connector housing)
# the layers that hold the fittings, not panels: "furnitura" in the shop's models
HW_LAYER = re.compile(r"furnitur|feronerie|fitting|hardware|фурнитур", re.I)


def is_panel_attr(o):
    """Says it is a panel: category Panel, in any case."""
    return str((o.get("user") or {}).get("category") or (o.get("user") or {}).get("Category") or "").strip().lower() == "panel"


def is_hardware(o):
    """A fitting, not a panel: on a fittings layer, or a mesh (a panel is
    always a solid) -- but a solid whose category is Panel is a panel on any
    layer: on a fittings layer it is misplaced (check_format says so), and
    taken for a fitting it would drop out of the parts, and a dowel into it
    would open onto nothing."""
    if o.get("type") == "Mesh":
        return True
    return bool(HW_LAYER.search(o.get("layer") or "")) and not is_panel_attr(o)

# ---------------------------------------------------------------------------
# Rhino
# ---------------------------------------------------------------------------


def find_model(order):
    hits = []
    for sub in ("3d_model", "3D_model", "model", ""):
        d = os.path.join(order, sub)
        if os.path.isdir(d):
            hits += sorted((f for f in os.listdir(d) if f.lower().endswith(MODEL_EXT)
                            and not f.startswith("~$")),
                           key=lambda f: (MODEL_EXT.index(os.path.splitext(f)[1].lower()), f))
            if hits:
                return [os.path.join(d, f) for f in hits]
    return []


def rhinocode():
    for d in RHINO_DIRS:
        p = os.path.join(d, "RhinoCode.exe")
        if os.path.exists(p):
            return p
    return None


def rhino_exe():
    for d in RHINO_DIRS:
        p = os.path.join(d, "Rhino.exe")
        if os.path.exists(p):
            return p
    return None


def _run(args, timeout=30):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                          creationflags=flags, encoding="utf-8", errors="replace")


def rhino_instances():
    """[id, ...] of running Rhinos RhinoCode can reach."""
    rc = rhinocode()
    if not rc:
        return []
    try:
        out = _run([rc, "list"]).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    return re.findall(r"(rhinocode_remotepipe_\d+)", out)


def rhino_process():
    """Is a Rhino.exe running at all (reachable or not)?"""
    try:
        out = _run(["tasklist", "/FI", "IMAGENAME eq Rhino.exe", "/NH"]).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "rhino.exe" in out.lower()


def rhino_status():
    if not rhino_exe():
        return {"installed": False, "running": False, "reachable": False}
    reach = bool(rhino_instances())
    return {"installed": True, "running": reach or rhino_process(), "reachable": reach}


def start_rhino():
    exe = rhino_exe()
    if not exe:
        raise RuntimeError("Rhino 8 не найден")
    subprocess.Popen([exe], close_fds=True)


def cache_path(model):
    st = os.stat(model)
    key = "%s|%d|%d" % (os.path.abspath(model).lower(), st.st_size, int(st.st_mtime))
    return os.path.join(APPDATA, "cache", hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def reader_status():
    """Can the model be read without Rhino (DXF always, DWG with
    LibreDWG), and meshed for the 3D view?"""
    exe = DD.dwgread() if DD else None
    return {"open": DD is not None, "dwg": bool(exe), "libredwg": exe,
            "mesh": bool(DD and DD.mesher()), "mesher": DD.mesher() if DD else None}


def _open_reader_for(model):
    ext = os.path.splitext(model)[1].lower()
    return DD is not None and (ext == ".dxf" or (ext == ".dwg" and bool(DD.dwgread())))


class Attrs(dict):
    """A body's attributes, as written, read by the key in any case: the
    standard writes every key with a small letter ("objectName"), older
    models with a capital ("ObjectName") -- both are read, the capitals are
    reported (check_format). The key as written wins over another case."""
    def _k(self, k):
        if dict.__contains__(self, k) or not isinstance(k, str):
            return k
        lk = k.lower()
        return next((x for x in self if isinstance(x, str) and x.lower() == lk), k)

    def get(self, k, d=None):
        return dict.get(self, self._k(k), d)

    def __getitem__(self, k):
        return dict.__getitem__(self, self._k(k))

    def __contains__(self, k):
        return dict.__contains__(self, self._k(k))


def attrs_any_case(data):
    """Every object's attributes made Attrs, in place; the data back."""
    for o in (data or {}).get("objects", []):
        if not isinstance(o.get("user"), Attrs):
            o["user"] = Attrs(o.get("user") or {})
    return data


def dump_model(model, timeout=180):
    """(data, None) or (None, why not). The open reader first, Rhino after."""
    dst = cache_path(model)
    if os.path.exists(dst):
        with open(dst, encoding="utf-8") as fh:
            data = json.load(fh)
        # a dump without meshes, or meshed by earcut, is made again when it
        # now can be (by OCCT)
        # and a dump older than the reader (version 2: the fittings' meshes)
        stale = _open_reader_for(model) and (data.get("version", 1) < getattr(DD, "VERSION", 1) or (
            DD.mesher() is not None and (
                (DD.mesher() == "occt" and data.get("mesher") != "occt") or
                any(o.get("bbox") and not o.get("mesh") for o in data.get("objects", [])))))
        if not stale:
            return data, None
    why_open = None
    if _open_reader_for(model):
        try:
            data = DD.dump(model)
            if any("bbox" in o for o in data["objects"]):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst + ".tmp", "w", encoding="utf-8") as fh:
                    json.dump(data, fh, ensure_ascii=False)
                os.replace(dst + ".tmp", dst)
                return data, None
            why_open = M("в модели не найдено ни одного прочитанного тела", "modelul nu are niciun corp citit",
                         "no readable bodies found in the model")
        except Exception as exc:        # fall back to Rhino
            why_open = M("чтение модели: %s", "citirea modelului: %s", "reading the model: %s", str(exc))
    data, why = _dump_rhino(model, dst, timeout)
    if data is None and why_open:
        why = M("%s; Rhino: %s", "%s; Rhino: %s", "%s; Rhino: %s", why_open, why)
    return data, why


def _dump_rhino(model, dst, timeout):
    rc = rhinocode()
    if not rc:
        return None, M("Rhino 8 не установлен — модель прочитать нечем", "Rhino 8 nu e instalat — modelul nu are cu ce fi citit",
                       "Rhino 8 is not installed — nothing can read the model")
    inst = rhino_instances()
    if not inst:
        if rhino_process():
            return None, M("Rhino открыт, но не принимает скрипты: закройте его стартовое окно, "
                           "выполните в Rhino команду ScriptEditor и запустите проверку ещё раз",
                           "Rhino e deschis, dar nu primește scripturi: închideți fereastra de start, "
                           "rulați în Rhino comanda ScriptEditor și porniți verificarea din nou",
                           "Rhino is open but takes no scripts: close its start window, "
                           "run the ScriptEditor command in Rhino and start the check again")
        return None, M("Rhino 8 не запущен — откройте Rhino и запустите проверку ещё раз",
                       "Rhino 8 nu e pornit — deschideți Rhino și porniți verificarea din nou",
                       "Rhino 8 is not running — open Rhino and start the check again")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for p in (dst, dst + ".err"):
        if os.path.exists(p):
            os.remove(p)
    with open(os.path.join(APPDATA, "rhino_dump_args.json"), "w", encoding="utf-8") as fh:
        json.dump({"in": os.path.abspath(model), "out": dst}, fh)
    try:
        _run([rc, "--rhino", inst[0], "script", os.path.join(HERE, "rhino_dump.py")], timeout)
    except subprocess.TimeoutExpired:
        return None, M("Rhino не ответил за %d с", "Rhino nu a răspuns în %d s", "Rhino did not answer in %d s", timeout)
    t_end = time.time() + timeout
    while time.time() < t_end:
        if os.path.exists(dst):
            with open(dst, encoding="utf-8") as fh:
                return json.load(fh), None
        if os.path.exists(dst + ".err"):
            with open(dst + ".err", encoding="utf-8") as fh:
                err = fh.read().strip().splitlines()
            return None, M("Rhino не смог прочитать модель: %s", "Rhino nu a putut citi modelul: %s",
                           "Rhino could not read the model: %s", err[-1] if err else "?")
        time.sleep(0.5)
    return None, M("Rhino не выдал результат за %d с", "Rhino nu a dat rezultatul în %d s",
                   "Rhino gave no result in %d s", timeout)


# ---------------------------------------------------------------------------
# geometry
# ---------------------------------------------------------------------------

def _sub(a, b): return [a[i] - b[i] for i in range(3)]
def _add(a, b): return [a[i] + b[i] for i in range(3)]
def _mul(a, s): return [x * s for x in a]
def _dot(a, b): return sum(a[i] * b[i] for i in range(3))
def _len(a): return math.sqrt(_dot(a, a))


def norm_name(s):
    s = unicodedata.normalize("NFC", (s or "").strip()).replace("ţ", "ț").replace("ş", "ș")
    return s.lower()


def stem(s):
    """A body's ID without its copy number: "fund mod-1-0" -> "fund mod-1"."""
    return norm_name(re.sub(r"-\d+$", "", (s or "").strip()))


def same_panel(p, name):
    """Is this body the cut-list panel `name` (normalised)? Its ObjectName
    says so outright. Without one, the ID is the panel name plus a copy
    number, and the name itself may end in a number too ("fund mod-1"), so
    only the ID loses its last "-N"; a name that came with a copy number of
    its own still matches without it."""
    if p.get("name"):
        return norm_name(p["name"]) == name
    s = stem(p["id"])
    return s == name or s == stem(name)


def bodies(data):
    """Parts from the dump, plus findings about objects that are not."""
    parts, out, shifts = [], [], {}
    for i, o in enumerate(data.get("objects", [])):
        if is_hardware(o):
            continue                    # a fitting: see hardware()
        if "bbox" not in o:
            out.append(finding("warning", "solid", M("объект %s на слое «%s» — не тело, пропущен",
                                                     "obiectul %s de pe stratul „%s” nu e corp, omis",
                                                     "object %s on layer \"%s\" is not a solid, skipped",
                                                     o.get("type"), o.get("layer"))))
            continue
        lo, hi = o["bbox"]
        bb = lo + hi
        dims = [hi[k] - lo[k] for k in range(3)]
        tax = dims.index(min(dims))
        holes, seen = [], set()
        for c in o.get("cylinders", []):
            a = c["axis"]
            p0, p1 = _add(c["c"], _mul(a, c["t0"])), _add(c["c"], _mul(a, c["t1"]))
            k = (round(c["r"], 2),) + tuple(sorted([tuple(round(x, 2) for x in p0),
                                                    tuple(round(x, 2) for x in p1)]))
            if k in seen:
                continue
            seen.add(k)
            ax = [abs(x) for x in a]
            vert = ax.index(max(ax)) == tax
            depth = c["t1"] - c["t0"]
            holes.append({"axis": a, "base": c["c"], "r": c["r"], "p0": p0, "p1": p1,
                          "L": depth, "kind": "V" if vert else "H",
                          "thru": vert and abs(depth - dims[tax]) < 0.05})
        u = o.get("user", {})
        parts.append({"i": i, "layer": o.get("layer"), "id": u.get("ID") or o.get("name") or "",
                      "name": (u.get("ObjectName") or "").strip(),
                      "band": u.get("Banding"), "btype": u.get("BandType"), "open": u.get("OpenType"), "plane": body_plane(u),
                      "solid": o.get("solid"), "mesh": o.get("mesh"), "bb": bb, "dims": dims, "tax": tax,
                      "t": dims[tax], "size": sorted(dims)[1:], "holes": holes})
        ok, f = check_plane(parts[-1])
        if isinstance(f, tuple):
            shifts[i] = f[1]
        elif f:
            out.append(f)
        if not ok:
            parts[-1]["plane"] = None
    out += shifted_planes(parts, shifts)
    return parts, out


def _unquote(v):
    """A value with its surrounding quotes taken off ("\"Foot M6\"" -> "Foot M6");
    a code in quotes is read all the same, and reported (check_format)."""
    v = str(v or "").strip()
    return v[1:-1].strip() if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'" else v


def hardware(data):
    """The fittings, one entry an object: its index in the dump, name (its
    code -- the `code` attribute -- else objectName, else id,
    else the layer), category, layer and box in mm."""
    out = []
    for i, o in enumerate(data.get("objects", [])):
        if not is_hardware(o) or "bbox" not in o:
            continue
        u = o.get("user", {})
        code = _unquote(u.get("code"))
        name = code or _unquote(u.get("objectName")) or re.sub(r"-\d+$", "", _unquote(u.get("id") or o.get("name")))
        out.append({"i": i, "name": name, "category": (u.get("category") or "").strip(),
                    "layer": o.get("layer"), "bb": o["bbox"]})
    return out


# The fasteners a panel is put together with, written by the Rhino app on the
# panel (Fitted = true, Category = Panel) as its `Hardware` XDATA:
# "Rastex 15":2,"Rastex 15":2,"Confirmat L50":5 -- a name and a count per
# joint, the same name again for the next joint (`,` or `;` between them);
# the name is quoted, but not always (Foot M6 adjustable:2,"Rastex 15":3).
# They go into the hardware list, and those the bores show are counted
# against them: a Rastex is its Ø15 housing in the face, a confirmat its
# Ø4.5-5 bore in the edge, a dowel its Ø8 bore in the edge -- one that does
# not run into a Ø15 housing, which would be the Rastex bolt's channel, and
# opens onto another part; a glide or an adjustable foot (crapodină,
# "Crapodina_8x25", "Foot M6 adjustable") its bore in the edge that opens onto
# no part -- the floor -- of the diameter its name gives (8 when it gives none).
# (pattern, bore kind, diameters or None: from the name, where the bore opens:
# "part", "free" or None: anywhere)
FASTENER_BORES = (
    (re.compile(r"rastex|minifix|excentric|eccentric|эксцентрик", re.I), "V", (15.0,), None),
    (re.compile(r"confirmat|конфирмат", re.I), "H", (4.5, 5.0), None),
    (re.compile(r"[sș]cant|шкант|dowel|dibl", re.I), "H", (8.0,), "part"),
    (re.compile(r"crapodin|подпятник|glide|\bfoot|picior|ножк|опор", re.I), "H", None, "free"),
)
GLIDE_DIA = 8.0     # mm: a glide's bore when its name gives no size


def _name_dias(names):
    """The diameters the names give ("Crapodina_8x25" -> 8), else GLIDE_DIA."""
    out = {float(m.group(1).replace(",", ".")) for n in names
           for m in [re.search(r"(\d+(?:[.,]\d+)?)\s*[xх×]\s*\d", n)] if m}
    return tuple(sorted(out)) or (GLIDE_DIA,)


def _opens_onto_part(h, p, parts):
    """Whether an end of h that lies on p's surface lies on another part too."""
    return any(_on_surface(p, end, 0.05) and any(b is not p and _on_surface(b, end, 0.1) for b in parts)
               for end in (h["p0"], h["p1"]))


def _into_housing(h, p):
    """Whether the edge bore h runs into one of p's Ø15 housings: one of its
    ends lies within the housing's radius of the housing's axis."""
    for c in p["holes"]:
        if c["kind"] != "V" or abs(2 * c["r"] - 15.0) > 0.15:
            continue
        for end in (h["p0"], h["p1"]):
            v = _sub(end, c["base"])
            r = _sub(v, _mul(c["axis"], _dot(v, c["axis"])))
            if _dot(r, r) ** 0.5 <= c["r"] + 0.5:
                return True
    return False


def fasteners_of(u):
    """{name: count} of a panel's `Hardware` attribute."""
    out = collections.Counter()
    for q, bare, n in re.findall(r'(?:"([^"]+)"|([^",;:]+))\s*:\s*(\d+)', u.get("Hardware") or ""):
        if (q or bare).strip():
            out[(q or bare).strip()] += int(n)
    return out


def fasteners(data):
    """The fasteners of every panel: [{i (the panel's index), name, qty}]."""
    return [{"i": i, "name": name, "qty": n}
            for i, o in enumerate(data.get("objects", [])) if not is_hardware(o)
            for name, n in sorted(fasteners_of(o.get("user", {})).items())]


# Every model is held to the latest standard: there are no older ones to
# spare, and what a model lacks is to be added to it, not passed over. The
# XDATA each panel carries (the Rhino app writes it):
PANEL_ATTRS = ("ID", "ObjectName", "Category", "OpenType", "Fitted", "Banding", "BandType", "Bbox")


def check_attributes(parts, data):
    """The panels' attributes: one warning an attribute some panels lack,
    with those panels -- the model is to be updated."""
    objs, out = data.get("objects", []), []
    for key in PANEL_ATTRS:
        miss = [p for p in parts if not str(objs[p["i"]].get("user", {}).get(key) or "").strip()]
        if not miss:
            continue
        names = ", ".join(label(p) for p in miss[:4]) + (" …" if len(miss) > 4 else "")
        out.append(finding("warning", "attr", M("атрибута %s нет у %d из %d деталей (%s) — модель нужно обновить",
                                                "atributul %s lipsește la %d din %d piese (%s) — modelul trebuie actualizat",
                                                "the %s attribute is missing from %d of %d parts (%s) — the model is to be updated",
                                                std_key(key), len(miss), len(parts), names),
                           bodies=[p["i"] for p in miss]))
    return out


# The attributes' spelling, the same in every model. The standard writes every
# key with a small letter: "objectName", "openType", "id", "code" -- but for
# Bbox, written with a capital (CAP_KEYS). A key that starts with a capital
# where it should not (ObjectName, ID) is read all the same, but
# reported, so the models are brought to one form; so is a standard key in
# another case ("objectname"), a fitting with no code (the fittings' list is
# by it) and a name in hardware not in quotes.
CAP_KEYS = ("Bbox",)     # the standard's keys written with a capital


def std_key(k):
    """The key as the standard writes it: a small first letter, all small
    when the key is all capitals ("ObjectName" -> "objectName", "ID" -> "id");
    a key of CAP_KEYS as it is there, in any case ("bbox" -> "Bbox")."""
    cap = next((c for c in CAP_KEYS if c.lower() == k.lower()), None)
    return cap or (k.lower() if k.isupper() else k[:1].lower() + k[1:])


ATTR_NAMES = tuple(std_key(a) for a in PANEL_ATTRS + ("Code", "Hardware"))


def _hw_label(o):
    u = o.get("user", {})
    return (u.get("objectName") or "").strip() or re.sub(r"-\d+$", "", (u.get("id") or "").strip()) or \
        str(u.get("code") or "").strip() or (o.get("layer") or "?")


def _obj_label(o):
    return _hw_label(o) if is_hardware(o) else (o.get("user", {}).get("id") or "?")


def _some(names):
    """"a ×2, b" -- the distinct names, counted, the first four."""
    c = collections.Counter(names)
    out = ", ".join(n + (" ×%d" % k if k > 1 else "") for n, k in sorted(c.items())[:4])
    return out + (" …" if len(c) > 4 else "")


def check_format(parts, data):
    """The attributes as they are written: keys with a capital, Bbox aside
    (one warning for the model, every such key counted), a standard key in
    another case ("bbox", "BBox" for Bbox; one a key), fittings with no code (one) and a name in hardware not in
    quotes (one a panel)."""
    objs, out = data.get("objects", []), []
    caps = collections.Counter()                 # key as written -> objects
    capped = []
    canon = {a.lower(): a for a in ATTR_NAMES}
    bad = collections.defaultdict(list)          # (as written, standard) -> object indices
    for i, o in enumerate(objs):
        mine = False
        for k in o.get("user", {}):
            if not isinstance(k, str) or not k:
                continue
            if k in CAP_KEYS:
                continue
            if k[0].isupper() and std_key(k) not in CAP_KEYS:
                caps[k] += 1
                mine = True
            elif k.lower() in canon and k != canon[k.lower()]:
                bad[(k, canon[k.lower()])].append(i)
        if mine:
            capped.append(i)
    if caps:
        keys = sorted(caps, key=lambda k: (-caps[k], k))
        what = ", ".join("%s → %s ×%d" % (k, std_key(k), caps[k]) for k in keys[:8]) + (" …" if len(keys) > 8 else "")
        out.append(finding("warning", "attr", M("ключи атрибутов с большой буквы у %d объектов: %s — по стандарту ключ пишется "
                                                "с маленькой буквы (кроме Bbox), модель нужно обновить",
                                                "chei de atribute cu majusculă la %d obiecte: %s — după standard cheia se scrie "
                                                "cu literă mică (în afară de Bbox), modelul trebuie actualizat",
                                                "attribute keys starting with a capital on %d objects: %s — the standard writes "
                                                "a key with a small letter (Bbox aside), the model is to be updated",
                                                len(capped), what), bodies=capped))
    for (k, std), idx in sorted(bad.items()):
        out.append(finding("warning", "attr", M("атрибут «%s» записан как «%s» у %d объектов (%s) — модель нужно привести к «%s»",
                                                "atributul «%s» este scris «%s» la %d obiecte (%s) — modelul trebuie adus la «%s»",
                                                "the %s attribute is written \"%s\" on %d objects (%s) — the model is to use \"%s\"",
                                                std, k, len(idx), _some(_obj_label(objs[i]) for i in idx), std), bodies=idx))
    # a panel (category Panel) on a fittings layer: the layer is the panel's material
    lost = [i for i, o in enumerate(objs) if o.get("type") != "Mesh" and is_panel_attr(o) and HW_LAYER.search(o.get("layer") or "")]
    if lost:
        out.append(finding("warning", "attr", M("панели на слое фурнитуры «%s»: %d (%s) — слой панели должен быть её материалом, "
                                                "иначе её не найти в спецификации; модель нужно исправить",
                                                "panouri pe stratul de feronerie „%s”: %d (%s) — stratul panoului trebuie să fie materialul lui, "
                                                "altfel nu se găsește în specificație; modelul trebuie corectat",
                                                "panels on the fittings layer \"%s\": %d (%s) — a panel's layer is its material, "
                                                "or the cut list cannot match it; the model is to be fixed",
                                                objs[lost[0]].get("layer"), len(lost), _some((objs[i].get("user", {}).get("id") or "?") for i in lost)),
                           bodies=lost))
    hw = [i for i, o in enumerate(objs) if is_hardware(o) and "bbox" in o]
    quoted = [i for i in hw if str(objs[i].get("user", {}).get("code") or "").strip() !=
              _unquote(objs[i].get("user", {}).get("code"))]
    if quoted:
        out.append(finding("warning", "attr", M("код фурнитуры в кавычках у %d элементов (%s) — кавычки в значении code лишние, "
                                                "модель нужно обновить",
                                                "codul feroneriei între ghilimele la %d elemente (%s) — ghilimelele din valoarea code "
                                                "sunt de prisos, modelul trebuie actualizat",
                                                "the fitting's code in quotes on %d fittings (%s) — the quotes in the code value "
                                                "do not belong, the model is to be updated",
                                                len(quoted), _some(str(objs[i]["user"].get("code")).strip() for i in quoted)),
                           bodies=quoted))
    nocode = [i for i in hw if not str(objs[i].get("user", {}).get("code") or "").strip()]
    if nocode:
        out.append(finding("warning", "attr", M("у %d из %d элементов фурнитуры нет атрибута code (%s) — в списке фурнитуры они идут "
                                                "по objectName или id, модель нужно обновить",
                                                "%d din %d elemente de feronerie nu au atributul code (%s) — în lista de feronerie apar "
                                                "după objectName sau id, modelul trebuie actualizat",
                                                "%d of %d fittings have no code attribute (%s) — the hardware list names them by "
                                                "objectName or id, the model is to be updated",
                                                len(nocode), len(hw), _some(_hw_label(objs[i]) for i in nocode)), bodies=nocode))
    for p in parts:
        unq = sorted({n.strip() for n in re.findall(r'(?:^|[,;])\s*([^",;:\s][^",;:]*?)\s*:\s*\d+',
                                                    objs[p["i"]].get("user", {}).get("hardware") or "")})
        if unq:
            out.append(finding("warning", "attr", M("%s: в атрибуте hardware имя без кавычек (%s) — модель нужно обновить: \"имя\":количество",
                                                    "%s: în atributul hardware un nume fără ghilimele (%s) — modelul trebuie actualizat: \"nume\":cantitate",
                                                    "%s: a name without quotes in the hardware attribute (%s) — the model is to be updated: \"name\":count",
                                                    label(p), ", ".join(unq)), bodies=[p["i"]]))
    return out


def check_fasteners(parts, data):
    """A panel's fasteners against its bores: as many Rastex as Ø15 housings,
    as many confirmats as Ø4.5-5 bores in the edge, as many dowels as Ø8
    bores in the edge outside the Rastex housings that open onto another
    part, as many glides as bores in the edge that open onto none -- also
    when the panel has such bores and its `Hardware` says nothing of them, so
    they would be missing from the hardware list."""
    out = []
    objs = data.get("objects", [])
    if not any("Hardware" in objs[p["i"]].get("user", {}) for p in parts):
        # no panel has the attribute: the model is to be updated -- one warning, not one a bore kind a panel
        bored = [p for p in parts if any(h["kind"] == kind and any(abs(2 * h["r"] - d) < 0.15 for d in dias or (GLIDE_DIA,))
                                         and h["L"] >= MARK_DEPTH for _rx, kind, dias, _o in FASTENER_BORES for h in p["holes"])]
        if bored:
            out.append(finding("warning", "fastener", M("в модели нет атрибута hardware ни у одной детали, а под крепёж сверлят %d — "
                                                        "крепёж не попадёт в список фурнитуры, модель нужно обновить",
                                                        "modelul nu are atributul hardware la nicio piesă, iar pentru feronerie se găuresc %d — "
                                                        "feroneria nu va intra în listă, modelul trebuie actualizat",
                                                        "no part of the model has the hardware attribute, but %d are bored for fasteners — "
                                                        "they will be missing from the hardware list, the model is to be updated", len(bored)),
                               bodies=[p["i"] for p in bored]))
        return out
    for p in parts:
        u = objs[p["i"]].get("user", {})
        have = fasteners_of(u)
        for rx, kind, dias, opens in FASTENER_BORES:
            listed = {n: q for n, q in have.items() if rx.search(n)}
            dias = dias or _name_dias(listed)
            bores = sum(1 for h in p["holes"] if h["kind"] == kind and any(abs(2 * h["r"] - d) < 0.15 for d in dias)
                        and h["L"] >= MARK_DEPTH
                        and not (opens and _into_housing(h, p))
                        and (opens is None or _opens_onto_part(h, p, parts) == (opens == "part")))
            if sum(listed.values()) == bores:
                continue
            what = ", ".join("%s ×%d" % kv for kv in sorted(listed.items())) or None
            hole = (M("Ø%g в пласть", "Ø%g în față", "Ø%g into the face", dias[0]) if kind == "V" else
                    M("Ø%g в торец", "Ø%g în cant", "Ø%g into the edge", dias[0]))
            if what is None:
                msg = M("%s: %d отв. %s, а в атрибуте hardware крепежа для них нет — в список фурнитуры он не попадёт",
                        "%s: %d găuri %s, iar atributul hardware nu are feronerie pentru ele — nu va intra în lista de feronerie",
                        "%s: %d bores %s, but its hardware attribute names no fastener for them — it will be missing from the hardware list",
                        label(p), bores, hole)
            else:
                msg = M("%s: в hardware %s, а отверстий %s — %d",
                        "%s: în hardware %s, iar găuri %s — %d",
                        "%s: hardware says %s, bores %s — %d",
                        label(p), what, hole, bores)
            out.append(finding("warning", "fastener", msg, bodies=[p["i"]]))
    return out


# Drawer runners: one a drawer side. A runner is a fitting whose category or
# name says so; a side is a drawer body (OpenType = sertar) named as one.
RUNNER = re.compile(r"glisier|ghidaj|направляющ|runner|slide|tandem|movento|legrabox", re.I)
DRAWER_SIDE = re.compile(r"lateral|боков|\bside\b", re.I)


def check_runners(parts, data):
    """Every drawer side has a runner on it: a runner fitting whose box,
    2 mm wider, meets the side's. When the model has drawer sides and not
    one runner, that is one warning for them all, not one a side."""
    hw = hardware(data)
    runners = [h for h in hw if RUNNER.search(h["category"] or "") or RUNNER.search(h["name"] or "")]
    sides = [p for p in parts if (p["open"] or "").strip().lower() == "sertar"
             and DRAWER_SIDE.search((p["id"] or "") + " " + (p["name"] or ""))]
    if sides and not runners:
        return [finding("warning", "runner", M("в модели нет ни одной направляющей (glisiere), а боковин ящиков %d — "
                                               "направляющие не попадут в список фурнитуры",
                                               "modelul nu are nicio glisieră, iar laterale de sertar sunt %d — "
                                               "glisierele nu vor intra în lista de feronerie",
                                               "the model has no runner (glisiere) at all, but %d drawer sides — "
                                               "the runners will be missing from the hardware list", len(sides)),
                        bodies=[p["i"] for p in sides])]
    out, used = [], set()
    for p in sides:
        lo, hi = p["bb"][:3], p["bb"][3:]
        on = [k for k, h in enumerate(runners)
              if all(h["bb"][0][a] - 2 <= hi[a] and h["bb"][1][a] + 2 >= lo[a] for a in range(3))]
        used.update(on)
        if not on:
            out.append(finding("warning", "runner", M("%s — боковина ящика без направляющей в модели",
                                                      "%s — lateral de sertar fără glisieră în model",
                                                      "%s — a drawer side with no runner in the model", label(p)),
                               bodies=[p["i"]]))
    if len(runners) != len(sides):
        out.append(finding("warning", "runner", M("направляющих в модели %d, боковин ящиков %d",
                                                  "glisiere în model %d, laterale de sertar %d",
                                                  "%d runners in the model, %d drawer sides",
                                                  len(runners), len(sides))))
    return out


def signature(p):
    c = collections.Counter()
    for h in p["holes"]:
        c[(h["kind"], round(2 * h["r"], 1), "сквозное" if h["thru"] else round(h["L"], 1))] += 1
    return c


def finding(level, code, msg, part=None, file=None, bodies=()):
    return {"level": level, "check": "model", "code": code, "part": part, "file": file, "msg": msg,
            "_bodies": list(bodies)}


def label(p):
    return M("%s (%s)", "%s (%s)", "%s (%s)", p["id"] or M("без id", "fără id", "no id"), p["layer"])


# ---------------------------------------------------------------------------
# MPR bores
# ---------------------------------------------------------------------------

def _mpr_blocks(path):
    """[(macro name, {param: value})] of one program."""
    with open(path, "rb") as fh:
        txt = fh.read().decode("cp1252", errors="replace").replace("\r", "")
    cur, params, blocks = None, {}, []
    for line in txt.split("\n"):
        m = re.match(r"^<(\d+) \\([^\\]+)\\", line)
        if m:
            if cur:
                blocks.append((cur, params))
            cur, params = m.group(2), {}
            continue
        m = re.match(r'^([A-Z_]+)="(.*)"\s*$', line)
        if m and cur:
            params[m.group(1)] = m.group(2)
    if cur:
        blocks.append((cur, params))
    return blocks


def _pocket(q, di):
    """A <112 Tasche> pocket: ("round", X, Y, diameter, depth, through) when it
    is a circle -- LA and BR no bigger than 2 RD, a cut-out the model holds as
    a cylinder, the same as a bore -- else ("rect", X, Y, LA, BR, RD, depth)."""
    x, y, la, br = float(q["XA"]), float(q["YA"]), float(q.get("LA") or 0), float(q.get("BR") or 0)
    rd, ti = float(q.get("RD") or 0), float(q["TI"])
    if rd > 0 and la <= 2 * rd + 0.01 and br <= 2 * rd + 0.01:
        return ("round", x, y, 2 * rd, ti, di is not None and ti >= di - 0.05)
    return ("rect", x, y, la, br, rd, ti)


def mpr_pockets(path):
    """The program's pockets, see _pocket()."""
    di, out = None, []
    for name, q in _mpr_blocks(path):
        try:
            if name == "WerkStck":
                di = float(q["DI"])
            elif name == "Tasche":
                out.append(_pocket(q, di))
        except (KeyError, ValueError):
            pass
    return out


def mpr_signature(files):
    """The bores of the programs, as signature() counts a body's: round
    pockets (<112 Tasche>, a circle) count as vertical bores of their size."""
    c = collections.Counter()
    for f in files:
        for k in mpr_pockets(f):
            if k[0] == "round":
                c[("V", round(k[3], 1), "сквозное" if k[5] else round(k[4], 1))] += 1
        for name, q in _mpr_blocks(f):
            try:
                if name == "BohrVert":
                    thru = q.get("BM") in ("LSL", "SSS")
                    c[("V", round(float(q["DU"]), 1), "сквозное" if thru else round(float(q["TI"]), 1))] += 1
                elif name == "BohrHoriz":
                    c[("H", round(float(q["DU"]), 1), round(float(q["TI"]), 1))] += 1
            except (KeyError, ValueError):
                pass
    return c


def fmt_sig(k):
    kind, d, depth = k
    where = M("в пласть", "în față", "into the face") if kind == "V" else M("в торец", "în cant", "into the edge")
    deep = M("сквозное", "străpunsă", "through") if depth == "сквозное" else \
        M("глубина %g", "adâncime %g", "depth %g", depth)
    return M("Ø%g %s, %s", "Ø%g %s, %s", "Ø%g %s, %s", d, where, deep)


# ---------------------------------------------------------------------------
# edge banding, read the way gh_brep2mpr reads BAND / BANDTYPE
# ---------------------------------------------------------------------------
#
# Banding is four 0/1 characters, one per side of the panel's own plane,
# clockwise from the bottom: bottom (-Y), left (-X), top (+Y), right (+X).
# The plane's Y axis is the grain, so left and right are the two edges along
# the grain -- L-1 / L-2 of the cut list -- and bottom and top the two across
# it -- W-1 / W-2. Which of a pair is L-1 depends on how the first program
# lies, so a pair is compared as a pair. BandType is one material code per
# side, in the same order; it is read only where Banding has a 1.
#
# The sides themselves need the plane. The model carries it only when the
# Bbox (or a Plane) attribute is a box written out as JSON, like GhostCells;
# "Rhino.Geometry.Box" -- the type name alone -- says nothing. Without it the
# banded faces are found through the programs: the model's bores are laid on
# each program's bores to see how the program lies in the world, and its
# banding marks are carried back onto the body.

BAND_SIDES = ("bottom", "left", "top", "right")
FACE_RU = {(0, -1): M("слева", "stânga", "left"), (0, 1): M("справа", "dreapta", "right"),
           (1, -1): M("спереди", "față", "front"), (1, 1): M("сзади", "spate", "back"),
           (2, -1): M("снизу", "jos", "bottom"), (2, 1): M("сверху", "sus", "top")}
REG_TOL = 0.5       # mm: a model bore and a program bore are one within this
BAND_OFF = 0.3      # mm: the banding strip is drawn this far off its face


def band_code(value):
    """Banding -> (0/1, 0/1, 0/1, 0/1), () when there is none, None when it is not four 0s and 1s."""
    s = str(value).strip() if value is not None else ""
    if not s:
        return ()
    if re.fullmatch(r"[01]{4}", s):
        return tuple(int(c) for c in s)
    return None


def band_types(value):
    s = str(value).strip() if value is not None else ""
    return tuple(s) if len(s) == 4 and not any(c.isspace() for c in s) else None


def _unit(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


def body_plane(u):
    """The panel's own plane from its attributes -> (x axis, y axis), or None."""
    for key in ("Plane", "Bbox", "BBox"):
        v = u.get(key)
        if not v or not str(v).lstrip().startswith(("{", "[")):
            continue
        try:
            d = json.loads(v)
        except ValueError:
            continue
        if isinstance(d, list) and d:
            d = d[0]
        if isinstance(d, dict):
            xa, ya = d.get("xAxis") or d.get("XAxis"), d.get("yAxis") or d.get("YAxis")
            if isinstance(xa, list) and isinstance(ya, list) and len(xa) == 3 and len(ya) == 3:
                return _unit(xa), _unit(ya), _box_extent(d, _unit(xa), _unit(ya))
    return None


def _box_extent(d, xa, ya):
    """A Bbox written as {origin, xAxis, yAxis, x, y, z} -> its world box
    [lo..., hi...], or None when the intervals are not there."""
    try:
        o = [float(v) for v in d["origin"]]
        iv = [[float(v) for v in d[k]] for k in ("x", "y", "z")]
    except (KeyError, TypeError, ValueError):
        return None
    za = _cross(xa, ya)
    cs = [[o[k] + xa[k] * a + ya[k] * b + za[k] * c for k in range(3)]
          for a in iv[0] for b in iv[1] for c in iv[2]]
    return [min(c[k] for c in cs) for k in range(3)] + [max(c[k] for c in cs) for k in range(3)]


def check_plane(p):
    """The Bbox against the body itself -> (plane still usable, finding or None).
    Off in place only (a copy whose attribute was not updated): its axes are
    still taken. Another size: it is some other panel's, and is dropped."""
    if not p["plane"] or p["plane"][2] is None:
        return True, None
    box, bb = p["plane"][2], p["bb"]
    size_off = max(abs((box[k + 3] - box[k]) - (bb[k + 3] - bb[k])) for k in range(3))
    if size_off > 0.6:
        return False, finding("warning", "attr", M(
            "Bbox тела %s другого размера (%s), чем само тело (%s) — плоскость детали не взята, стороны кромки определены по программе",
            "Bbox-ul corpului %s are altă mărime (%s) decât corpul (%s) — planul piesei nu e folosit, laturile cantului se iau din program",
            "the Bbox of body %s is another size (%s) than the body (%s) — the part's plane is not used, the banded sides come from the program",
            label(p), "×".join("%g" % round(box[k + 3] - box[k], 1) for k in range(3)),
            "×".join("%g" % round(bb[k + 3] - bb[k], 1) for k in range(3))),
                              bodies=[p["i"]])
    shift = max(abs(box[k] - bb[k]) for k in range(3))
    if shift > 0.6:
        return True, ("shift", round(shift, 1))
    return True, None


def shifted_planes(parts, shifts):
    """One finding per name for the Bboxes that sit off their bodies."""
    out = []
    groups = collections.defaultdict(list)
    for p in parts:
        if p["i"] in shifts:
            groups[(p["id"], p["layer"])].append(p)
    for (pid, layer), ps in groups.items():
        total = sum(1 for p in parts if p["id"] == pid and p["layer"] == layer)
        mm = sorted({shifts[p["i"]] for p in ps})
        out.append(finding("warning", "attr", M(
            "Bbox %s «%s» смещён от тела на %s мм — похоже, скопирован с другой детали и не обновлён; оси плоскости взяты, они совпадают",
            "Bbox-ul %s „%s” e decalat față de corp cu %s mm — pare copiat de la altă piesă și neactualizat; axele planului sunt folosite, ele corespund",
            "the Bbox %s \"%s\" is %s mm off the body — it looks copied from another part and not updated; the plane's axes are used, they agree",
            M("у тела", "al corpului", "of the body") if total == 1 else
            M("у %d из %d тел", "a %d din %d corpuri", "of %d of %d bodies", len(ps), total), pid,
            "–".join("%g" % x for x in (mm[0], mm[-1])) if len(mm) > 1 else "%g" % mm[0]),
                           bodies=[p["i"] for p in ps]))
    return out


def _face_of(v):
    """A direction -> the bounding box face it points at, (axis, ±1), or None if it is not square."""
    k = max(range(3), key=lambda a: abs(v[a]))
    return (k, 1 if v[k] > 0 else -1) if abs(v[k]) >= math.cos(math.radians(1.0)) else None


def plane_faces(p):
    """{side: face} from the body's own plane, or None."""
    if not p["plane"]:
        return None
    xa, ya = p["plane"][:2]
    out = {}
    for side, v in (("bottom", [-c for c in ya]), ("left", [-c for c in xa]), ("top", ya), ("right", xa)):
        f = _face_of(v)
        if f is None or f[0] == p["tax"]:
            return None
        out[side] = f
    return out


def grain_axis(p, line):
    """The world axis the grain runs along: the plane's Y, else the in-plane
    side that is the cut list's Lungime, else the long side; None if square."""
    pf = plane_faces(p)
    if pf:
        return pf["top"][0]
    a, b = [k for k in range(3) if k != p["tax"]]
    if line is not None:
        L, W = CB._num(line["L"]), CB._num(line["W"])
        if L is not None and W is not None and abs(L - W) > 0.6:
            for g, c in ((a, b), (b, a)):
                if abs(p["dims"][g] - L) < 0.6 and abs(p["dims"][c] - W) < 0.6:
                    return g
    if abs(p["dims"][a] - p["dims"][b]) < 0.6:
        return None
    return a if p["dims"][a] > p["dims"][b] else b


def _program(path):
    """(LA, BR, bores [(kind, X, Y, D)], banding marks [side])."""
    la = br = None
    bores = []
    for name, q in _mpr_blocks(path):
        try:
            if name == "WerkStck":
                la, br = float(q["LA"]), float(q["BR"])
            elif name in ("BohrVert", "BohrHoriz"):
                bores.append(("V" if name == "BohrVert" else "H", float(q["XA"]), float(q["YA"]),
                              float(q["DU"])))
        except (KeyError, ValueError):
            pass
    bores += [("V", k[1], k[2], k[3]) for k in mpr_pockets(path) if k[0] == "round"]
    try:
        _la, _br, marks, _pr = CB.read_marks(path)
    except (OSError, KeyError, ValueError):
        marks = []
    return la, br, bores, [m["side"] for m in marks]


def _entries(p, top):
    """Where the body's bores enter: [(kind, point, diameter)]; vertical ones
    only from the face `top` (axis, ±1) or right through."""
    lo, hi = p["bb"][:3], p["bb"][3:]
    t = p["tax"]
    out = []
    for h in p["holes"]:
        if h["L"] < 0.2:
            continue
        for end in (h["p0"], h["p1"]):
            if h["kind"] == "V":
                face = hi[t] if top[1] > 0 else lo[t]
                if abs(end[t] - face) < 0.05 or h["thru"]:
                    out.append(("V", end, 2 * h["r"]))
                    break
            elif any(abs(end[a] - lo[a]) < 0.05 or abs(end[a] - hi[a]) < 0.05
                     for a in range(3) if a != t):
                out.append(("H", end, 2 * h["r"]))
                break
    return out


def program_pose(p, path):
    """How the program lies on the body, found by laying the body's bores on
    the program's -> ([(ax, sx, ay, sy)] the best fits, the program), or
    ([], program) when its bores do not say. The program's X runs along world
    axis ax (sx = +1 from the low end), Y along ay; its top face -- the one the
    tools work -- is X × Y."""
    prog = _program(path)
    la, br, bores, marks = prog
    if la is None or not bores:
        return [], prog
    lo, hi = p["bb"][:3], p["bb"][3:]
    inplane = [k for k in range(3) if k != p["tax"]]
    best, score = [], 0
    for ax in inplane:
        ay = inplane[1] if ax == inplane[0] else inplane[0]
        if abs(p["dims"][ax] - la) > 0.6 or abs(p["dims"][ay] - br) > 0.6:
            continue
        for sx in (1, -1):
            for sy in (1, -1):
                ex = [0, 0, 0]
                ex[ax] = sx
                ey = [0, 0, 0]
                ey[ay] = sy
                nz = _cross(ex, ey)
                top = (p["tax"], 1 if nz[p["tax"]] > 0 else -1)
                pts = []
                for kind, e, d in _entries(p, top):
                    x = e[ax] - lo[ax] if sx > 0 else hi[ax] - e[ax]
                    y = e[ay] - lo[ay] if sy > 0 else hi[ay] - e[ay]
                    pts.append((kind, x, y, d))
                n = sum(1 for b in bores if any(
                    k == b[0] and abs(x - b[1]) < REG_TOL and abs(y - b[2]) < REG_TOL and abs(d - b[3]) < 0.2
                    for k, x, y, d in pts))
                if n > score:
                    best, score = [], n
                if n == score and n:
                    best.append((ax, sx, ay, sy))
    if not best or score < max(1, math.ceil(0.6 * len(bores))):
        return [], prog
    return best, prog


def _top(p, pose):
    ax, sx, ay, sy = pose
    ex = [0, 0, 0]
    ex[ax] = sx
    ey = [0, 0, 0]
    ey[ay] = sy
    nz = _cross(ex, ey)
    return (p["tax"], 1 if nz[p["tax"]] > 0 else -1)


def program_faces(p, path):
    """The faces of the body that the program marks as banded -> set of
    (axis, ±1), or None when the program does not say how it lies (no bores,
    no fit, or a tie that moves the marks)."""
    best, (la, br, bores, marks) = program_pose(p, path)
    if not best:
        return None
    sets = set()
    for ax, sx, ay, sy in best:
        side = {"lower": (ay, -sy), "upper": (ay, sy), "left": (ax, -sx), "right": (ax, sx)}
        sets.add(frozenset(side[m] for m in marks))
    return set(next(iter(sets))) if len(sets) == 1 else None


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def band_faces(p, line, files):
    """The body's banded faces for the 3D view -> [(face, sure)].

    From the plane when the model has it; else pair by pair -- the two faces
    across the grain axis for L, the two along it for W -- and where a pair
    has only one of its two banded, the program says which, or both are
    returned as not sure."""
    code = band_code(p["band"])
    if not code:
        return []
    pf = plane_faces(p)
    if pf:
        return [(pf[s], True) for s, c in zip(BAND_SIDES, code) if c]
    marked = None
    for f in files:
        got = program_faces(p, f)
        if got is not None:
            marked = got if marked is None else marked | got
    g = grain_axis(p, line)
    inplane = [k for k in range(3) if k != p["tax"]]
    if g is None:
        if marked is not None:
            return [(f, True) for f in sorted(marked)]
        if sum(code) in (0, 4):
            return [((a, s), True) for a in inplane for s in (-1, 1)] if sum(code) else []
        return [((a, s), False) for a in inplane for s in (-1, 1)]
    c = inplane[1] if g == inplane[0] else inplane[0]
    out = []
    for axis, k in ((c, code[1] + code[3]), (g, code[0] + code[2])):
        pair = [(axis, -1), (axis, 1)]
        if k == 2:
            out += [(f, True) for f in pair]
        elif k == 1:
            hit = [f for f in pair if marked is not None and f in marked]
            out += [(hit[0], True)] if len(hit) == 1 else [(f, False) for f in pair]
    return out


def face_quad(p, face):
    """The four corners of one face of the body's box, just off it, in mm."""
    lo, hi = p["bb"][:3], p["bb"][3:]
    a, s = face
    u, v = [k for k in range(3) if k != a]
    out = []
    for cu, cv in ((lo[u], lo[v]), (hi[u], lo[v]), (hi[u], hi[v]), (lo[u], hi[v])):
        q = [0.0, 0.0, 0.0]
        q[a] = hi[a] + BAND_OFF if s > 0 else lo[a] - BAND_OFF
        q[u], q[v] = cu, cv
        out.append([round(x, 2) for x in q])
    return out


# Banding goes only on open edges. An edge is closed when other bodies cover
# its whole face: each of them touches the face (within CLOSE_TOL) or sinks
# past it, and reaches at least CLOSE_MIN beyond it. A face covered only in
# part is open. Bodies are taken as their bounding boxes.
#
# Panels are checked inside their own module: a body of another module never
# closes an edge, so an edge that lies against the next module is not checked.
# The module is "mod-N" in the ID or ObjectName (as the assembly scheme reads
# it); a body without one (a facade, a drawer part) may be in any module.

CLOSE_TOL = 0.6     # mm: a gap this small still closes the face
CLOSE_MIN = 1.0     # mm: the closing body reaches at least this far past the face

_MOD = re.compile(r"(?:^|[^a-z0-9])mod[-_ ]?(\d+)", re.I)


def module_of(p):
    """The module number from "mod-N" in the ID or ObjectName, or None."""
    m = _MOD.search(p.get("id") or "") or _MOD.search(p.get("name") or "")
    return int(m.group(1)) if m else None


def same_module(p, q):
    a, b = module_of(p), module_of(q)
    return a is None or b is None or a == b


def face_cover(p, face, parts):
    """The bodies of p's module that close this face of p, or [] when any of
    it is open."""
    a, s = face
    lo, hi = p["bb"][:3], p["bb"][3:]
    c = hi[a] if s > 0 else lo[a]
    u, v = [k for k in range(3) if k != a]
    rect = (lo[u] + CLOSE_TOL, lo[v] + CLOSE_TOL, hi[u] - CLOSE_TOL, hi[v] - CLOSE_TOL)
    if rect[0] >= rect[2] or rect[1] >= rect[3]:
        return []
    covers = []
    for q in parts:
        if q is p or not same_module(p, q):
            continue
        qlo, qhi = q["bb"][:3], q["bb"][3:]
        if s > 0 and not (qlo[a] <= c + CLOSE_TOL and qhi[a] >= c + CLOSE_MIN):
            continue
        if s < 0 and not (qhi[a] >= c - CLOSE_TOL and qlo[a] <= c - CLOSE_MIN):
            continue
        r = (max(rect[0], qlo[u] - CLOSE_TOL), max(rect[1], qlo[v] - CLOSE_TOL),
             min(rect[2], qhi[u] + CLOSE_TOL), min(rect[3], qhi[v] + CLOSE_TOL))
        if r[0] < r[2] and r[1] < r[3]:
            covers.append((q, r))
    if not covers:
        return []
    xs = sorted({rect[0], rect[2]} | {r[0] for _, r in covers} | {r[2] for _, r in covers})
    ys = sorted({rect[1], rect[3]} | {r[1] for _, r in covers} | {r[3] for _, r in covers})
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            mx, my = (x0 + x1) / 2, (y0 + y1) / 2
            if not any(r[0] <= mx <= r[2] and r[1] <= my <= r[3] for _, r in covers):
                return []
    return [q for q, _ in covers]


def check_closed_bands(parts, assigned, lines, programs):
    """Banding on a face that other bodies close all over -> warning. Of a
    pair the program could not settle ("one of two"), only when both are closed."""
    nr_of = {p["i"]: nr for nr, ps in assigned.items() for p in ps}
    line_of = {l["nr"]: l for l in lines}
    groups = collections.OrderedDict()
    for p in parts:
        nr = nr_of.get(p["i"])
        try:
            faces = band_faces(p, line_of.get(nr), programs.get(nr, []) if nr else [])
        except (OSError, ValueError, KeyError, IndexError):
            continue
        sure = [f for f, ok in faces if ok]
        unsure = [f for f, ok in faces if not ok]
        closed = {}
        for f in sure:
            by = face_cover(p, f, parts)
            if by:
                closed[f] = by
        for axis in {f[0] for f in unsure}:
            pair = [f for f in unsure if f[0] == axis]
            got = {f: face_cover(p, f, parts) for f in pair}
            if len(pair) == 2 and all(got.values()):
                closed.update(got)
        if not closed:
            continue
        key = (nr or p["id"], tuple(sorted(closed)))
        g = groups.setdefault(key, {"p": p, "nr": nr, "faces": sorted(closed), "bodies": [],
                                    "by": collections.OrderedDict()})
        g["bodies"].append(p["i"])
        for f in g["faces"]:
            for q in closed[f]:
                g["by"].setdefault(str(label(q)), label(q))
    out = []
    for g in groups.values():
        faces = join(", ", [FACE_RU[f] for f in g["faces"]])
        out.append(finding("warning", "bandclosed", M(
            "кромка %s на закрытом ребре (%s) — ребро целиком прилегает к %s; кромка нужна только на открытых рёбрах",
            "cant la %s pe o muchie închisă (%s) — muchia se lipește în întregime de %s; cantul trebuie doar pe muchiile deschise",
            "banding on %s on a closed edge (%s) — the whole edge lies against %s; banding belongs on open edges only",
            cat(label(g["p"]), same(" ×%d" % len(g["bodies"])) if len(g["bodies"]) > 1 else same("")),
            faces, join(", ", list(g["by"].values())[:3])),
                           part=g["nr"], bodies=g["bodies"]))
    return out


def check_bands(lines, assigned, programs):
    """Model Banding / BandType against the cut list's L-1, L-2, W-1, W-2."""
    out = []
    code_mats = collections.defaultdict(lambda: collections.defaultdict(set))
    for l in lines:
        nr = l["nr"]
        ps = assigned.get(nr, [])
        has = {e: bool(l["edges"][e]) for e in CB.EDGES}
        want_l, want_w = has["L-1"] + has["L-2"], has["W-1"] + has["W-2"]
        seen = set()
        for p in ps:
            code = band_code(p["band"])
            if code is None:
                key = ("bad", p["band"])
                if key not in seen:
                    seen.add(key)
                    out.append(finding("error", "band", M(
                        "код кромки «%s» в модели — не 4 цифры 0/1 (низ, лево, верх, право плоскости детали)",
                        "codul de cant „%s” din model nu are 4 cifre 0/1 (jos, stânga, sus, dreapta planului piesei)",
                        "the banding code \"%s\" in the model is not 4 digits 0/1 (bottom, left, top, right of the part's plane)",
                        p["band"]),
                                       nr, l["file"], bodies=[p["i"]]))
                continue
            if code == ():
                continue
            g = grain_axis(p, l)
            got_l, got_w = code[1] + code[3], code[0] + code[2]
            if g is None:       # square: which pair is which is not known
                bad = got_l + got_w != want_l + want_w
                what = M("кромок %d, в спецификации %d", "canturi %d, în detaliere %d", "%d banded edges, the cut list %d",
                         got_l + got_w, want_l + want_w)
            else:
                bad = (got_l, got_w) != (want_l, want_w)
                what = M("вдоль волокна %d, поперёк %d; в спецификации L-1/L-2 — %d, W-1/W-2 — %d",
                         "de-a lungul fibrei %d, transversal %d; în detaliere L-1/L-2 — %d, W-1/W-2 — %d",
                         "%d along the grain, %d across; the cut list L-1/L-2 — %d, W-1/W-2 — %d",
                         got_l, got_w, want_l, want_w)
            if bad and ("pair", code) not in seen:
                seen.add(("pair", code))
                out.append(finding("error", "band", M("кромка в модели (код %s): %s", "cantul în model (codul %s): %s",
                                                      "banding in the model (code %s): %s", "".join(map(str, code)), what),
                                   nr, l["file"], bodies=[p["i"]]))
            pf = plane_faces(p)
            if pf and g is not None and line_grain_mismatch(p, l, g) and ("grain",) not in seen:
                seen.add(("grain",))
                out.append(finding("warning", "band", M(
                    "волокно по плоскости детали в модели идёт вдоль %g мм, а Lungime в спецификации %s",
                    "fibra după planul piesei din model merge de-a lungul a %g mm, iar Lungime în detaliere e %s",
                    "the grain by the part's plane in the model runs along %g mm, the cut list's Lungime is %s",
                    round(p["dims"][g], 1), l["L"]),
                                   nr, l["file"], bodies=[p["i"]]))
            if pf:
                mine = {pf[s] for s, c in zip(BAND_SIDES, code) if c}
                for f in programs.get(nr, []):
                    got = program_faces(p, f)
                    if got is not None and got != mine and ("faces", f) not in seen:
                        seen.add(("faces", f))
                        out.append(finding("error", "band", M("кромка в модели %s, а метки программы — %s",
                                                              "cantul în model: %s, iar marcajele programului: %s",
                                                              "banding in the model: %s, the program's marks: %s",
                                                              faces_text(mine), faces_text(got)), nr, f, bodies=[p["i"]]))
            # the material codes, pair by pair, where a pair has one code only
            types = band_types(p["btype"])
            if any(code) and types is None and p["btype"] not in (None, ""):
                if ("type",) not in seen:
                    seen.add(("type",))
                    out.append(finding("warning", "band", M("bandType «%s» в модели — не 4 кода, по одному на сторону",
                                                            "bandType „%s” din model nu are 4 coduri, câte unul pe latură",
                                                            "bandType \"%s\" in the model is not 4 codes, one per side",
                                                            p["btype"]), nr, l["file"], bodies=[p["i"]]))
                continue
            if types is None or g is None:
                continue
            for sides, edges in (((1, 3), ("L-1", "L-2")), ((0, 2), ("W-1", "W-2"))):
                codes = {types[k] for k in sides if code[k]}
                mats = {CB.edge_name(l["edges"][e]) for e in edges if l["edges"][e]}
                if len(codes) == 1 and mats:
                    for m in mats:
                        code_mats[next(iter(codes))][m].add(nr)
    for c, mats in sorted(code_mats.items()):
        if len(mats) > 1:
            out.append(finding("warning", "band", M(
                "код материала кромки «%s» (BandType) в модели — в спецификации это разные кромки: %s",
                "codul materialului de cant „%s” (BandType) din model — în detaliere sunt canturi diferite: %s",
                "the banding material code \"%s\" (BandType) in the model — the cut list has different bandings for it: %s",
                c, "; ".join("%s (%s)" % (m, ", ".join(sorted(n, key=CB.sort_nr))) for m, n in sorted(mats.items())))))
    return out


def line_grain_mismatch(p, line, g):
    L = CB._num(line["L"])
    return L is not None and abs(p["dims"][g] - L) > 0.6


def faces_text(faces):
    return join(", ", [FACE_RU[f] for f in sorted(faces)]) if faces else M("нет", "niciuna", "none")


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# grooves: a thin panel sunk into another
# ---------------------------------------------------------------------------
#
# A thin panel (a back, a drawer bottom) whose box runs into another body by
# its full thickness, no deeper than GROOVE, is taken as standing in a groove.
# Two things are checked:
#   * the model: the other body is empty where the thin one is -- points
#     through the shared box are tested against its mesh (a ray, odd hits =
#     inside). Material there means the panels collide: there is no groove.
#   * the programs: the host's program saws a groove there -- the shared box,
#     carried into the program the way its bores lay it (program_pose), has to
#     lie in a <109 \Nuten\ > from the face the program works: across its
#     width NB (on the line, or to either side of it -- gh_brep2mpr centres a
#     blade-wide groove on its line and puts a wider one to the right of it),
#     along XA..XE, and no deeper than TI.

GROOVE_TOL = 0.3    # mm


def _ray_hits(mesh, o, d):
    """How many triangles of the mesh the ray o + t·d, t > 0, crosses."""
    v, f = mesh["v"], mesh["f"]
    n = 0
    for k in range(0, len(f) - 2, 3):
        a, b, c = f[k] * 3, f[k + 1] * 3, f[k + 2] * 3
        e1 = (v[b] - v[a], v[b + 1] - v[a + 1], v[b + 2] - v[a + 2])
        e2 = (v[c] - v[a], v[c + 1] - v[a + 1], v[c + 2] - v[a + 2])
        h = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
        det = e1[0] * h[0] + e1[1] * h[1] + e1[2] * h[2]
        if abs(det) < 1e-12:
            continue
        inv = 1.0 / det
        sv = (o[0] - v[a], o[1] - v[a + 1], o[2] - v[a + 2])
        u = (sv[0] * h[0] + sv[1] * h[1] + sv[2] * h[2]) * inv
        if u < 0 or u > 1:
            continue
        q = (sv[1] * e1[2] - sv[2] * e1[1], sv[2] * e1[0] - sv[0] * e1[2], sv[0] * e1[1] - sv[1] * e1[0])
        w = (d[0] * q[0] + d[1] * q[1] + d[2] * q[2]) * inv
        if w < 0 or u + w > 1:
            continue
        if (e2[0] * q[0] + e2[1] * q[1] + e2[2] * q[2]) * inv > 1e-9:
            n += 1
    return n


def inside(mesh, pt):
    """Is the point inside the closed mesh? Two skew rays must agree."""
    a = _ray_hits(mesh, pt, (0.5773, 0.5774, 0.5775)) % 2
    b = _ray_hits(mesh, pt, (-0.6123, 0.3536, -0.7071)) % 2
    return bool(a and b)


def _samples(box):
    """Points through the box, kept GROOVE_TOL off its sides."""
    out = []
    for i in (0.15, 0.5, 0.85):
        for j in (0.15, 0.5, 0.85):
            for k in (0.15, 0.5, 0.85):
                f = (i, j, k)
                out.append([box[a] + GROOVE_TOL + f[a] * max(0.0, box[a + 3] - box[a] - 2 * GROOVE_TOL)
                            for a in range(3)])
    return out


def groove_in_model(host, box):
    """True: the host is empty all through the box; False: it has material
    there; None: no closed mesh to tell."""
    m = host.get("mesh")
    if not m or not m.get("f") or not host["solid"]:
        return None
    return not any(inside(m, q) for q in _samples(box))


def _grooves(path):
    out = []
    for name, q in _mpr_blocks(path):
        if name != "Nuten":
            continue
        try:
            out.append({k: float(q[k]) for k in ("XA", "YA", "XE", "YE", "NB", "TI")})
        except (KeyError, ValueError):
            pass
    return out


def _in_groove(g, x0, x1, y0, y1, depth):
    """The footprint [x0, x1] × [y0, y1], depth deep, lies in groove g."""
    if depth > g["TI"] + GROOVE_TOL:
        return False
    t = GROOVE_TOL
    if abs(g["YA"] - g["YE"]) < 0.01:           # along X
        lo_, hi_ = sorted((g["XA"], g["XE"]))
        if x0 < lo_ - t or x1 > hi_ + t:
            return False
        c, a, b = g["YA"], y0, y1
        right = -1 if g["XE"] >= g["XA"] else 1
    elif abs(g["XA"] - g["XE"]) < 0.01:         # along Y
        lo_, hi_ = sorted((g["YA"], g["YE"]))
        if y0 < lo_ - t or y1 > hi_ + t:
            return False
        c, a, b = g["XA"], x0, x1
        right = 1 if g["YE"] >= g["YA"] else -1
    else:
        return False
    w = g["NB"]
    for s0, s1 in ((c - w / 2, c + w / 2), (c, c + right * w), (c, c - right * w)):
        s0, s1 = min(s0, s1), max(s0, s1)
        if a >= s0 - t and b <= s1 + t:
            return True
    return False


def groove_in_program(host, box, path):
    """True: one of the program's grooves holds the box; False: none does;
    None: the program's bores do not say how it lies on the body."""
    poses, _prog = program_pose(host, path)
    if not poses:
        return None
    grooves = _grooves(path)
    lo, hi = host["bb"][:3], host["bb"][3:]
    t = host["tax"]
    hits = []
    for pose in poses:
        ax, sx, ay, sy = pose
        top = _top(host, pose)
        face = hi[t] if top[1] > 0 else lo[t]
        if abs((box[t + 3] if top[1] > 0 else box[t]) - face) > GROOVE_TOL:
            hits.append(False)          # the box does not open on the face the program works
            continue
        depth = box[t + 3] - box[t]
        x0, x1 = sorted(((box[ax] - lo[ax]), (box[ax + 3] - lo[ax])) if sx > 0
                        else ((hi[ax] - box[ax + 3]), (hi[ax] - box[ax])))
        y0, y1 = sorted(((box[ay] - lo[ay]), (box[ay + 3] - lo[ay])) if sy > 0
                        else ((hi[ay] - box[ay + 3]), (hi[ay] - box[ay])))
        hits.append(any(_in_groove(g, x0, x1, y0, y1, depth) for g in grooves))
    # The bores fit every pose in `poses` equally well -- a piece drilled the
    # same both ways round -- so the groove is what tells which way it goes:
    # if it lies in the program's groove in any of them, that is the way.
    return any(hits)


def check_grooves(grooves, assigned, programs):
    """Each thin panel standing in another: a groove in the model and in the
    host's program."""
    nr_of = {p["i"]: nr for nr, ps in assigned.items() for p in ps}
    out, seen = [], set()
    for g in grooves:
        thin, host, box, depth = g["thin"], g["host"], g["box"], g["depth"]
        what = M("%s заходит в %s на %g мм", "%s intră în %s cu %g mm", "%s goes into %s by %g mm",
                 label(thin), label(host), round(depth, 1))
        nr = nr_of.get(host["i"])
        if g["model"] is False:
            out.append(finding("error", "groove", cat(what, M(", но паза в модели там нет — тела пересекаются",
                                                             ", dar în model acolo nu e canal — corpurile se intersectează",
                                                             ", but the model has no groove there — the bodies overlap")),
                               nr, bodies=[thin["i"], host["i"]]))
            continue
        files = programs.get(nr, []) if nr else []
        res = [groove_in_program(host, box, f) for f in files]
        has = M(" — паз в модели есть", " — canalul există în model", " — the model has the groove") if g["model"] else ""
        if not files:
            msg, lv = cat(what, has, M(", а программы у %s нет", ", dar %s nu are program", ", but %s has no program", nr) if nr
                          else M(", тело не найдено в спецификации", ", corpul nu e în detaliere", ", the body is not in the cut list")), "warning"
        elif any(r is True for r in res):
            continue                    # the model's groove is in the program: all is well
        elif all(r is None for r in res):
            msg, lv = cat(what, has, M(", но по отверстиям программы не понять, как она лежит — паз в ней не проверен",
                                       ", dar după găurile programului nu se știe cum stă piesa — canalul din program nu e verificat",
                                       ", but the program's bores do not tell how it lies — its groove is not checked")), "info"
        else:
            msg, lv = cat(what, has, M(", а в программе паза там нет (<109 Nuten>)",
                                       ", dar programul nu are canal acolo (<109 Nuten>)",
                                       ", but the program has no groove there (<109 Nuten>)")), "error"
        key = (nr, thin["id"], msg)
        if key not in seen:
            seen.add(key)
            out.append(finding(lv, "groove", msg, nr, files[0] if files else None,
                               bodies=[thin["i"], host["i"]]))
    return out


def check_self(parts, grooves=None):
    out = []
    for p in parts:
        if not p["solid"]:
            out.append(finding("error", "solid", M("тело %s не замкнуто", "corpul %s nu e închis", "body %s is not closed",
                                                   label(p)), bodies=[p["i"]]))
        if not p["id"]:
            out.append(finding("warning", "attr", M("у тела на слое «%s» размером %s нет id",
                                                    "corpul de pe stratul „%s” de %s nu are id",
                                                    "the body on layer \"%s\", %s, has no id",
                                                    p["layer"], "×".join("%g" % x for x in p["size"]))))
    by_layer = collections.defaultdict(set)
    for p in parts:
        by_layer[p["layer"]].add(round(p["t"], 1))
    for layer, ts in by_layer.items():
        if len(ts) > 1:
            out.append(finding("warning", "thick", M("у материала «%s» разные толщины: %s мм",
                                                     "materialul „%s” are grosimi diferite: %s mm",
                                                     "material \"%s\" has different thicknesses: %s mm",
                                                     layer, ", ".join("%g" % t for t in sorted(ts)))))
    # One ID on several bodies is not reported: the copy number restarts in
    # every module ("fațada-0" in each), and neither the ID nor ObjectName
    # ("fațada") says which module a body is in. Nothing here leans on an ID
    # being unique -- bodies are matched by name, layer, size and bores, and
    # findings point at bodies.
    for a in parts:
        for b in parts:
            if b["i"] <= a["i"]:
                continue
            ov = [min(a["bb"][k + 3], b["bb"][k + 3]) - max(a["bb"][k], b["bb"][k]) for k in range(3)]
            if not all(o > 0.05 for o in ov):
                continue
            thin = min((a, b), key=lambda p: p["t"])
            depth = sorted(ov)[1] if abs(min(ov) - thin["t"]) < 0.05 else min(ov)
            if thin["t"] <= THIN and abs(min(ov) - thin["t"]) < 0.05 and depth <= GROOVE:
                host = a if thin is b else b
                box = [max(a["bb"][k], b["bb"][k]) for k in range(3)] + \
                      [min(a["bb"][k + 3], b["bb"][k + 3]) for k in range(3)]
                if grooves is not None:
                    grooves.append({"thin": thin, "host": host, "box": box, "depth": depth,
                                    "model": groove_in_model(host, box)})
            else:
                out.append(finding("warning", "overlap", M("%s и %s пересекаются: %s мм", "%s și %s se intersectează: %s mm",
                                                           "%s and %s overlap: %s mm",
                                                           label(a), label(b), " × ".join("%g" % round(o, 1) for o in ov)),
                                   bodies=[a["i"], b["i"]]))
    out += check_mates(parts)
    return out


def _on_surface(p, pt, tol):
    bb = p["bb"]
    return all(bb[k] - tol <= pt[k] <= bb[k + 3] + tol for k in range(3)) and \
        any(abs(pt[k] - bb[k]) < tol or abs(pt[k] - bb[k + 3]) < tol for k in range(3))


def _axis_dist(h1, h2):
    d = _sub(h1["base"], h2["base"])
    return _len(_sub(d, _mul(h1["axis"], _dot(d, h1["axis"]))))


CONFIRMAT = (4.5, 5.0)   # mm: a confirmat's bore in the edge of the part it holds


def _mate(h, b):
    """The bore of b nearest h's axis among those parallel to it: (distance, bore) or (None, None)."""
    best, mate = None, None
    for h2 in b["holes"]:
        if abs(abs(_dot(h["axis"], h2["axis"])) - 1) > 1e-3:
            continue
        d = _axis_dist(h, h2)
        if best is None or d < best:
            best, mate = d, h2
    return best, mate


def check_mates(parts):
    """Every bore that opens onto a face another part touches has a coaxial
    bore in that part. A confirmat's through bore (Ø7 in the side) is mated
    at one end only: once one end meets the confirmat's Ø4.5-5 bore in the
    edge of the part it holds, the other end is the head's side, and what
    lies against it there -- the side of the next module, often with its own
    confirmat a little off -- is not asked for a mate."""
    out, seen = [], set()
    for a in parts:
        for h in a["holes"]:
            if h["L"] < MARK_DEPTH:
                continue
            ends = []                   # (end, [(part, distance, bore)]) for the ends that open onto a part
            for end in (h["p0"], h["p1"]):
                if not _on_surface(a, end, 0.05):
                    continue
                ends.append((end, [(b,) + _mate(h, b) for b in parts
                                   if b is not a and _on_surface(b, end, 0.1)]))
            if h["thru"] and any(d is not None and d <= COAX and any(abs(2 * m["r"] - c) < 0.15 for c in CONFIRMAT)
                                 for _e, bs in ends for _b, d, m in bs):
                continue                # a confirmat's through bore, held at its other end
            for end, bs in ends:
                for b, best, mate in bs:
                    what = M("Ø%g глубиной %g в %s выходит на %s", "Ø%g adâncime %g în %s iese pe %s",
                             "Ø%g, %g deep, in %s opens onto %s", 2 * h["r"], round(h["L"], 2), label(a), label(b))
                    if best is None or best > NEAR:
                        if any(abs(2 * h["r"] - d) < 0.1 for d in NO_MATE):
                            continue        # a Rastex housing: its bolt goes into the other part's edge
                        msg, lv = cat(what, M(", а там нет ответного отверстия", ", iar acolo nu e gaura pereche",
                                              ", which has no mating bore there")), "warning"
                    elif best > COAX:
                        msg, lv = cat(what, M(", ответное отверстие смещено на %.2f мм", ", gaura pereche e decalată cu %.2f mm",
                                              ", the mating bore is %.2f mm off", best)), "error"
                    else:
                        continue
                    key = (a["id"], b["id"], msg)
                    if key not in seen:
                        seen.add(key)
                        out.append(finding(lv, "mate", msg, bodies=[a["i"]]))
    return out


def check_against(parts, lines, programs):
    """Model <-> cut list <-> MPR. Returns findings, and {nr: [parts]}."""
    out = []
    used = set()
    assigned = {}
    groups = collections.defaultdict(list)
    for l in lines:
        size = sorted([CB._num(l["L"]) or 0, CB._num(l["W"]) or 0])
        groups[(l["material"], norm_name(l["name"]), tuple(size))].append(l)
    for key, ls in groups.items():
        mat, name, size = key
        cand = [p for p in parts if p["layer"] == mat and same_panel(p, name)
                and [round(x, 1) for x in p["size"]] == [round(x, 1) for x in size]]
        want = sum(int(CB._num(l["qty"]) or 0) for l in ls)
        if len(ls) == 1:
            assigned[ls[0]["nr"]] = cand
        else:
            # lines that look alike: hand out bodies by their programs' bores
            pool = list(cand)
            for l in ls:
                sm = mpr_signature(programs.get(l["nr"], []))
                mine = [p for p in pool if signature(p) == sm]
                take = mine[:int(CB._num(l["qty"]) or 0)]
                assigned[l["nr"]] = take
                pool = [p for p in pool if p not in take]
            for l in ls:
                need = int(CB._num(l["qty"]) or 0) - len(assigned[l["nr"]])
                if need > 0 and pool:
                    assigned[l["nr"]] += pool[:need]
                    pool = pool[need:]
        for p in cand:
            used.add(p["i"])
        if len(cand) != want:
            nrs = ", ".join(l["nr"] for l in ls)
            if not cand:
                out.append(finding("error", "match", M("в модели нет тел «%s» %s на слое «%s»",
                                                       "modelul nu are corpuri „%s” %s pe stratul „%s”",
                                                       "the model has no bodies \"%s\" %s on layer \"%s\"",
                                                       ls[0]["name"], "×".join("%g" % x for x in size), mat),
                                   ls[0]["nr"], ls[0]["file"]))
            else:
                out.append(finding("error", "qty", M("в модели %d тел, в спецификации %d шт. (%s)",
                                                     "în model %d corpuri, în detaliere %d buc. (%s)",
                                                     "%d bodies in the model, %d pcs in the cut list (%s)",
                                                     len(cand), want, nrs), ls[0]["nr"], ls[0]["file"]))
    for p in parts:
        if p["i"] not in used:
            out.append(finding("error", "match", M("тело %s %s×%g не найдено в спецификации",
                                                   "corpul %s %s×%g nu e în detaliere",
                                                   "body %s %s×%g is not in the cut list",
                                                   label(p), "×".join("%g" % round(x, 1) for x in p["size"]), round(p["t"], 1)),
                bodies=[p["i"]]))

    for l in lines:
        nr = l["nr"]
        ps = assigned.get(nr, [])
        if not ps:
            continue
        n_edges = sum(1 for e in CB.EDGES if l["edges"][e])
        if n_edges and min(p["t"] for p in ps) <= THIN:
            out.append(finding("warning", "band", M("кромка на детали толщиной %g мм (%s) — проверить, нужна ли она",
                                                    "cant pe o piesă de %g mm (%s) — verificați dacă e nevoie de el",
                                                    "banding on a %g mm part (%s) — check it is wanted",
                                                    round(min(p["t"] for p in ps), 1), l["material"]),
                               nr, l["file"]))
        sigs = {}
        for p in ps:
            sigs.setdefault(tuple(sorted(signature(p).items(), key=str)), []).append(p)
        if len(sigs) > 1:
            out.append(finding("warning", "holes", M("тела одной позиции отличаются отверстиями (%d вариантов)",
                                                     "corpurile aceleiași poziții diferă prin găuri (%d variante)",
                                                     "the bodies of one line differ in their bores (%d sets)",
                                                     len(sigs)), nr, l["file"]))
        sg = signature(ps[0])
        files = programs.get(nr, [])
        if sg and not files:
            out.append(finding("error", "noprog", M("в модели %d отверстий, а программы нет",
                                                    "în model %d găuri, dar programul lipsește",
                                                    "%d bores in the model, but no program",
                                                    sum(sg.values())), nr, l["file"]))
            continue
        if not files:
            continue
        for f in files:
            for k in mpr_pockets(f):
                if k[0] == "rect":     # the model's pockets are not read yet: said, not compared
                    out.append(finding("info", "pocket", M("выборка %g×%g R%g глубиной %g в (%g; %g) — с моделью не сверяется",
                                                           "degroșare %g×%g R%g adâncime %g în (%g; %g) — nu se compară cu modelul",
                                                           "pocket %g×%g R%g, %g deep, at (%g; %g) — not compared with the model",
                                                           k[3], k[4], k[5], k[6], k[1], k[2]), nr, f))
        sm = mpr_signature(files)
        if not sg and sm:
            out.append(finding("error", "holes", M("в модели отверстий нет, а в программе %d",
                                                   "în model nu sunt găuri, iar în program %d",
                                                   "no bores in the model, %d in the program",
                                                   sum(sm.values())), nr, files[0]))
            continue
        for k in sorted(set(sg) | set(sm), key=str):
            if sg.get(k, 0) != sm.get(k, 0):
                out.append(finding("error", "holes", M("%s: в модели %d, в программе %d", "%s: în model %d, în program %d",
                                                       "%s: %d in the model, %d in the program",
                                                       fmt_sig(k), sg.get(k, 0), sm.get(k, 0)), nr, files[0]))
    return out, assigned


def collect(order, data=None, banding=None):
    """{status, model, findings, parts_by_nr}. status: ok | not_checked."""
    models = find_model(order)
    if not models and data is None:
        return {"status": "absent", "reason": M("в папке заказа нет 3D-модели", "dosarul comenzii nu are model 3D",
                                        "the order folder has no 3D model"), "findings": [],
                "model": None, "assigned": {}}
    model = models[0] if models else None
    out = []
    if len(models) > 1:
        out.append(finding("warning", "read", M("моделей несколько, проверяется %s",
                                                "sunt mai multe modele, se verifică %s",
                                                "there are several models, checking %s",
                                                os.path.basename(model)), None, model))
    if data is None:
        data, why = dump_model(model)
        if data is None:
            return {"status": "not_checked", "reason": why, "findings": out, "model": model,
                    "assigned": {}}
    attrs_any_case(data)
    parts, f0 = bodies(data)
    out += f0
    for f in out:
        f["file"] = f["file"] or model
    if not parts:
        out.append(finding("error", "read", M("в модели не найдено ни одного тела", "modelul nu are niciun corp",
                                              "no bodies found in the model"), None, model))
        return {"status": "ok", "findings": out, "model": model, "assigned": {}, "bodies": 0}
    banding = banding or CB.collect(order)
    progs = {nr: v for nr, v in banding["programs"].items()}
    grooves = []
    mine = check_self(parts, grooves) + check_attributes(parts, data) + check_format(parts, data) + check_fasteners(parts, data) + check_runners(parts, data)
    for f in mine:
        f["file"] = model
    out += mine
    f2, assigned = check_against(parts, banding["lines"], progs)
    for f in f2:
        f["file"] = f["file"] or model
    out += f2
    f3 = check_bands(banding["lines"], assigned, progs) + check_grooves(grooves, assigned, progs) + \
        check_closed_bands(parts, assigned, banding["lines"], progs)
    for f in f3:
        f["file"] = f["file"] or model
    out += f3
    nr_of = {p["i"]: nr for nr, ps in assigned.items() for p in ps}
    line_of = {l["nr"]: l for l in banding["lines"]}
    for f in out:
        b = f.get("_bodies", [])
        if f["part"] is None and b and b[0] in nr_of:
            f["part"] = nr_of[b[0]]
    glb, approx = None, None
    if model:
        try:
            glb = glb_path(model)
            approx = write_glb(data, glb)
        except (OSError, ValueError, KeyError):
            glb = None
    return {"status": "ok", "findings": out, "model": model, "bodies": len(parts),
            "reader": data.get("reader") or "rhino",
            "assigned": {nr: len(v) for nr, v in assigned.items()},
            "glb": glb, "glb_approx": approx,
            "body_list": [body_entry(p, nr_of.get(p["i"]), line_of, progs) for p in parts],
            "hardware": hardware(data), "fasteners": fasteners(data)}


def body_entry(p, nr, line_of, progs):
    """One body for the 3D view: its index, ID, layer, cut-list line, banding
    code and the banded faces as quads in mm (sure: false -- one of two)."""
    try:
        faces = band_faces(p, line_of.get(nr), progs.get(nr, []) if nr else [])
    except (OSError, ValueError, KeyError, IndexError):
        faces = []
    return {"i": p["i"], "id": p["id"], "layer": p["layer"], "nr": nr, "open": p.get("open"),
            "band": p["band"] if p["band"] else None, "plane": bool(plane_faces(p)),
            "bands": [{"q": face_quad(p, f), "sure": s, "face": FACE_RU[f]} for f, s in faces]}


# ---------------------------------------------------------------------------
# GLB for the 3D view
# ---------------------------------------------------------------------------

def glb_path(model):
    return cache_path(model)[:-5] + ".glb"


def _box_mesh(lo, hi):
    """A plain box from a bounding box: for a dump made without meshes."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    v = [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0,
         x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    # every face gets its own four corners, so its outline is an open edge
    vv, ff = [], []
    for q in quads:
        b = len(vv) // 3
        for k in q:
            vv += v[3 * k:3 * k + 3]
        ff += [b, b + 1, b + 2, b, b + 2, b + 3]
    return {"v": vv, "f": ff}


def write_glb(data, dst):
    """One glTF node per object that has a bounding box, named "body-<i>"
    with extras {"i": i}, i the object's index in the dump. Rhino's Z-up
    millimetres become glTF's Y-up metres. Returns True when any body had to
    be drawn as its bounding box (no mesh in the dump)."""
    import struct
    approx = False
    bin_parts, views, accessors, meshes, nodes = [], [], [], [], []
    offset = 0

    def add_view(blob, target):
        nonlocal offset
        pad = (-len(blob)) % 4
        views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(blob), "target": target})
        bin_parts.append(blob + b"\x00" * pad)
        offset += len(blob) + pad
        return len(views) - 1

    for i, o in enumerate(data.get("objects", [])):
        if "bbox" not in o:
            continue
        m = o.get("mesh")
        if not m or not m.get("f"):
            m = _box_mesh(*o["bbox"])
            approx = True
        v = m["v"]
        pos = []
        for k in range(0, len(v), 3):
            pos += [v[k] / 1000.0, v[k + 2] / 1000.0, -v[k + 1] / 1000.0]
        xs, ys, zs = pos[0::3], pos[1::3], pos[2::3]
        pv = add_view(struct.pack("<%df" % len(pos), *pos), 34962)
        iv = add_view(struct.pack("<%dI" % len(m["f"]), *m["f"]), 34963)
        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pos) // 3, "type": "VEC3",
                          "min": [min(xs), min(ys), min(zs)], "max": [max(xs), max(ys), max(zs)]})
        accessors.append({"bufferView": iv, "componentType": 5125, "count": len(m["f"]), "type": "SCALAR"})
        meshes.append({"name": o.get("user", {}).get("ID") or "body-%d" % i,
                       "primitives": [{"attributes": {"POSITION": len(accessors) - 2},
                                       "indices": len(accessors) - 1}]})
        ex = {"i": i, "id": o.get("user", {}).get("ID"), "layer": o.get("layer")}
        if is_hardware(o):
            ex["hw"] = True
        nodes.append({"name": "body-%d" % i, "mesh": len(meshes) - 1, "extras": ex})
    binary = b"".join(bin_parts)
    gltf = {"asset": {"version": "2.0", "generator": "CNC-fitting check_model.py"},
            "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}], "nodes": nodes,
            "meshes": meshes, "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(binary)}]}
    js = json.dumps(gltf, ensure_ascii=False).encode("utf-8")
    js += b" " * ((-len(js)) % 4)
    total = 12 + 8 + len(js) + 8 + len(binary)
    out = (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
           + struct.pack("<II", len(binary), 0x004E4942) + binary)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    tmp = dst + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(out)
    os.replace(tmp, dst)
    return approx


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Check an order's 3D model.")
    ap.add_argument("order")
    ap.add_argument("--json", help="a rhino_dump.py JSON to use instead of asking Rhino")
    a = ap.parse_args(argv)
    data = None
    if a.json:
        with open(a.json, encoding="utf-8") as fh:
            data = json.load(fh)
    r = collect(a.order, data)
    if r["status"] != "ok":
        print("модель не проверена: %s" % r["reason"])
        return 2
    for f in r["findings"]:
        print("%-7s %-5s %s" % (f["level"], f["part"] or "", f["msg"]))
    print("\nтел: %d, находок: %d" % (r["bodies"], len(r["findings"])))
    return 1 if any(f["level"] == "error" for f in r["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
r"""
gh_panels2table.py -- Grasshopper Script component: panels with no fitting ->
cut list lines, the same as gh_brep2mpr.py's TABLE.

Paste the whole file into a Rhino 8 Script component set to **Python 3**.
It is self-contained; nothing else needs to be on the module path.

Some panels of a model are not drilled at all -- they go straight from the
saw to the edge bander. They still belong in the cut list, so this component
takes them in exactly as gh_brep2mpr.py takes the drilled ones and gives out
cut list lines in the same format, numbered on from where gh_brep2mpr.py
stopped. Merge the two TABLEs (brep2mpr's first, header included) and the
list reads as one.

No MPR is written and the geometry is not looked into: only the panel's
bounding box, its plane, its material, its name and its banding are read.

Component setup
---------------
    input   B      Brep     access = Tree   one part per branch
    input   ID     str      access = Tree   piece ID, optional
    input   QTY    int      access = Tree   how many of this piece, optional
    input   MAT    str      access = List   material per part, optional
    input   PNAME  str      access = List   panel name per part, optional
    input   BAND   str      access = List   edge banding per part, optional
    input   PLN    Plane    access = List   each part's own plane: its Y axis
                                            is the grain, and BAND is read
                                            against it
    input   BANDTYPE str    access = List   banding material code per side,
                                            per part, optional
    input   BAND_MAP str    access = List   what each code stands for,
                                            "ABS 22/1=1", optional
    input   FILE   str      access = Item   the input file's name or path,
                                            OrderNumber-ModelPrefix-fitting,
                                            optional: the IDs' suffix
    input   LAST   str      access = Item   the last ID gh_brep2mpr.py gave
                                            out -- 12, or 12MM -- the
                                            numbering goes on from the next
    input   HEADER bool     access = Item   put the header line first,
                                            optional, off by default
    output  TABLE  -                        cut list lines, one per piece
    output  INFO   -                        one report per piece
    output  MAP    -                        which input pieces each ID
                                            covers, one branch per ID
    output  NEXT   -                        the last ID given out here, to
                                            chain another component

Every input but B and LAST means what it means on gh_brep2mpr.py -- wire
both components the same way. The rules are the same too:

    - parts lie flat in the world XY plane, thickness along Z, sizes in mm;
      the long side is the length (LONG_X), and a part that is not flat is
      reported in INFO
    - Lungime is the dimension along the grain, read off PLN's Y axis; a
      piece laid across the grain has its two sizes swapped
    - BAND (bottom, left, top, right of the plane, clockwise, 1 = banded),
      BANDTYPE and BAND_MAP give L-1, L-2, W-1 and W-2: L-1 the lower edge
      and L-2 the upper one as the piece lies long side to X, face up, W-1
      the left and W-2 the right -- the pairs swapped across the grain
    - Denumire is PNAME; pieces named differently are different pieces
      and never share an ID
    - ID is a number followed by FILE's model suffix, 13MM; an ID wired on
      ID is the piece's own and is left alone

The cut list
------------
    Material;ID;Lungime;Latime;Cantitate;Denumire;L-1;L-2;W-1;W-2
    base;13MM;764;450;2;Shelf;ABS 22/1;;;

With LAST = 12MM (or 12) the first piece here is 13MM, then 14MM, and so on
with no gaps. LAST unwired starts at FIRST_ID with a WARNING, since the IDs
will then clash with gh_brep2mpr.py's. The suffix always comes from FILE, so
wire the same FILE into both components; a suffix on LAST that differs from
FILE's gets a WARNING.

Identical panels
----------------
With nothing to drill, two panels are the same piece when their cut list
lines would be: the same name, the same material, the same Lungime and
Latime and the same thickness (within DUP_TOL), and banded on the same edges
with the same materials. A left and a right side of the same size are two
pieces, each with an ID of its own. Where the holes are is no longer in it,
so a piece turned end for end, or turned over, is the same piece: the
banding is compared with L-1/L-2 and W-1/W-2 each taken as a pair, either
way round. The line keeps the first piece's order. Their quantities are added up under one ID, and
INFO names the copies. MERGE_IDENTICAL = False gives every solid an ID.

A shaped outline is not looked at: the cut list carries the bounding box,
as it does for any panel.

MAP has one branch per ID, in order -- {0} is the first ID given out here --
holding the indices in the flattened B of the solids it covers.
"""

import math
import re

from Grasshopper import DataTree
from Grasshopper.Kernel.Data import GH_Path

# ---------------------------------------------------------------------------
# settings -- keep these as gh_brep2mpr.py has them
# ---------------------------------------------------------------------------

LONG_X = True       # the long side is the length, as it runs along X
FIRST_ID = 1        # the first number when LAST is unwired
MERGE_IDENTICAL = True  # identical pieces share one ID
DUP_TOL = 0.01          # two sizes count as the same within this, mm

TABLE_SEP = ";"
TABLE_HEADER = ("Material", "ID", "Lungime", "Latime", "Cantitate",
                "Denumire", "L-1", "L-2", "W-1", "W-2")

BAND_SIDES = ("bottom", "left", "top", "right")
SIDE_DIR = {"left": (-1.0, 0.0), "top": (0.0, 1.0),
            "right": (1.0, 0.0), "bottom": (0.0, -1.0)}
BAND_ANGLE_TOL = 1.0
GEO_TOL = 1e-4

EDGE_OF = {(-1, 0): "XP", (1, 0): "XM", (0, -1): "YP", (0, 1): "YM"}


# ---------------------------------------------------------------------------
# helpers, as in gh_brep2mpr.py
# ---------------------------------------------------------------------------

def p3(p):
    return (p.X, p.Y, p.Z)


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vmul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vnorm(a):
    n = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    return (0.0, 0.0, 0.0) if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def rot_z90(p):
    """In-plane quarter turn -- keeps the part flat in XY."""
    return (p[1], -p[0], p[2])


def fnum(v, nd=3):
    """A size as the cut list writes it: trimmed, e.g. 9.5 / 18 / 0."""
    try:
        v = round(float(v), nd)
    except (TypeError, ValueError):
        return "0"
    if abs(v) < 10 ** (-nd):
        v = 0.0
    s = ("%.*f" % (nd, v)).rstrip("0").rstrip(".")
    return "0" if s in ("", "-", "-0") else s


def side_list(names):
    names = list(names)
    if len(names) < 2:
        return "".join(names)
    return "%s and %s" % (", ".join(names[:-1]), names[-1])


def band_pattern(value):
    """A BAND item -> (the BAND_SIDES it bands, why it cannot be read)."""
    if value is None:
        return (), None
    text = str(value).strip()
    if not text:
        return (), None
    n = len(BAND_SIDES)
    if len(text) == n and all(c in "01" for c in text):
        return tuple(s for s, c in zip(BAND_SIDES, text) if c == "1"), None
    why = "banding pattern %r is not %d characters of 0 and 1" % (text, n)
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if number or (len(text) < n and all(c in "01" for c in text)):
        why += (" - a pattern that came in as a number has lost its leading "
                "zeros; wire BAND as text")
    return None, why


def band_world_sides(sides, plane):
    """{side: the way it faces in the world}, or (None, why not)."""
    if not sides:
        return {}, None
    if plane is None:
        return None, ("banded on the %s side%s but no plane on PLN to read "
                      "it against" % (side_list(sides),
                                      "" if len(sides) == 1 else "s"))
    try:
        xa, ya, za = (vnorm(p3(plane.XAxis)), vnorm(p3(plane.YAxis)),
                      vnorm(p3(plane.ZAxis)))
    except AttributeError:
        return None, "the item on PLN is not a plane"

    cos_tol = math.cos(math.radians(BAND_ANGLE_TOL))
    if abs(za[2]) < cos_tol:
        return None, ("the plane on PLN does not lie in the panel - its Z "
                      "axis is %s deg off the panel's thickness"
                      % fnum(math.degrees(math.acos(min(1.0, abs(za[2])))), 1))
    out = {}
    for side in sides:
        u, v = SIDE_DIR[side]
        w = vadd(vmul(xa, u), vmul(ya, v))
        hit = [d for d in EDGE_OF if w[0] * d[0] + w[1] * d[1] >= cos_tol]
        if not hit:
            ang = math.degrees(math.atan2(xa[1], xa[0])) % 90.0
            return None, ("the plane on PLN has its X axis %s deg off the "
                          "panel's sides - which side is which is a guess"
                          % fnum(min(ang, 90.0 - ang), 1))
        out[side] = hit[0]
    return out, None


def grain_along(quarter, plane):
    """Whether the grain runs along the piece's long side -> (along, why)."""
    if plane is None:
        return True, "no plane on PLN"
    try:
        ya, za = vnorm(p3(plane.YAxis)), vnorm(p3(plane.ZAxis))
    except AttributeError:
        return True, "the item on PLN is not a plane"
    cos_tol = math.cos(math.radians(BAND_ANGLE_TOL))
    if abs(za[2]) < cos_tol:
        return True, ("the plane on PLN does not lie in the panel - its Z "
                      "axis is %s deg off the panel's thickness"
                      % fnum(math.degrees(math.acos(min(1.0, abs(za[2])))), 1))
    along = abs(ya[1]) if quarter else abs(ya[0])
    across = abs(ya[0]) if quarter else abs(ya[1])
    if along >= cos_tol:
        return True, None
    if across >= cos_tol:
        return False, None
    ang = math.degrees(math.atan2(ya[1], ya[0])) % 90.0
    return True, ("the plane on PLN has its Y axis %s deg off the panel's "
                  "sides" % fnum(min(ang, 90.0 - ang), 1))


def band_map(items):
    """BAND_MAP items -> ({code: material}, [warnings])."""
    out, warnings = {}, []
    for item in items:
        if item is None:
            continue
        for line in str(item).splitlines():
            line = line.strip()
            if not line:
                continue
            name, eq, code = line.rpartition("=")
            name, code = name.strip(), code.strip()
            if not eq or not name or len(code) != 1:
                warnings.append(
                    "WARNING: BAND_MAP item %r left out - it should read "
                    "<material>=<code>, the code one character, as in "
                    "\"ABS 22/1=1\"" % line)
                continue
            if code in out and out[code] != name:
                warnings.append(
                    "WARNING: BAND_MAP gives code %s twice - %s and %s; "
                    "%s is used" % (code, out[code], name, out[code]))
                continue
            out[code] = name
    return out, warnings


def band_types(value):
    """A BANDTYPE item -> (one code per side, why it cannot be read)."""
    if value is None:
        return None, None
    text = str(value).strip()
    if not text:
        return None, None
    n = len(BAND_SIDES)
    if len(text) == n and not any(c.isspace() for c in text):
        return tuple(text), None
    why = "banding type %r is not %d codes, one per side" % (text, n)
    number = isinstance(value, (int, float)) and not isinstance(value, bool)
    if number or len(text) < n:
        why += (" - a type that came in as a number has lost its leading "
                "zeros; wire BANDTYPE as text")
    return None, why


def world_edge(direction, quarter):
    """A world direction -> the edge it is with the piece long side to X,
    face up, as modelled -- gh_brep2mpr.py's B setup, not turned."""
    d = (float(direction[0]), float(direction[1]), 0.0)
    if quarter:
        d = rot_z90(d)
    return EDGE_OF[(int(round(d[0])), int(round(d[1])))]


def table_order(along_grain):
    """The edges behind L-1, L-2, W-1, W-2."""
    return (("YP", "YM", "XP", "XM") if along_grain
            else ("XP", "XM", "YP", "YM"))


def cell(text):
    return " ".join(str(text).replace(TABLE_SEP, " ").split())


def table_row(material, ident, lungime, latime, qty, name, edges):
    return TABLE_SEP.join([cell(material), str(ident), fnum(lungime),
                           fnum(latime), str(qty), cell(name)]
                          + [cell(e) for e in edges])


# ---------------------------------------------------------------------------
# Grasshopper plumbing, as in gh_brep2mpr.py
# ---------------------------------------------------------------------------

def branches_of(tree):
    if tree is None:
        return []
    if hasattr(tree, "Branches") and hasattr(tree, "Paths"):
        return list(zip(list(tree.Paths), [list(b) for b in tree.Branches]))
    if isinstance(tree, (list, tuple)):
        return [(GH_Path(0), list(tree))]
    return [(GH_Path(0), [tree])]


class SideInput(object):
    """ID / QTY looked up by branch first, then by running part number."""

    def __init__(self, tree):
        self.by_path = {}
        self.flat = []
        for path, items in branches_of(tree):
            items = [v for v in items if v is not None]
            self.by_path[str(path)] = items
            self.flat.extend(items)

    def get(self, path, j, n):
        items = self.by_path.get(str(path))
        if items:
            return items[j] if j < len(items) else items[-1]
        if n < len(self.flat):
            return self.flat[n]
        return None


def column(values):
    out = []
    for _path, items in branches_of(values):
        out.extend(items)
    return out


def at(values, n, default):
    if n < len(values) and values[n] is not None:
        return values[n]
    return default


def clean(text):
    out = []
    for ch in str(text).strip():
        out.append(ch if (ch.isalnum() or ch in "-+.") else "_")
    return "".join(out).strip("_") or "part"


def model_prefix(values):
    """FILE -> (the model suffix or "", a line for INFO or None)."""
    given = [str(v).strip() for v in values if v is not None
             and str(v).strip()]
    if not given:
        return "", None
    text = given[0]
    base = text.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1]
    stem, dot, ext = base.rpartition(".")
    if dot and stem and ext.isalnum():
        base = stem
    parts = [p.strip() for p in base.split("-")]
    if len(parts) < 3 or not parts[1]:
        return "", ("WARNING: FILE %s is not OrderNumber-ModelPrefix-fitting "
                    "- the IDs are numbered without a model suffix" % text)
    return clean(parts[1]), None


def last_number(values):
    """LAST -> (its number, its suffix) or (None, why not).

    Takes 12, 12.0, "12" or "12MM" -- the number is the digits it starts
    with, the rest is the suffix, kept only to check it against FILE's.
    """
    given = [v for v in values if v is not None and str(v).strip()]
    if not given:
        return None, None
    value = given[0]
    if isinstance(value, float) and value == int(value):
        value = int(value)
    text = str(value).strip()
    m = re.match(r"^(\d+)(.*)$", text)
    if not m:
        return None, ("WARNING: LAST %r does not start with a number - "
                      "numbering from %d" % (text, FIRST_ID))
    return int(m.group(1)), m.group(2).strip()


def default_id(path, j, count):
    base = str(path).strip("{}").replace(";", "-").strip()
    return "%s-%d" % (base, j) if count > 1 else base


def close(a, b):
    return abs(a - b) <= DUP_TOL


def same_piece(a, b):
    """Two pieces that give the same cut list line, either way round."""
    if a["bad"] or b["bad"]:
        return False
    if a["name"] != b["name"] or a["material"] != b["material"]:
        return False
    if not (close(a["lungime"], b["lungime"])
            and close(a["latime"], b["latime"])
            and close(a["lz"], b["lz"])):
        return False
    return a["edge_key"] == b["edge_key"]


def edge_key(cells, banded):
    """L-1/L-2 and W-1/W-2 as unordered pairs: a turned piece is the same."""
    pairs = []
    for i in (0, 2):
        pair = sorted([(banded[i], cells[i]), (banded[i + 1], cells[i + 1])])
        pairs.append(tuple(pair))
    return tuple(pairs)


# Everything but B is optional.
try:
    ID
except NameError:
    ID = None
try:
    QTY
except NameError:
    QTY = None
try:
    MAT
except NameError:
    MAT = None
try:
    PNAME
except NameError:
    PNAME = None
try:
    BAND
except NameError:
    BAND = None
try:
    PLN
except NameError:
    PLN = None
try:
    BANDTYPE
except NameError:
    BANDTYPE = None
try:
    BAND_MAP
except NameError:
    BAND_MAP = None
try:
    FILE
except NameError:
    FILE = None
try:
    LAST
except NameError:
    LAST = None
try:
    HEADER
except NameError:
    HEADER = None

TABLE = DataTree[object]()
INFO = DataTree[object]()
MAP = DataTree[object]()
NEXT = None

if HEADER:
    TABLE.Add(TABLE_SEP.join(TABLE_HEADER), GH_Path(0))

ids = SideInput(ID)
qtys = SideInput(QTY)
materials = column(MAT)
panel_names = column(PNAME)
patterns = column(BAND)
planes = column(PLN)
band_codes = column(BANDTYPE)
band_mapping, map_warnings = band_map(column(BAND_MAP))
for warning in map_warnings:
    INFO.Add(warning, GH_Path(0))
prefix, prefix_note = model_prefix(column(FILE))
if prefix_note:
    INFO.Add(prefix_note, GH_Path(0))
if band_codes and not band_mapping:
    INFO.Add("WARNING: BANDTYPE is wired but BAND_MAP names no materials - "
             "no banding materials", GH_Path(0))
elif band_mapping and not band_codes:
    INFO.Add("WARNING: BAND_MAP is wired but BANDTYPE is not - no banding "
             "materials", GH_Path(0))

last, last_why = last_number(column(LAST))
if last is None:
    first_number = FIRST_ID
    INFO.Add(last_why or ("WARNING: LAST is not wired - numbering from %d, "
                          "which will clash with gh_brep2mpr.py's IDs"
                          % FIRST_ID), GH_Path(0))
else:
    first_number = last + 1
    if last_why and last_why != prefix:
        INFO.Add("WARNING: LAST %s%s carries the suffix %s but FILE gives %s "
                 "- the IDs here take FILE's" % (last, last_why, last_why,
                                                 prefix or "none"),
                 GH_Path(0))
    INFO.Add("numbering on from %s%s: %d%s, %d%s ..."
             % (last, last_why or "", first_number, prefix,
                first_number + 1, prefix), GH_Path(0))

entries = []
n = 0
position = 0
for path, items in branches_of(B):
    for j, brep in enumerate(items):
        position += 1
        if brep is None:
            continue
        notes = []
        given = ids.get(path, j, n)
        explicit = given is not None
        ident = clean(given) if explicit else default_id(path, j, len(items))
        try:
            qty = max(1, int(round(float(qtys.get(path, j, n)))))
        except Exception:
            qty = 1
        material = str(at(materials, n, "")).strip()
        panel_name = str(at(panel_names, n, "")).strip()
        plane = at(planes, n, None)

        bad = False
        try:
            box = brep.GetBoundingBox(True)
            wx, wy = box.Max.X - box.Min.X, box.Max.Y - box.Min.Y
            lz = box.Max.Z - box.Min.Z
        except Exception as exc:
            INFO.Add("ERROR: input %d is not a solid with a size: %s"
                     % (position - 1, exc), path)
            n += 1
            continue
        quarter = LONG_X and wx < wy - GEO_TOL
        lx, ly = (wy, wx) if quarter else (wx, wy)
        dims = (wx, wy, lz)
        thin = min(range(3), key=lambda i: dims[i])
        if thin != 2 and dims[thin] < 0.6 * sorted(dims)[1]:
            notes.append("WARNING: this part is not lying flat in XY - its "
                         "thinnest direction is %s (%s mm); the sizes below "
                         "are almost certainly wrong"
                         % ("XYZ"[thin], fnum(dims[thin])))

        along_grain, grain_why = grain_along(quarter, plane)
        if grain_why is not None and planes:
            notes.append("WARNING: %s - taken along the grain, the long side "
                         "first" % grain_why)

        # Banding: which edges, as the piece lies long side to X, face up.
        pattern = at(patterns, n, None)
        sides, why = band_pattern(pattern)
        facing = None
        if why is None:
            try:
                facing, why = band_world_sides(sides, plane)
            except Exception as exc:
                why = "banding could not be read: %s" % exc
        edge_mats = {}
        banded_edges = set()
        if why is not None:
            bad = True
            notes.append("WARNING: %s - no banding in the cut list" % why)
        elif facing:
            banded_edges = set(world_edge(d, quarter)
                               for d in facing.values())
            notes.append("banding %s: the %s side%s of the plane"
                         % (str(pattern).strip(), side_list(sides),
                            "" if len(sides) == 1 else "s"))
            if band_codes:
                codes, why = band_types(at(band_codes, n, None))
                if why is not None:
                    bad = True
                    notes.append("WARNING: %s - no banding materials" % why)
                elif codes is None:
                    bad = True
                    notes.append("WARNING: banded, but no banding type on "
                                 "BANDTYPE - no banding materials")
                else:
                    for side, code in zip(BAND_SIDES, codes):
                        if side not in facing:
                            continue
                        mat = band_mapping.get(code)
                        if mat is None:
                            bad = True
                            notes.append(
                                "WARNING: banding type %s gives the %s side "
                                "code %s, which is not on BAND_MAP - no "
                                "material for it" % ("".join(codes), side,
                                                     code))
                            continue
                        edge_mats[world_edge(facing[side], quarter)] = mat

        order = table_order(along_grain)
        cells = [edge_mats.get(e, "") for e in order]
        banded = [e in banded_edges for e in order]
        lungime, latime = (lx, ly) if along_grain else (ly, lx)
        entries.append(dict(
            path=path, ident=ident, explicit=explicit, qty=qty,
            material=material, name=panel_name, lungime=lungime,
            latime=latime, lz=lz, along=along_grain, cells=cells,
            edge_key=edge_key(cells, banded), bad=bad, notes=notes,
            index=position - 1))
        n += 1

if n and not planes:
    INFO.Add("WARNING: PLN is not wired - every piece is taken along the "
             "grain, the long side first", GH_Path(0))
for label, values in (("MAT", materials), ("PNAME", panel_names),
                      ("BAND", patterns), ("PLN", planes),
                      ("BANDTYPE", band_codes)):
    if values and len(values) != n:
        INFO.Add("WARNING: %d part%s but %d value%s on %s - %s takes one "
                 "value per part, in the same order"
                 % (n, "" if n == 1 else "s", len(values),
                    "" if len(values) == 1 else "s", label, label),
                 GH_Path(0))

groups = []
for i, entry in enumerate(entries):
    home = None
    if MERGE_IDENTICAL:
        for g, members in enumerate(groups):
            if same_piece(entries[members[0]], entry):
                home = g
                break
    if home is None:
        groups.append([i])
    else:
        groups[home].append(i)

for g, members in enumerate(groups):
    first = entries[members[0]]
    number = first_number + g
    ident = first["ident"] if first["explicit"] else "%d%s" % (number, prefix)
    qty = sum(entries[i]["qty"] for i in members)
    rows = {}
    for i in members:
        rows[entries[i]["name"]] = rows.get(entries[i]["name"], 0) \
            + entries[i]["qty"]
    for i in members:
        MAP.Add(entries[i]["index"], GH_Path(g))
    for name, row_qty in rows.items():
        TABLE.Add(table_row(first["material"], ident, first["lungime"],
                            first["latime"], row_qty, name, first["cells"]),
                  GH_Path(0))

    lines = ["%s   %s x %s x %s mm   x%s   no fitting"
             % (ident, fnum(first["lungime"]), fnum(first["latime"]),
                fnum(first["lz"]), qty)]
    named = [(nm, q) for nm, q in rows.items()]
    if len(named) == 1 and named[0][0]:
        lines.append("  %s" % named[0][0])
    elif len(named) > 1:
        lines.append("  %d names, a cut list line each: %s"
                     % (len(named), ", ".join("%s x%s" % (nm or "no name", q)
                                              for nm, q in named)))
    if first["material"] or not first["along"]:
        lines.append("  %s%s" % (first["material"] or "no material given",
                                 "" if first["along"] else
                                 " - laid across the grain"))
    copies = [entries[i] for i in members[1:]]
    if copies:
        labels = [c["ident"] if c["explicit"] else "input %s" % c["index"]
                  for c in copies]
        shown = ", ".join(labels[:8]) + (", ..." if len(labels) > 8 else "")
        lines.append("  %d identical piece%s folded in (%s)"
                     % (len(copies), "" if len(copies) == 1 else "s", shown))
    for note in dict.fromkeys(first["notes"]):
        lines.append("  note: %s" % note)
    INFO.Add("\n".join(lines), first["path"])
    for c in copies:
        INFO.Add("%s   identical to %s - its x%s is in that one"
                 % (c["ident"] if c["explicit"] else "input %s" % c["index"],
                    ident, c["qty"]), c["path"])

# Every ID takes a number, an ID of its own on ID included, so NEXT is the
# last number used: wire it into LAST of whatever follows.
NEXT = "%d%s" % (first_number + len(groups) - 1, prefix)

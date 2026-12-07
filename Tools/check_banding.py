#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
check_banding.py -- does the edge banding drawn in the MPR programs agree
with the cut list?

The banding marks (<152 \Grafischer Kommentar\> "Banding lower/upper/left/
right", written by gh_brep2mpr) are not machining, so check_mpr.py skips
them. They still have to say what the cut list says, or the operator bands
the wrong edge. This script reads an order folder

    <order>\Detaliere\*.xlsx     the cut lists, one per material, and the
                                 general one ("detaliere generala")
    <order>\Gaurire\*.mpr        <Nr>_<face|back>_x<qty>_<L>x<W>.mpr

and checks, per part:

  * the general list and the per-material lists hold the same parts, sizes,
    quantities and banding
  * each edge's three cells agree: name, designation, thickness = the number
    after the last "/" in the name (ABS 22/0.5 -> 0.5)
  * every program has a line in the cut list, and its size is that line's
    L x W -- along the grain (LA = Lungime) or across it (LA = Latime)
  * each mark is drawn where its name says and is as long as its edge
  * the marks match L-1, L-2, W-1, W-2 as gh_brep2mpr lays them down, read
    as the first program lies:
        along the grain   L-1 lower, L-2 upper, W-1 left,  W-2 right
        across the grain  L-1 left,  L-2 right, W-1 lower, W-2 upper
    Which of a part's two programs is the first is not in the file name, so
    at least one program has to match exactly, and every other one has to
    match once the piece is turned over or end for end. Marks that match
    only after a turn band the other edge of a pair: a warning.

Lines with banding but no program are listed as not checked -- there is no
mark to compare.

The findings are messages in Russian, for the shop. collect() returns them
as data -- check_order.py and its browser page use that; main() prints them.

Usage:
    python check_banding.py C:\orders\1863-A
    python check_banding.py C:\orders\1863-A --xlsx list.xlsx --mpr C:\out

Standard library only. Exit code 1 when anything is wrong, else 0.
"""

from __future__ import annotations

import argparse
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

from msgs import M, cat, join, same  # noqa: E402

EDGES = ("L-1", "L-2", "W-1", "W-2")
SIDES = ("lower", "upper", "left", "right")
SIDE_RU = {"lower": M("нижняя", "inferior", "lower"), "upper": M("верхняя", "superior", "upper"),
           "left": M("левая", "stâng", "left"), "right": M("правая", "drept", "right")}
ALONG = {"L-1": "lower", "L-2": "upper", "W-1": "left", "W-2": "right"}
ACROSS = {"L-1": "left", "L-2": "right", "W-1": "lower", "W-2": "upper"}
# the piece turned over about its long axis, its short axis, end for end
TURNS = (
    (M("как лежит", "așa cum stă", "as it lies"), {}),
    (M("перевёрнута вокруг X", "întoarsă în jurul lui X", "turned over about X"), {"lower": "upper", "upper": "lower"}),
    (M("перевёрнута вокруг Y", "întoarsă în jurul lui Y", "turned over about Y"), {"left": "right", "right": "left"}),
    (M("развёрнута конец в конец", "rotită cap la cap", "turned end for end"), {"lower": "upper", "upper": "lower",
                                  "left": "right", "right": "left"}),
)
MPR_NAME = re.compile(r"^(?P<nr>\d+[A-Za-z]*)_(?P<side>face|back)_x(?P<qty>\d+)"
                      r"_(?P<l>\d+(?:\.\d+)?)x(?P<w>\d+(?:\.\d+)?)\.mpr$", re.I)
TOL = 0.01

# ---------------------------------------------------------------------------
# xlsx, read with the standard library
# ---------------------------------------------------------------------------

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/package/2006/relationships"}


def _col(ref):
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(ch) - 64
    return n


def read_xlsx(path):
    """{sheet name: {row: {col: value}}}, values as str or float."""
    out = {}
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % NS["m"])))
        rels = {}
        if "xl/_rels/workbook.xml.rels" in names:
            for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels")).findall("p:Relationship", NS):
                t = r.get("Target").lstrip("/")
                rels[r.get("Id")] = t if t.startswith("xl/") else "xl/" + t
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        for i, sh in enumerate(wb.find("m:sheets", NS).findall("m:sheet", NS), 1):
            target = rels.get(sh.get("{%s}id" % NS["r"]), "xl/worksheets/sheet%d.xml" % i)
            rows = {}
            for c in ET.fromstring(z.read(target)).iter("{%s}c" % NS["m"]):
                ref, t = c.get("r"), c.get("t")
                v = c.find("m:v", NS)
                if t == "s" and v is not None:
                    val = shared[int(v.text)]
                elif t == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % NS["m"]))
                elif v is None:
                    continue
                elif t in ("str", "e"):
                    val = v.text or ""
                else:
                    try:
                        val = float(v.text)
                    except (TypeError, ValueError):
                        val = v.text
                if val == "":
                    continue
                row = int(re.search(r"\d+", ref).group())
                rows.setdefault(row, {})[_col(ref)] = val
            out[sh.get("name")] = rows
    return out


def _txt(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return ("%g" % v)
    return str(v).strip()


def _nr(v):
    s = _txt(v)
    return s.upper() if s else ""


def parse_cut_list(path):
    """Every part line of a workbook: blocks of 'Material: ...', a header
    row, then lines until an empty row. Both layouts are read: three cells
    per edge (name, designation, thickness) or one."""
    lines = []
    for sheet, rows in read_xlsx(path).items():
        material = None
        header = None
        for r in sorted(rows):
            cells = rows[r]
            first = _txt(cells.get(1))
            if first.lower().startswith("material"):
                material = first.split(":", 1)[1].strip() if ":" in first else ""
                header = None
                continue
            if first.lower().startswith("nr"):
                header = {}
                for c, v in sorted(cells.items()):
                    name = _txt(v)
                    if name in EDGES:
                        header.setdefault(name, []).append(c)
                    elif name.lower().startswith("lungime"):
                        header["L"] = c
                    elif name.lower().startswith("latime"):
                        header["W"] = c
                    elif name.lower().startswith("cant"):
                        header["qty"] = c
                comment = [c for c, v in cells.items() if _txt(v).upper() == "COMENTARII"]
                prev = rows.get(r - 1, {})
                comment += [c for c, v in prev.items() if _txt(v).upper() == "COMENTARII"]
                header["comment"] = comment[0] if comment else max(cells) + 1
                continue
            if header is None or not first:
                continue
            line = {"file": path, "sheet": sheet, "row": r,
                    "material": material, "nr": _nr(first),
                    "L": cells.get(header.get("L")), "W": cells.get(header.get("W")),
                    "qty": cells.get(header.get("qty")),
                    "name": _txt(cells.get(header["comment"])), "edges": {}}
            for e in EDGES:
                cols = header.get(e, [])
                vals = [_txt(cells.get(c)) for c in cols]
                line["edges"][e] = vals if any(vals) else None
            lines.append(line)
    return lines


def edge_name(cells):
    return cells[0] if cells else None


def _where(line):
    return M("%s, строка %d", "%s, rândul %d", "%s, row %d", os.path.basename(line["file"]), line["row"])


def edge_issues(line):
    """(level, message) for the three cells of each edge."""
    out = []
    for e in EDGES:
        cells = line["edges"][e]
        if not cells or len(cells) < 3:
            continue
        name, desig, thick = cells[0], cells[1], cells[2]
        if not name:
            out.append(("error", M("%s: обозначение/толщина кромки без названия материала",
                                     "%s: denumire/grosime de cant fără numele materialului",
                                     "%s: banding designation/thickness with no material name", e)))
            continue
        if desig and desig != name:
            out.append(("warning", M("%s: обозначение «%s» не совпадает с названием «%s»",
                                     "%s: denumirea „%s” nu corespunde cu numele „%s”",
                                     "%s: designation \"%s\" does not match the name \"%s\"", e, desig, name)))
        m = re.search(r"/\s*([\d.,]+)\s*$", name)
        want = m.group(1).replace(",", ".") if m else None
        try:
            if want and thick and abs(float(thick) - float(want)) > TOL:
                out.append(("error", M("%s: толщина кромки %s, а по названию «%s» — %s",
                                       "%s: grosimea cantului %s, dar după numele „%s” — %s",
                                       "%s: banding thickness %s, but the name \"%s\" says %s", e, thick, name, want)))
        except ValueError:
            out.append(("error", M("%s: толщина кромки «%s» — не число", "%s: grosimea cantului „%s” nu e un număr",
                                   "%s: banding thickness \"%s\" is not a number", e, thick)))
        if want and not thick:
            out.append(("error", M("%s: толщина кромки не заполнена, по названию «%s» — %s",
                                   "%s: grosimea cantului lipsește, după numele „%s” — %s",
                                   "%s: banding thickness is empty, the name \"%s\" says %s", e, name, want)))
    return out


# ---------------------------------------------------------------------------
# MPR banding marks
# ---------------------------------------------------------------------------

def _expr(s):
    """'490+10' -> 500.0; a plain number; None for anything else."""
    s = (s or "").strip()
    if not re.fullmatch(r"-?[\d.]+(\s*[-+]\s*[\d.]+)*", s):
        return None
    total, sign, num = 0.0, 1, ""
    for ch in s.replace(" ", "") + "+":
        if ch in "+-" and num:
            total += sign * float(num)
            sign, num = (1 if ch == "+" else -1), ""
        elif ch == "-" and not num:
            sign = -sign
        else:
            num += ch
    return total


def read_marks(path):
    """(LA, BR, [{side, XA, YA, BR, WI}], problems)."""
    with open(path, "rb") as fh:
        txt = fh.read().decode("cp1252", errors="replace")
    head = dict(re.findall(r"^(_BS[XY])=([-\d.]+)", txt, re.M))
    la = float(head["_BSX"]) if "_BSX" in head else None
    br = float(head["_BSY"]) if "_BSY" in head else None
    marks, cur = [], None
    for line in txt.replace("\r", "").split("\n"):
        m = re.match(r"^<(\d+) \\([^\\]+)\\", line)
        if m:
            cur = {} if m.group(1) == "152" else None
            if cur is not None:
                marks.append(cur)
            continue
        m = re.match(r'^([A-Z_]+)="(.*)"\s*$', line)
        if m and cur is not None:
            cur[m.group(1)] = m.group(2)
    out, problems = [], []
    for p in marks:
        mnm = p.get("MNM", "")
        if not mnm.lower().startswith("banding"):
            continue
        side = mnm.split(None, 1)[1].strip().lower() if " " in mnm else ""
        if side not in SIDES:
            problems.append(M("метка «%s»: неизвестная сторона", "marcajul „%s”: latură necunoscută",
                              "mark \"%s\": unknown side", mnm))
            continue
        out.append({"side": side, "XA": _expr(p.get("XA")), "YA": _expr(p.get("YA")),
                    "BR": _expr(p.get("BR")), "WI": _expr(p.get("WI"))})
    sides = [m["side"] for m in out]
    for s in set(sides):
        if sides.count(s) > 1:
            problems.append(M("%d метки на одной кромке (%s)", "%d marcaje pe același cant (%s)",
                              "%d marks on one edge (%s)", sides.count(s), SIDE_RU[s]))
    if la is not None and br is not None:
        for m in out:
            problems += _mark_geometry(m, la, br)
    return la, br, out, problems


def _mark_geometry(m, la, br):
    """Where gh_brep2mpr draws each mark: 10 mm outside its edge, from the
    corner, BR = twice the edge (the polygon inks the second half)."""
    gap = 10.0
    want = {"lower": (0.0, -gap, 2 * la, 0.0), "upper": (0.0, br + gap, 2 * la, 0.0),
            "left": (-gap, 0.0, 2 * br, 90.0), "right": (la + gap, 0.0, 2 * br, 90.0)}
    xa, ya, ln, wi = want[m["side"]]
    got = (m["XA"], m["YA"], m["BR"], m["WI"] or 0.0)
    out = []
    for key, w, g in (("XA", xa, got[0]), ("YA", ya, got[1]), ("WI", wi, got[3])):
        if g is None or abs(g - w) > 0.5:
            out.append(M("метка (%s кромка): %s=%s, ожидалось %g", "marcaj (cant %s): %s=%s, se aștepta %g",
                         "mark (%s edge): %s=%s, expected %g", SIDE_RU[m["side"]], key, g, w))
    if got[2] is None or abs(got[2] - ln) > 0.5:
        out.append(M("метка (%s кромка) длиной %s мм, а кромка %g мм", "marcaj (cant %s) lung de %s mm, iar cantul %g mm",
                     "mark (%s edge) %s mm long, the edge is %g mm", SIDE_RU[m["side"]],
                     "?" if got[2] is None else "%g" % (got[2] / 2), ln / 2))
    return out


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------

def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _key(line):
    return (line["nr"], _num(line["L"]), _num(line["W"]), _num(line["qty"]),
            tuple(edge_name(line["edges"][e]) for e in EDGES))


def finding(level, code, msg, part=None, file=None):
    return {"level": level, "check": "banding", "code": code, "part": part,
            "file": file, "msg": msg}


def compare_lists(general, per_material):
    """The general list against the per-material lists."""
    out = []
    g = {l["nr"]: l for l in general}
    p = {l["nr"]: l for l in per_material}
    for nr in sorted(set(g) | set(p), key=sort_nr):
        if nr not in g:
            out.append(finding("error", "list", M("есть в %s, нет в общем листе", "e în %s, lipsește din lista generală",
                                                  "in %s, not in the general list", os.path.basename(p[nr]["file"])),
                               nr, p[nr]["file"]))
        elif nr not in p:
            out.append(finding("error", "list", M("есть в общем листе, нет ни в одном листе по материалам",
                                                  "e în lista generală, lipsește din toate listele pe materiale",
                                                  "in the general list, in none of the lists by material"),
                               nr, g[nr]["file"]))
        else:
            a, b = g[nr], p[nr]
            fb = os.path.basename(b["file"])
            if a["material"] != b["material"]:
                out.append(finding("error", "list", M("материал «%s» в общем листе, «%s» в %s",
                                                      "materialul „%s” în lista generală, „%s” în %s",
                                                      "material \"%s\" in the general list, \"%s\" in %s",
                                                      a["material"], b["material"], fb), nr, b["file"]))
            for what, i, ru in (("L", 1, M("длина", "lungimea", "length")), ("W", 2, M("ширина", "lățimea", "width")),
                                ("qty", 3, M("количество", "cantitatea", "quantity"))):
                if _key(a)[i] != _key(b)[i]:
                    out.append(finding("error", "list", M("%s %s в общем листе, %s в %s", "%s %s în lista generală, %s în %s",
                                                          "%s %s in the general list, %s in %s",
                                                          ru, _txt(a[what]), _txt(b[what]), fb), nr, b["file"]))
            for j, e in enumerate(EDGES):
                if _key(a)[4][j] != _key(b)[4][j]:
                    out.append(finding("error", "list", M("кромка %s: «%s» в общем листе, «%s» в %s",
                                                          "cantul %s: „%s” în lista generală, „%s” în %s",
                                                          "banding %s: \"%s\" in the general list, \"%s\" in %s",
                                                          e, _key(a)[4][j] or NONE, _key(b)[4][j] or NONE, fb),
                                       nr, b["file"]))
    return out


def sort_nr(nr):
    m = re.match(r"(\d+)(.*)", nr or "")
    return (int(m.group(1)), m.group(2)) if m else (10 ** 9, nr or "")


NONE = M("нет", "niciunul", "none")


def _sides(s):
    return join(", ", [SIDE_RU[x] for x in SIDES if x in s]) if s else NONE


def _edges(line):
    return " ".join(e for e in EDGES if line["edges"][e]) or NONE


def check_part(line, programs):
    """Findings for one cut-list line and its programs."""
    out = []
    nr = line["nr"]
    L, W = _num(line["L"]), _num(line["W"])
    banded = [e for e in EDGES if line["edges"][e]]
    want_sides = {}
    for path, la, br, marks, problems in programs:
        for p in problems:
            out.append(finding("error", "mark", p, nr, path))
        if la is None or br is None:
            out.append(finding("error", "mark", M("нет _BSX/_BSY в заголовке программы",
                                                  "antetul programului nu are _BSX/_BSY",
                                                  "no _BSX/_BSY in the program's head"), nr, path))
            continue
        along = abs(la - L) < TOL and abs(br - W) < TOL
        across = abs(la - W) < TOL and abs(br - L) < TOL
        if not (along or across):
            out.append(finding("error", "size", M("программа %gx%g, в спецификации %gx%g",
                                                  "programul %gx%g, în detaliere %gx%g",
                                                  "program %gx%g, cut list %gx%g", la, br, L, W), nr, path))
            continue
        # a square piece: along and across are both true; the cut list's
        # own convention is along the grain
        rule = ALONG if along else ACROSS
        want_sides[path] = {rule[e] for e in banded}
    got = {p[0]: {m["side"] for m in p[3]} for p in programs}
    exact = [p for p in want_sides if got[p] == want_sides[p]]
    if want_sides and not exact:
        for p, want in want_sides.items():
            turned = next((tn for tn, t in TURNS[1:] if {t.get(s, s) for s in got[p]} == want), None)
            msg = M("в программе кромка: %s; по спецификации (%s) должна быть: %s",
                    "cant în program: %s; după detaliere (%s) trebuie: %s",
                    "banding in the program: %s; the cut list (%s) wants: %s",
                    _sides(got[p]), _edges(line), _sides(want))
            if turned:
                out.append(finding("warning", "side", cat(msg, M(" — та же пара кромок, но другая сторона (деталь %s)",
                                                                 " — aceeași pereche de canturi, dar cealaltă latură (piesa %s)",
                                                                 " — the same pair of edges, but the other side (the part %s)",
                                                                 turned)), nr, p))
            else:
                out.append(finding("error", "side", msg, nr, p))
    else:
        for p, want in want_sides.items():
            if p in exact:
                continue
            if not any({t.get(s, s) for s in got[p]} == want for _, t in TURNS[1:]):
                out.append(finding("error", "side",
                                   M("в программе кромка: %s — не совпадает со спецификацией (%s: %s) "
                                     "ни при каком перевороте детали",
                                     "cant în program: %s — nu corespunde cu detalierea (%s: %s) "
                                     "oricum s-ar întoarce piesa",
                                     "banding in the program: %s — does not match the cut list (%s: %s) "
                                     "however the part is turned",
                                     _sides(got[p]), _edges(line), _sides(want)), nr, p))
    return out


def find_cut_lists(order):
    return [x for x in sorted(glob.glob(os.path.join(order, "Detaliere", "*.xlsx")))
            if not os.path.basename(x).startswith("~$")]


def find_programs(folder):
    files = {os.path.normcase(os.path.abspath(f)): f
             for f in glob.glob(os.path.join(folder, "*.mpr")) + glob.glob(os.path.join(folder, "*.MPR"))}
    return sorted(files.values())


def load_cut_lists(xlsx):
    """(lines used for checking, general lines, per-material lines, findings)."""
    general, per_mat, out = [], [], []
    for x in xlsx:
        try:
            lines = parse_cut_list(x)
        except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError) as exc:
            out.append(finding("error", "read", M("не удалось прочитать файл: %s", "fișierul nu s-a putut citi: %s",
                                                  "could not read the file: %s", str(exc)), None, x))
            continue
        if not lines:
            out.append(finding("warning", "read", M("в файле не найдено ни одной строки детали",
                                                    "fișierul nu are niciun rând de piesă",
                                                    "no part lines found in the file"), None, x))
        (general if "generala" in os.path.basename(x).lower() else per_mat).extend(lines)
    return (per_mat or general), general, per_mat, out


def collect(order=None, xlsx=None, mpr=None):
    """Everything check_banding knows about an order, as data:
    {lines, programs: {nr: [path]}, findings, unchecked}."""
    xlsx = xlsx if xlsx is not None else find_cut_lists(order)
    mprdir = mpr or os.path.join(order, "Gaurire")
    lines, general, per_mat, out = load_cut_lists(xlsx)
    if per_mat and general:
        out += compare_lists(general, per_mat)
    seen = {}
    for l in lines:
        if l["nr"] in seen:
            out.append(finding("error", "list", M("номер встречается дважды: %s и %s", "numărul apare de două ori: %s și %s",
                                                  "the number appears twice: %s and %s",
                                                  _where(seen[l["nr"]]), _where(l)), l["nr"], l["file"]))
        seen[l["nr"]] = l
    for l in lines:
        for level, msg in edge_issues(l):
            out.append(finding(level, "cells", msg, l["nr"], l["file"]))

    progs = {}
    for f in find_programs(mprdir):
        m = MPR_NAME.match(os.path.basename(f))
        if not m:
            out.append(finding("error", "name", M("имя программы не по шаблону <Nr>_<face|back>_x<кол>_<L>x<W>.mpr",
                                                  "numele programului nu urmează șablonul <Nr>_<face|back>_x<buc>_<L>x<W>.mpr",
                                                  "the program name does not follow <Nr>_<face|back>_x<qty>_<L>x<W>.mpr"),
                               None, f))
            continue
        nr = m.group("nr").upper()
        line = seen.get(nr)
        if line is None:
            out.append(finding("error", "name", M("в спецификации нет детали %s", "detalierea nu are piesa %s",
                                                  "the cut list has no part %s", nr), nr, f))
            continue
        if _num(line["qty"]) != float(m.group("qty")):
            out.append(finding("error", "name", M("в имени программы x%s, в спецификации %s шт.",
                                                  "în numele programului x%s, în detaliere %s buc.",
                                                  "the program name says x%s, the cut list %s pcs",
                                                  m.group("qty"), _txt(line["qty"])), nr, f))
        if sorted([float(m.group("l")), float(m.group("w"))]) != sorted([_num(line["L"]), _num(line["W"])]):
            out.append(finding("error", "name", M("в имени программы %sx%s, в спецификации %sx%s",
                                                  "în numele programului %sx%s, în detaliere %sx%s",
                                                  "the program name says %sx%s, the cut list %sx%s",
                                                  m.group("l"), m.group("w"), _txt(line["L"]), _txt(line["W"])), nr, f))
        progs.setdefault(nr, []).append((f,) + read_marks(f))

    unchecked = []
    for l in sorted(lines, key=lambda l: sort_nr(l["nr"])):
        p = progs.get(l["nr"])
        if not p:
            if any(l["edges"].values()):
                unchecked.append(l["nr"])
            continue
        out += check_part(l, p)
    return {"lines": lines, "programs": {k: [x[0] for x in v] for k, v in progs.items()},
            "findings": out, "unchecked": unchecked, "mpr_dir": mprdir}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="Check MPR banding marks against the cut list.")
    ap.add_argument("order", nargs="?", help="order folder with Detaliere\\ and Gaurire\\")
    ap.add_argument("--xlsx", nargs="*", help="cut list workbooks (default: <order>\\Detaliere\\*.xlsx)")
    ap.add_argument("--mpr", help="folder of programs (default: <order>\\Gaurire)")
    ap.add_argument("-q", "--quiet", action="store_true", help="print only parts with findings")
    a = ap.parse_args(argv)
    if not a.order and not (a.xlsx and a.mpr):
        ap.error("give an order folder, or --xlsx and --mpr")
    r = collect(a.order, a.xlsx, a.mpr)
    by_part = {}
    for f in r["findings"]:
        by_part.setdefault(f["part"], []).append(f)
    for f in by_part.pop(None, []):
        print("BAD  %s: %s" % (os.path.basename(f["file"] or ""), f["msg"]))
    bad = 0
    for l in sorted(r["lines"], key=lambda l: sort_nr(l["nr"])):
        fs = by_part.get(l["nr"], [])
        if l["nr"] not in r["programs"] and not fs:
            continue
        lv = {f["level"] for f in fs}
        tag = "BAD " if "error" in lv else ("WARN" if "warning" in lv else "ok  ")
        if fs or not a.quiet:
            print("%s %-5s %-26s %s" % (tag, l["nr"], l["name"][:26], _edges(l)))
        for f in fs:
            print("       - %s: %s" % (os.path.basename(f["file"] or ""), f["msg"]))
        bad += "error" in lv
    if r["unchecked"]:
        print("не проверено (кромка есть, программы нет): " + " ".join(r["unchecked"]))
    print("\n%d деталей, %d программ, с ошибками: %d" % (
        len(r["lines"]), sum(len(v) for v in r["programs"].values()), bad))
    return 1 if bad or any(f["level"] == "error" and f["part"] is None for f in r["findings"]) else 0


if __name__ == "__main__":
    sys.exit(main())

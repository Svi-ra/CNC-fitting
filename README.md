# CNC-fitting

Getting furniture parts from CAD onto a HOMAG/WEEKE CNC in **woodWOP MPR**
format — including a converter that reads DXF files woodWOP's own DXF-Import
cannot open.

## The problem

DXF files exported from Rhino/Grasshopper (and most 3D CAD) contain a **3D
ACIS solid** and nothing else. woodWOP DXF-Import works only on 2D lines,
arcs, circles and blocks sorted onto its own layer names, and has no ACIS
interpreter — so those files import as an empty drawing.

`Tools/dxf2mpr.py` goes straight from the solid to a finished MPR program and
skips DXF-Import entirely.

## Quick start

Python 3.8+, standard library only. Nothing to install (the order check's
3D view wants Open CASCADE and `mapbox-earcut`:
`python -m pip install -r Tools/requirements.txt`). Setting up a new
computer, step by step: [INSTALL.md](INSTALL.md).

```bash
python Tools/dxf2mpr.py part.dxf
```

```bash
python Tools/dxf2mpr.py C:\parts -r -o C:\out --log C:\out\convert-log.csv
python Tools/check_mpr.py C:\out -r
```

On a shop PC, drag DXF files or a folder onto `Tools/dxf2mpr.cmd`.

## What it does

Decodes the embedded ACIS stream — both the obfuscated ASCII **SAT** form
(DXF up to 2010) and the binary **SAB/ASM** form carried in the `ACDSDATA`
section (DXF 2013+) — rebuilds the B-rep, and writes:

| Feature | MPR macro |
| --- | --- |
| panel size | `<100 \WerkStck\` |
| bore along Z, open at the top | `<102 \BohrVert\` |
| bore along Z, open only at the bottom | `<131 \UfluBohr\` |
| bore along X or Y, open at an edge | `<103 \BohrHoriz\` |
| bore at any other angle | `<104 \BohrUniv\` |
| non-rectangular outline | contour `]n` + `<105 \Konturfraesen\` |

Each ACIS body becomes its own MPR, and parts modelled in assembly position
are laid flat automatically — thinnest direction to Z, long side to X, turned
over if all the drilling would otherwise come from underneath.

It also reads the *other* kind of DXF: flat geometry on woodWOP layer names
(`Werkstk_18`, `V_Bohr1_12_5`, `H_Bohr_9`, `V_Fraes_-6T3`), so both routes
stay interchangeable.

## Straight from Grasshopper

`Tools/gh_brep2mpr.py` is the same MPR writer behind a Rhino 8 Script
component: feed it a data tree of raw Breps (one part per branch, already
lying flat in XY) and it returns the MPR programs as text, with a file name
for each. No DXF, no ACIS decoding — Rhino already holds the geometry, so the
component reads cylinders straight off the Brep faces.

It also knows what the machine is fitted with — which diameters the vertical
array carries, which bit sits on each side for horizontal bores, and how the
grooving saw runs. Sawn grooves are read off the solid alongside the bores,
big round or rectangular openings become router pockets,
`<112 \Tasche\`, and a shaped outline is routed through, both with the
Ø20 router, tool 1. A
part that cannot all be reached in one clamping comes out as two programs, one
face up and one for the piece turned over, named `-B` and `-F` for the side
the operator sees — with the face up under the head, that is the back.
Anything the machine still cannot reach is reported rather than quietly
written.

It also places each piece so the machine can **hold** it. Each setup may be
turned end for end as well as over, and of the placements that reach the
bores, the one that keeps a cut corner, rebate or pocket away from where the
gripper takes hold wins — even at the cost of a second setup. A groove within
50 mm of the lower edge, where the gripper holds, is sawn with the piece the
other way round, so that it sits near the top edge instead.

Panels of the same shape are converted once however many times they appear:
the quantities are added up and the file is named for the total. Material comes
in beside the geometry and the grain is read off each panel's own plane — panels of the same shape cut
from different board, or laid across the grain, stay separate pieces — and the
component also returns the cut list,
`Material;ID;Lungime;Latime;Cantitate;Denumire;L-1;L-2;W-1;W-2`. Each panel's
name comes in the same way and counts in the folding too: a left and a
right side of one shape are two panels, each with a program and a cut list
line of its own. A third component, `Tools/gh_panels2table.py`, adds the
panels with nothing to drill to the same cut list, numbered on from the last
program. Programs are numbered from 1, and the cut list's `ID` is the number on
the file name. Given the model's file name on `FILE`
(`2471-MM-fitting.3dm`), the numbers carry its model suffix — `1MM`, in the
file name and the cut list alike: `1MM_back_x1_480x232.mpr`. A map output
lists, per program, which input solids it covers, by their place in the
input tree.

Edge banding comes in the same way: a pattern per part (`0011`, `1010` …,
read clockwise on the part's own plane) becomes a graphic comment on each
banded edge, a red line just outside it, as woodWOP draws it. The marks
are turned with the piece exactly as its bores are, so in every setup they
sit on the edge that is really banded, and they change nothing that is
machined. A code per side (`1221` …) and a map of what each code stands for
(`ABS 22/1=1` …) add the banding material: it rides the same turns as the
marks, is named on them in the report, and fills the cut list's edge
columns.
See [Tools/README.md](Tools/README.md#grasshopper-component).

The cut list goes on to Excel through a second component,
`Tools/gh_cutlist2json.py`: give it the exact material name for each
category and the project name, and it returns one JSON that lays the list
out the way the shop's Excel cut lists are — a block per material (categories
that share a material share a block), the panel names as comments, `Nr.` the
program's number, and each banded edge's material and thickness in the three
cells the cutting software imports. A third component,
`Tools/gh_json2xlsx.py`, turns that JSON into the text files of an `.xlsx`:
zipped by ShapeDiver's archive download, they open in Excel as the finished
sheet, ready to print with no macro. Two variants of it,
`Tools/gh_json2xlsx_short.py` and `Tools/gh_json2xlsx_split.py`, write the
sheet with one cell per edge, or as a workbook per material. On the desktop,
`Tools/CutListImport.bas`, imported into Excel's VBA editor, builds the same
sheet from a saved `.json`. See
[Tools/README.md](Tools/README.md#excel-cut-list).

Two small components round it out: `Tools/gh_brep2holes.py` returns the
outline of every cut in a solid as curves, with their depths, and
`Tools/gh_takebycount.py` reads one list as counts over another.

## Checking an order

Before an order goes to the saw, `Tools/check_order.py` holds its three
sources against each other: the Excel cut lists (`Detaliere\`), the MPR
programs (`Gaurire\`) and the 3D model (`3d_model\*.dxf`, read without
Rhino). Sizes, counts, bores, coaxial fittings, grooves and edge banding
must agree; the findings come out in Russian, for the shop.

```bash
python Tools/check_order.py C:\orders\1863-A
```

On a shop PC the desktop shortcut "Проверка заказа" (made once by
`Tools/make_desktop_shortcut.ps1`) opens the same check in the browser, with
the model in 3D, its banded edges, and an exploded assembly scheme per
module and drawer that exports to PDF. The bodies are meshed by Open
CASCADE's BRepMesh from the model's own curves and surfaces. The page speaks Russian, Romanian
and English; [Docs/check-order-ui.md](Docs/check-order-ui.md) is its user guide.

## Documentation

| File | Contents |
| --- | --- |
| [INSTALL.md](INSTALL.md) | Setting up on a new computer: Python, packages, LibreDWG, Rhino, start, troubleshooting |
| [Tools/README.md](Tools/README.md) | Full usage, mapping tables, orientation rules, options, limits |
| [Docs/order-check-pipeline.md](Docs/order-check-pipeline.md) | The order check: sources, rules, the browser page (in Russian) |
| [Docs/check-order-ui.md](Docs/check-order-ui.md) | How to use the order check in the browser (in Russian) |
| [MANIFEST.md](MANIFEST.md) | What every folder and file in this repository is |
| [CHANGELOG.md](CHANGELOG.md) | Change history |

## Status

Working and validated against real production data: `Tools/check_mpr.py`
reports no findings on the 82 shop programs in
`Examples/PAL_8681_SM_Alb_Diamant/` or on any generated program, and generated
output is structurally identical to those files.

**Not yet proven on a machine.** Open a converted program in woodWOP and dry
run it before it cuts. Known limits — `dxf2mpr.py` does not convert grooves
or pockets (only the Grasshopper component does), and most feeds, speeds and
tools stay at woodWOP defaults — are listed in
[Tools/README.md](Tools/README.md).

## Note on the reference documents

`Docs/` contains manufacturer documentation — the HOMAG MPR 4.x format
specification (9-080-42-7190-D00) and the WEEKE woodWOP DXF-Import Basic
manual (9-882-47-4264 ENU11) — reproduced here as working references. They are
the property of their respective publishers and are not covered by any licence
granted over the rest of this repository.

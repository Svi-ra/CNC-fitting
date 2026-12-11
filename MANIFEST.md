# CNC-fitting — project manifest

Working set for getting furniture parts from CAD onto a HOMAG/WEEKE CNC in
woodWOP MPR format. It holds the two format references, a set of real and test
CAD/CAM files, a converter that turns DXF solids directly into MPR programs,
and the Grasshopper components that do the same from Rhino, label the
finished pieces and lay their cut list out for Excel.

- **Root:** `D:\CNC-fitting`
- **Machine format:** woodWOP MPR 4.x (HOMAG/WEEKE), millimetres
- **Repository:** https://github.com/Svi-ra/CNC-fitting (public), branch
  `main`. Change history in [CHANGELOG.md](CHANGELOG.md).

## Layout

```
CNC-fitting/
├─ CHANGELOG.md               change history
├─ INSTALL.md                 setting up on a new computer
├─ MANIFEST.md                this file
├─ Docs/                      format references (2 files), the order-check design and guide
├─ Examples/                  CAD sources, reference programs, output
│  ├─ Banding/                shop programs carrying edge-banding marks
│  ├─ CutList/                a sample Excel cut list: JSON, and an Excel XML
│  ├─ CAD-models/             the DXF/DWG/STEP sources
│  │  ├─ Comoda 03-mpr/       gh_brep2mpr output for Comoda 03.stp
│  │  └─ MPR/                 converter output (generated)
│  ├─ Grasshopper/            the parametric model the DXFs come from
│  ├─ Meshes/                 one part as a 3D model, paired with the export
│  ├─ Model-associated/       one part in every woodWOP-related format
│  ├─ PAL_8681_SM_Alb_Diamant/  a real 82-part production batch
│  ├─ Pocket*.mpr             woodWOP's own <112 Tasche>, round and rectangular
│  └─ WoodWop_export/         woodWOP's own programs: the meshed part, Center punch
└─ Tools/                     the converters, the checkers, the GH components
```

## Docs — format references

| File | Lines | What it is |
| --- | --- | --- |
| `Docs/homag-mpr4x-format-us_compress.md` | 5020 | HOMAG **MPR 4.x file format** spec (9-080-42-7190-D00). Data head, variable table, coordinate systems, contour elements, and every processing macro with its ID number and parameters. This is the authority for everything `dxf2mpr.py` writes. |
| `Docs/order-check-pipeline.md` | 366 | The order check (in Russian): what an order folder holds, the rules within and between the cut list, the programs and the model, what they found on order 1863-A, and the browser page with its 3D view and assembly scheme. |
| `Docs/check-order-ui.md` | 200 | How to use the order check in the browser (in Russian): install, start, the order folder, the verdict and findings, the 3D view, the assembly scheme and its PDF, the RU / RO / EN switch, troubleshooting. |
| `Docs/Bpp50BasicENU.md` | 2454 | WEEKE **woodWOP DXF-Import Basic 4.7.4** manual (9-882-47-4264 ENU11). Requirements on the CAD system and the drawing, and §3.3 the drawing-layer conventions (`Werkstk_<t>`, `V_Bohr…`, `H_Bohr…`, `V_Fraes…`). |

Key sections used by the tooling:

- MPR §3 parameter row format, §4 parser constants (`_cc`/`_cw`/`_CC`/`_CW`
  arc directions, `STANDARD` keyword), §7 coordinate systems, §8 contour
  elements, §9.1.1 `WerkStck`, §9.2.1–9.2.4 the drilling macros.
- DXF-Import §1.2 drawing requirements, §3.3 the full drawing-layer table.

## Examples

### `Examples/CAD-models/` — the DXF sources

| File | Format | Contents |
| --- | --- | --- |
| `Noptiera-1.dxf` | DXF AC1021 (2007), ASCII SAT | one 3D solid, 401 × 261 × 18 mm, 12 bores |
| `Noptiera-1.dxfbak` | same, earlier export | identical part, positioned at Z −18…0 |
| `Noptiera-1.dwg` | DWG | the same part |
| `Noptiera-2.dxf` | DXF AC1027 (2013), **binary SAB/ASM** in `ACDSDATA` | one 3D solid, 401 × 261 × 18 mm, 12 bores |
| `Noptiera-2.mpr` | MPR | woodWOP 9 scratch program, 410 × 410 × 19 — not a conversion of the DXF |
| `Test-noptiera.dxf` | DXF AC1021, ASCII SAT | **9 solids** — a whole nightstand in assembly position |
| `320x234.dxf` | DXF | a 320 × 234 × 18 panel with Ø7 marks 0.5 mm deep punched from **both** faces on one axis — the case that must stay two dead-end bores, not one through bore |
| `Comoda 03.stp` | STEP | a whole chest of drawers (`comoda`), 18 distinct panels — the model `gh_brep2mpr.py` was checked on for 0.22.0 |

All of these come out of Grasshopper via the Pancake exporter: model space
holds solids only, on layer `PancakeDefault`. **woodWOP DXF-Import cannot read
any of them** — it needs 2D elements on named layers. That is what
`Tools/dxf2mpr.py` exists to work around.

### `Examples/CAD-models/MPR/` — generated output

11 MPR programs plus `convert-log.csv`, produced by:

```bash
python Tools/dxf2mpr.py Examples/CAD-models -o Examples/CAD-models/MPR --log Examples/CAD-models/MPR/convert-log.csv
```

Regenerate at any time; nothing else depends on these files.

Beside them, `2_320x234-B_2.mpr` and `2_320x234-F_2.mpr` are the two setups
an earlier `gh_brep2mpr.py` wrote for the `320x234` panel, under the old
`-B`/`-F` file names: one per face, each with its own dead-end marks.

### `Examples/CAD-models/Comoda 03-mpr/` — Grasshopper output

The 25 programs `gh_brep2mpr.py` wrote for `Comoda 03.stp` (IDs `1A` …
`18A`, `face`/`back` naming). Macro mix: 152 `BohrVert`, 129 `BohrHoriz`, 4
`Nuten`, 53 banding comments. They were written before 0.22.0's insert-mode
change. Since 0.25.0 the insert mode is chosen per end of each groove, so
their `EM` values may differ from what the converter writes now. Regenerate
for the current output.

### `Examples/Pocket.mpr`, `Pocket circle.mpr`, `Pocket rectangle.mpr` — the pocket reference

woodWOP 9.0.152 programs with one `<112 \Tasche\` each, on a variable blank
(`LA="L"`, `BR="B"`, `DI="D"`), centred at 300, 200 and 18 deep, router
`T_="104"`:

| File | Pocket |
| --- | --- |
| `Pocket circle.mpr` | round, `FO="1"`, `RD="27"` (Ø54) |
| `Pocket rectangle.mpr` | 55 × 55, `FO="0"`, corner `RD="20"` |
| `Pocket.mpr` | round, `FO="1"`, `RD="40"` (Ø80) |

They are the **only ground truth for `\Tasche\`** in the repository: what
`gh_brep2mpr.py` writes for a pocket is laid out after the first two.

### `Examples/Noptiera-1.mpr` — hand-built reference

A woodWOP 9.0.152 program for the same drilling pattern (410 × 410 × 19 panel,
12 × `BohrVert`, one `<121 Block>`). Its 12 drill positions and diameters match
the converter's output for `Noptiera-1.dxf` exactly; the panel size and the
depths differ because it was drawn on a different blank. Useful as a
side-by-side of hand-built vs generated MPR, not as a conversion target.

### `Examples/Model-associated/` — one part, four formats

`Test-300x600` as `.mpr` (600 × 300 × 18 program), `.var` (woodWOP variable
list, `L`/`B`/`D`), `.ktrx` (OpenCascade OCAF XML model) and `.png` (preview).
Shows how woodWOP carries a program, its variables and its 3D model together.

### `Examples/PAL_8681_SM_Alb_Diamant/` — real production batch

82 MPR programs for one board type (PAL 8681 SM Alb Diamant, 18 mm), part
numbers 15…121, sizes 100 × 45 to 1251 × 520 mm. Macro mix: 474 `BohrVert`,
297 `BohrHoriz`, 88 `Konturfraesen`, 16 `Tasche`, 82 `WerkStck`.

This is the **behavioural reference** for generated output — real files that
run on the machine. `Tools/check_mpr.py` passes on all 82.

### `Examples/WoodWop_export/` and `Examples/Meshes/` — the groove and punch reference

`0_340x252-B_1_Center-punch-mode.mpr` — a woodWOP 9.0.152 program for a
340 × 252 × 18 panel, two of its bores Ø7 × 0.5 set to *Center punch*. It is
the **only ground truth for that mode**, which the format spec does not list:
woodWOP writes an ordinary `<102 \BohrVert\` with `BM="CP"`, every other
parameter as for an `LS` bore, and `TI` the depth as entered. The woodWOP on
the machine predates the mode, so `gh_brep2mpr.py` has it switched off
(`PUNCH_DEPTH = 0`) and drills such marks `LS`; this file is what to check
against once the machine runs woodWOP 9.

One part in two forms: `0_472x420-F_1_Standard-mode.mpr`, a woodWOP 9.0.152 program for a
472 × 420 × 18 panel, and `472x420.gltf`, the same panel as a mesh (metres,
Y-up, in assembly position — thickness along X). Ten bores and one groove.

This pair is the **only ground truth in the repository for `<109 \Nuten\`**,
and settled three things the format spec does not say plainly:

- the macro is `\Nuten\`, not the spec's machine-translated `\grooveen\`;
- `XA/YA`…`XE/YE` is one **edge** of the groove, with `RK` offsetting the
  blade a full `NB` to one side — the export writes `YA="_BSY-10"` and
  `RK="WRKR"` for a groove the model puts at Y 410…414. Which side `RK`
  puts the blade on cannot be told from this pair, since the two describe
  different grooves; woodWOP later showed `WRKR` is right of the direction
  of travel, −Y for a run towards +X;
- a groove running out to an edge notches the face it was sawn into, which is
  not part of the panel outline.

The two files disagree on the groove's section — the model has 4 mm wide × 9
deep, the program says 8 × 7. Position, run and side agree.

`0_340x252-F_1.mpr` is not woodWOP's: it is the `F` program an earlier
`gh_brep2mpr.py` wrote for the 340 × 252 panel, under the old file names. It
holds horizontal bores only.

### `Examples/Banding/` — the edge-banding reference

Three shop programs from the CAD system the shop already uses, and three
woodWOP 9.0.152 saves that are the **ground truth for the banding marks**
`Tools/gh_brep2mpr.py` writes:

| File | Panel | Banding |
| --- | --- | --- |
| `0_330x163-B_1_banding-correct.mpr` | 330 × 163 × 18, 12 `BohrVert`, 4 `BohrHoriz` | lower, left, right — **the reference** |
| `0_330x163-B_1_banding-wrong.mpr` | the same part as `gh_brep2mpr.py` wrote it before the fix | marks 10 mm inside the edges |
| `6_290x114-F_1_banding.mpr` | 290 × 114 × 18, 7 `BohrVert`, 2 `BohrHoriz` | lower, left, right — an earlier, superseded layout |
| `106F_476_340_1.MPR` | 476 × 340 × 18, 4 `BohrVert`, 8 `BohrHoriz` | all four edges, shop CAD |
| `85F_758_597_1.MPR` | 758 × 597 × 18, 4 `BohrVert` | all four edges, shop CAD |
| `2F_731_600_1.MPR` | 730.6 × 600 × 38, shaped outline, no machining | none, shop CAD |

In the reference a banded edge is a `<152 \Grafischer Kommentar\` drawing a
blue line 10 mm thick, 10 mm outside that edge and its full length — the
polygon `_hline1.ply`, carried in the comment (`LOCAL="1"`) — all of them in
one `<121 \Block\` named `Graphischer Kommentar Kante` at the end of the
program. `BR` is twice the edge and `HE` is `0`; the far edge is written
`330+10`. The `-wrong` file is the same part with the lines inside the panel
(`HE="±10"`, `BR` the edge itself); `6_290x114-F_1_banding.mpr` has that
inside layout too. The woodWOP saves have single CRLF line endings; the
`-wrong` file, a machine-side copy, doubles them — a blank line after every
line — on purpose.

### `Examples/CutList/` — the Excel cut list

`sample_cutlist.json` is what `Tools/gh_cutlist2json.py` writes for a small
test cut list: 8 lines over three categories (two named, one left unnamed on
purpose, so its block is titled with the category), including a program
whose copies carry two names and a 582.5 mm length. Programs are numbered
from 1, so `Nr.` jumps within a block where a program sits in another
material, and six lines carry banding — ABS 22/0.5, 22/1 and 36/1 — in
their edge cells. Run `ImportCutList` from
`Tools/CutListImport.bas` on it to see the sheet without opening Rhino, or
feed it to `Tools/gh_json2xlsx.py` and zip the parts into an `.xlsx`.

`sample_cutlist.xml` is a short hand-written example of the same layout as
an Excel 2003 XML Spreadsheet (SpreadsheetML), which Excel opens directly:
one `PAL_U702_ST9` block holding two categories, three panels with their
edge cells, landscape A4. It is not generated by the tools; it shows the
format that was weighed for a macro-free sheet before the `.xlsx` parts.

The layout it reproduces is the shop's own workbook, *1. Mobilier birou copii
str. Victoriei 8.xlsx* — kept outside the repository — a title row, then a
block per material: `Material: …` and `COMENTARII`, a header row
`Nr. | Lungime (L) | Latime (W) | cant. | L-1 ×3 | L-2 ×3 | W-1 ×3 | W-2 ×3`,
then the panels, two empty rows between blocks. The header fill is theme
accent 5 at 60 % lighter, `B7DEE8` on the 2007 Office theme.

The shop CAD programs draw the older mark instead: `_s0.ply` in an 80 mm
square near the edge, positions as expressions of `_BSX`/`_BSY`, no separator
lines inside the block. Each also has a `<101 \Kommentar\` naming the edges
`L1`, `L2`, `W1`, `W2` with their edge band (`ABS 7045 0,5/22`); its Cyrillic
text was lost to `?` on export. `_s0.ply` itself is not in the repository.
These files have single CRLF line endings. The unbanded panel has no block
at all.

### `Examples/Grasshopper/`

`Noptiera ND01xx_test_suruburi.gh` — the parametric definition the DXF exports
come from (`suruburi` = screws; the Ø7 through-holes are confirmat clearance,
the Ø8 blind holes are dowels).

## Tools

| File | Purpose |
| --- | --- |
| `Tools/dxf2mpr.py` | DXF → MPR batch converter. Reads ACIS solids (ASCII SAT and binary SAB) and woodWOP-layered 2D DXF. |
| `Tools/check_mpr.py` | Pre-flight validator for MPR programs — structure, coordinates inside the part, depths, diameters, groove width and run, contour references. |
| `Tools/gh_brep2mpr.py` | Grasshopper Script component (Rhino 8, Python 3): a data tree of raw Breps in, MPR programs and their file names out. Expects parts already flat in XY; recognises size, drillings, sawn grooves and router pockets from the geometry alone, checks each against what the drilling head, the saw and the router carry, and splits a part over two setups — face up and turned over, either of them possibly turned end for end — when one clamping cannot reach everything. Places each setup so a cut corner, rebate or pocket stays out of the gripper's ranked zones, even at the cost of a second setup, and turns it so no groove lies within 50 mm of the lower edge the gripper holds. Writes boring, sawing, pockets (`<112 Tasche>`) and a shaped outline routed through (`<105 Konturfraesen>`), both with the Ø20 router, tool 1; inside corners tighter than the bit leaves are reported. Solids of the same shape, name, material, grain and banding are converted once, their quantities added up into the file name; a cut list comes out beside the programs, a line per program, the grain read off each part's plane. File names read `<ID>_<face|back>_x<quantity>_<Lungime>x<Latime>` — `back` face up, the operator seeing the back, `face` turned over — with the sizes in the cut list's grain-wise order. Edge banding, given as a pattern per part read clockwise on the part's own plane, is drawn as graphic comments on the banded edges of every setup, turned with the piece as its bores are; a material code per side and a code map name the banding material of each edge, in the report and in the cut list's `L-1` … `W-2`. Programs are numbered from 1, followed by a model suffix taken from the input file's name (`2471-MM-fitting` → `1MM`) when one comes in on `FILE`. |
| `Tools/gh_panels2table.py` | Grasshopper Script component (Rhino 8, Python 3): the panels with nothing to drill in, wired as `gh_brep2mpr.py` is, cut list lines out in its format, numbered on from the last ID it gave out (`LAST`). No MPR; only the bounding box, plane, material, name and banding are read. Pieces with the same name, material, sizes and banding share an ID, banding compared either way round. |
| `Tools/gh_brep2holes.py` | Grasshopper Script component (Rhino 8, Python 3): a data tree of raw Breps in, the outline of every cut out — each hole, groove, pocket and cut-out as a curve projected onto the face it was cut from, with its depth on a parallel tree. Nothing about the machine; nothing moved. |
| `Tools/gh_takebycount.py` | Grasshopper Script component (Rhino 8, Python 3): reads list `A` as counts over list `B` and returns, per count, the value of the block it takes; mismatches and non-integers are reported in `INFO`. |
| `Tools/gh_name2zpl.py` | Grasshopper Script component (Rhino 8, Python 3): panel names in, Code 128 labels out as one ZPL text, ready to save and send to the printer as bytes. Writes no file itself, so it passes ShapeDiver's review. Wired downstream of `gh_brep2mpr.py`'s `NAME`. Barcodes are `^BC`, the printer's own Code 128; the component lays the label out, sizes the bars to the stock and reports a name that will not fit or cannot be encoded. |
| `Tools/gh_cutlist2json.py` | Grasshopper Script component (Rhino 8, Python 3): `gh_brep2mpr.py`'s cut list, the exact material name for each category and the project name in, one JSON out that lays the list out as the shop's Excel cut lists are — a block per material, the panel names as comments, `Nr.` the program ID, and each edge's banding as name, designation and thickness. Text only, no file. Turns red rather than run once per line when its list inputs are left on Item access. Categories that share a material share a block. |
| `Tools/gh_json2xlsx.py` | Grasshopper Script component (Rhino 8, Python 3): that JSON in, the six text files of an `.xlsx` out as paths and texts side by side, plus the archive's name without extension. Zipped by an archive download (ShapeDiver's), they open in Excel as the formatted sheet, ready to print, matching what `CutListImport.bas` builds. Text only, no file. |
| `Tools/gh_json2xlsx_short.py` | Grasshopper Script component (Rhino 8, Python 3): as `gh_json2xlsx.py`, but the sheet keeps one cell per edge — the banding name under `L-1` … `W-2`, columns `A:I`. |
| `Tools/gh_json2xlsx_split.py` | Grasshopper Script component (Rhino 8, Python 3): as `gh_json2xlsx.py`, but a workbook per material — the title and that block — as a branch per workbook on `PATH`, `TEXT` and `NAME` (`PROJECT - MATERIAL`). |
| `Tools/CutListImport.bas` | Excel VBA module (Windows): `ImportCutList` / `ImportCutListHere` read that JSON and build the formatted sheet — values, widths, fills, borders, merges, page setup. Its own JSON reader; nothing to install beyond importing the `.bas`. |
| `Tools/check_order.py` | The order check: one order folder in (`Detaliere\*.xlsx`, `Gaurire\*.mpr`, `3d_model\*.dxf`), one report out — the cut list, the programs and the model alone and against each other. Exit code 0 / 1 / 2; `--json`. |
| `Tools/check_banding.py` | The programs' banding marks against the cut list's `L-1` … `W-2`, as `gh_brep2mpr` lays them down; the general list against the per-material lists. |
| `Tools/check_model.py` | The 3D model against the cut list (material, name, size, count, banding) and the programs (bores, banding marks, grooves); coaxial fittings (Ø15 Rastex housings need no mate, a confirmat's through bore only at its confirmat end); round `Tasche` pockets as bores; the panels' `Hardware` fasteners (glides included) against their bores; a runner on every drawer side; the panels' required attributes; the hardware (`furnitura` layer and `Hardware`) is listed, banding on closed edges and overlaps within the model. Caches the dump under `%LOCALAPPDATA%\CNC-fitting\cache`. |
| `Tools/dwg_dump.py` | A DXF model (or a DWG through LibreDWG) to JSON without Rhino: bodies, XDATA, bores, and a triangle mesh for the 3D view (Open CASCADE, else `mapbox-earcut`); hardware meshes (polyface, `MESH`) cut along their sharp edges. |
| `Tools/occt_mesh.py` | An ACIS body rebuilt as an Open CASCADE B-rep (NURBS curves and surfaces, planes, cylinders, shared edges), fixed into a solid and meshed by `BRepMesh_IncrementalMesh`; closed meshes for the 3D view. Needs `cadquery-ocp`. |
| `Tools/requirements.txt` | The optional packages for the order check's 3D view: `cadquery-ocp`, `mapbox-earcut`. |
| `Tools/rhino_dump.py` | The same dump, run inside a running Rhino 8 through RhinoCode — the fallback for other formats. |
| `Tools/check_order_ui.py`, `.html`, `.cmd` | The order check in a browser, served on this computer only: findings by part or by check, the model in 3D (solid, X-ray or wireframe) with layers, modules, hardware and banded edges, and an exploded assembly scheme per module and drawer with the hardware on it (orthographic, colour or technical drawing, banding shown), exported as a vector PDF through headless Edge/Chrome — an overall view with modules and drawers marked first, the hardware list last. Russian, Romanian and English. |
| `Tools/msgs.py` | The checks' messages in Russian, Romanian and English: a Russian `str` carrying its translations, built from three templates that share their arguments. |
| `Tools/make_desktop_shortcut.ps1` | Puts the "Проверка заказа" shortcut on the desktop. |
| `Tools/dxf2mpr.cmd` | Windows drag-and-drop wrapper; writes to an `MPR` sub-folder. |
| `Tools/README.md` | Usage, the full feature→macro mapping, orientation rules, options and limits. |

Python 3.8+, standard library only. No install step; the order check's 3D
view wants Open CASCADE (`cadquery-ocp`, Python 3.10+) and `mapbox-earcut`
(`Tools/requirements.txt`), a DWG model LibreDWG's `dwgread`. A new
computer is set up by [INSTALL.md](INSTALL.md).

## Conventions

**woodWOP part coordinate system (0)** — origin at the lower-left corner of the
underside; X = length (`LA`/`_BSX`), Y = width (`BR`/`_BSY`), Z = 0 at the
bottom face up to `DI`/`_BSZ`. Vertical drillings enter from the top and
`TI` is the depth; `ZA` of a horizontal drilling is the height above the
bottom face.

**MPR files** — **CRLF** line endings, cp1252, `[H` data head, a single-space
line between blocks, `!` immediately after the last block. woodWOP splits the
program on CRLF; an LF-only file opens as an empty default blank with no error
message.

**woodWOP layer names** (DXF-Import §3.3, and route B of the converter) use
`_` as the decimal point: `V_Bohr1_12_5` = mode 1, depth 12.5 mm.

## Data flow

```
Grasshopper (.gh)
      │
      ├─ Tools/gh_brep2mpr.py ────────────────────► MPR text + names
      │     (Brep straight to MPR, no export at all)        │
      │            │                                        │
      │            ├─ Tools/gh_name2zpl.py ──► ZPL ──► label printer
      │            │    (the same names, as Code 128)       │
      │            └─ Tools/gh_cutlist2json.py ──► JSON     │
      │                 (TABLE, by material)   │            │
      │          Tools/gh_json2xlsx*.py ◄──────┤            │
      │            (.xlsx parts, zipped        │            │
      │             by ShapeDiver)   Tools/CutListImport.bas│
      │                       │                ▼            │
      │                       └────────► Excel cut list     │
      │                                                     │
      │  Pancake export                                     │
      ▼                                                     │
   DXF with ACIS solids ──✗── woodWOP DXF-Import            │
      │                       (cannot read solids)          │
      │  Tools/dxf2mpr.py                                   │
      ▼                                                     ▼
   MPR ─────────────────► Tools/check_mpr.py ──► woodWOP ──► machine
```

Before an order goes out, `Tools/check_order.py` holds its folder together:

```
Detaliere\*.xlsx ──┐
Gaurire\*.mpr ─────┼─► check_banding · check_mpr · check_model ──► report
3d_model\*.dxf ────┘        (dwg_dump.py, or rhino_dump.py)        │
                                                  check_order_ui ◄─┘
                                        (findings, 3D view, assembly scheme → PDF)
```

The Grasshopper route skips the export entirely: Rhino already holds the
Brep, so there is no DXF to write and no ACIS stream to decode. The DXF route
stays for parts that arrive from outside.

The alternative path stays open: export 2D geometry on the §3.3 layer names
and either DXF-Import or `dxf2mpr.py --force-2d` will read it. The layer
naming is identical for both, so the two routes are interchangeable.

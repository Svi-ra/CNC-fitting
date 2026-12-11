# Changelog

All notable changes to this project are recorded here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html) and
refer to the tooling in `Tools/`; the reference material in `Docs/` and
`Examples/` is inventoried in [MANIFEST.md](MANIFEST.md).

Repository: https://github.com/Svi-ra/CNC-fitting

## [0.41.1] — 2026-12-11

### Changed

- **Romanian: „furnitură“, not „feronerie“**, everywhere — the page, the
  assembly PDF and the findings. The hardware list's heading and the PDF's
  last page read „Lista de furnitură“ (Russian „Список фурнитуры“, English
  „Hardware list“).

## [0.41.0] — 2026-12-11

### Added

- **Panels on the fittings layer** (`attr`, warning): a solid whose
  `category` is Panel on `furnitura` — its layer is to be its material, or
  the cut list cannot match it. On 1863-bdf: the 4 façades.
- **A fitting's code in quotes** (`attr`, warning): `code = "Foot M6
  adjustable"` — the quotes do not belong; the code is read without them.

### Fixed

- **Contradictory fastener warnings on drawer sides** („Șcant ×1, 0 bores“
  and „1 bore, no fastener“ for the same Ø8 bore). A panel on the fittings
  layer was taken for a fitting and dropped out of the parts, so a dowel into
  it opened onto nothing and was counted as a glide's bore. A solid with
  `category` Panel is now a panel on any layer. On 1863-bdf the 16 warnings
  on 8A and 9A are gone; the façades show as parts, in the drawers' windows.
- A fitting's code in quotes listed the fitting with its quotes and counted
  it twice beside the same name in `hardware`.

## [0.40.0] — 2026-12-11

### Added

- **Raster assembly PDF.** A „Вектор | Растр“ switch by the PDF button,
  kept between visits. Raster draws each window's parts as one 300 dpi
  picture: the faces from the GPU, each pixel its nearest face (no painter's
  order to get wrong, no triangles in the file), the strokes over them as on
  the vector page; the headers, tags, lists and legends stay text. On
  1863-df: 1.8 MB against the vector's 2.5 MB.
- **The attributes' spelling** (`attr`, warning). The standard writes every
  attribute key with a small letter (`objectName`, `openType`, `id`, `code`,
  `hardware`), all but `Bbox`, which keeps its capital; keys with a capital
  are one warning for the model, each key counted with its standard form
  (`ObjectName → objectName ×45`). Also: a standard key in another case
  (`objectname`, `bbox`), one warning a key; fittings
  with no `code`, one warning; a name in a panel's `hardware` not in quotes,
  one warning a panel. Every fitting is to carry its `code`.

### Changed

- **Attributes are read in any case** (`ObjectName` and `objectName` alike),
  so models in the old spelling check as before, with the warning above.
- **A fitting is listed by its `code`**, else `objectName`, else `id`
  (1863-ii: „Foot M6 adjustable“, was „Crapodina“).
- The attribute names in the findings are written as the standard writes
  them: `hardware`, `code`, `bandType`, `id`.

### Fixed

- **False „no fastener“ warnings for adjustable feet.** A `hardware` entry
  with its name unquoted (`Foot M6 adjustable:2,"Rastex 15":3`) was skipped,
  and a foot was not taken for a glide. Unquoted names are read, and
  `foot`, `picior`, `ножк`, `опор` count against the edge bores that open
  onto the floor. On 1863-ii the sides 1A and 2A are clean. A fastener the
  model also draws as fittings of the same name is listed once, not twice.

## [0.39.0] — 2026-12-11

### Added

- **Glides from the `Hardware` attribute.** `Crapodina_8x25` (also
  `crapodin…`, `подпятник`, `glide`) is counted against its bores: a bore in
  the panel's edge that opens onto no other part (the floor), of the diameter
  its name gives (Ø8 when none). Dowels are now only the Ø8 edge bores that
  open onto another part, so a glide's bore is no longer taken for a dowel.
  On 1863-s the sides' 2 glides each, clean.
- **Model attributes** (`attr`, warning): every panel carries `ID`,
  `ObjectName`, `Category`, `OpenType`, `Fitted`, `Banding`, `BandType` and
  `Bbox`; one warning an attribute, with the panels that lack it — the model
  is to be updated. On 1863-o: `ObjectName` missing on all 18 parts.
- **Main 3D view: Solid / X-ray / Wireframe.** X-ray draws the bodies faint
  and see-through with every edge, wireframe the edges only, hidden ones too;
  the selection stays solid with its edges on top. Kept between visits. The
  buttons read in English in every language.
- **Assembly PDF:** the overall view marks each drawer with the number its
  page carries („ящик 2“), on its front.
- **Assembly PDF:** a fitting's tag (Ф1, Ф2 …) is moved off the fitting,
  away from the window's middle, with a leader back to it.

### Changed

- **Every model is held to the latest standard.** The checks no longer pass
  over a model that predates an attribute or the fittings: a model with no
  `Hardware` at all gets one warning for every panel bored for fasteners, a
  model with drawer sides and not one runner one warning for all the sides
  (1923-f: no runners for 12 sides). What is missing is to be added to the
  model.
- The fasteners' category and check are renamed: **Присадка / Gaurire /
  Fitting** (was „крепёж“ / „feronerie de asamblare“ / „fasteners“),
  „Присадка ↔ отверстия“.
- The assembly PDF's header separates its parts with `|` instead of `·`.

### Fixed

- **Handles missing from the assembly PDF.** A small fitting's fine mesh
  shrank to triangles under a quarter of a pixel, which are left out, and a
  knob sunk 1 mm into its façade could be sorted behind it. The fittings are
  now drawn after every panel (only what of them is seen goes in), a small
  one (under 80 px on the page) as one outlined silhouette. A fitting the
  parts all but hide — a handle behind its façade, as a drawer is seen from
  behind — is dashed over them (not on the overall view, where the runners
  would show through the sides); in the on-screen scheme its hidden edges
  show faint. On 1863-df all 6 handles show.

## [0.38.0] — 2026-12-09

### Added

- **Drawer runners** (`runner`, warning). Every drawer side — a body with
  `OpenType` = `sertar` named `lateral…` (or `боков…`, `side`) — has a
  runner on it: a fitting whose category or name says so (`glisiere`,
  `ghidaj`, `направляющ`, `runner`, `slide`, `tandem` …) with its box, 2 mm
  wider, meeting the side's. A side without one is reported, and so is a
  count of runners that differs from the count of sides. Only for a model
  that carries fittings at all. On 1863-b 4 runners on 4 sides, clean;
  one runner taken out gives both warnings.

## [0.37.0] — 2026-12-09

### Added

- **Fasteners from the `Hardware` attribute.** A panel (`Fitted` = true,
  `Category` = Panel) names the fasteners it is joined with:
  `"Rastex 15":2;"Șcant_8x30":2,"Confirmat L50":5` — a name and a count per
  joint. They are summed into the hardware list (category „крепёж“, in the
  window of their panel, not drawn), on screen and on the PDF's last page.
- **Fasteners against the bores** (`fastener`, warning): as many Rastex as
  Ø15 housings in the panel's face, confirmats as Ø4.5–5 bores in its edge,
  dowels as Ø8 bores in its edge that do not run into a Ø15 housing (those
  are the Rastex bolt's channel) — also when the panel has such bores and
  its attribute says nothing of them. Only for a model that carries the
  attribute. On 1863-x it caught the drawers' export listing three joints
  for two (Rastex 54 instead of 42); after the export was fixed, clean.
- **Pockets in the programs.** `<112 Tasche>` is read: a round one (length
  and width no more than twice its radius) counts as a vertical bore of
  that diameter, through when as deep as the piece — on 1863-x the Ø60
  cut-out in 10A, before „в программе 0“. A rectangular one is said as
  info („выборка … — с моделью не сверяется“). RO „degroșare“.

### Changed

- **A confirmat's through bore is mated at one end.** When one end of a
  through bore meets a coaxial Ø4.5–5 bore in the edge of the next part,
  the other end — the head's side, against the next module's side — is
  not asked for a mate. The 0.36.0 exception for two through bores of one
  size ≤ 3 mm apart is gone: two such bores with no confirmat behind either
  are reported again. On 1863-b three „нет ответного отверстия“ warnings
  went away; a confirmat bore moved 1 mm is still an error.

### Fixed

- **The PDF's overall view drew shelves through the side in front of
  them.** Parts are ordered back to front only where they overlap on the
  page; ordering every pair of an assembled cabinet made cycles, broken by
  the centres' depth.

## [0.36.0] — 2026-12-09

### Added

- **Hardware in the order check.** Hinges, handles, legs, runners … come in
  the model as meshes (polyface `POLYLINE`, `MESH`) on the `furnitura`
  layer, each named by its `ObjectName`. `dwg_dump.py` reads them (dump
  version 2: an older cached dump is read again) and cuts each mesh along
  its edges sharper than 30°, so the view draws those edges; `rhino_dump.py`
  dumps Rhino meshes the same way. `check_model.py` keeps them out of every
  part check. On 1863-b: 4 runners `H45-GX1-450`, no findings from them.
  - 3D view: grey, a legend entry, a tooltip with name, category and layer;
    the model card counts them.
  - Assembly scheme: each fitting goes to the window of the part it sits on
    (a drawer before the carcass), rides with that part when spread out and
    is labelled `Ф1`, `Ф2` … in a dark round tag; a table of the fittings
    follows the windows.
  - PDF: each page lists its window's fittings; the last page is the
    order's hardware list (position, name, category, quantity, where).
- **Module filter in the 3D view.** Chips „Модули:“ beside the layers: click
  hides or shows a module, double-click keeps only it. A body without
  `mod-N` in its ID (façade, drawer, fitting) takes the module of the body
  it touches most, passed on by touch. Not remembered between models.
- **Overall view as the first PDF page.** The whole object assembled, not
  spread out, labelled by module, with each module's parts, drawers and
  hardware listed beside it.

### Changed

- **Two through bores of one diameter up to 3 mm apart are not a mate
  error.** Confirmats of two modules side by side are screwed in towards
  each other, a little off one axis; on 1863-b four errors „ответное
  отверстие смещено на 2.00 мм“ went away.
- **Drawers in the assembly scheme belong to their module** („Модуль 3 ·
  ящик 1“), no longer to a „Модуль —“ group of their own.

## [0.35.0] — 2026-12-08

### Added

- **Section planes in the order-check 3D view.** **Сечения** opens a strip
  with one plane per model axis (X, Y, Z), each switched on by itself and
  with its own side to hide (≤ / ≥); all three can be on at once. The
  position is in model millimetres; a live plane is outlined dashed, and
  picking ignores what it hides. The strip is hidden in the assembly scheme.
- **The camera snaps to an axis view.** Rotating within about 6° of front,
  back, left, right, top or bottom sets the view square; pulling further
  lets go. It works in the 3D view and in every scheme window, and top and
  bottom are now reachable exactly.

### Changed

- **Banding is checked within its module.** A banded edge is reported as
  closed (`bandclosed`) only when bodies of its own module cover it; the
  module is `mod-N` in the ID or `ObjectName`, and a body without one
  (front, drawer part) counts for any module. On 1863-y four warnings
  against the neighbouring module's top and bottom went away.
- **Romanian name of the assembly scheme** is „Schița de asamblare“, in the
  page, the PDF title and its file name.

### Removed

- **The view buttons** (Изо, Спереди, Сверху, Сбоку) — the snapping camera
  replaces them; double-click still frames everything.

## [0.34.0] — 2026-12-08

### Changed

- **`gh_brep2mpr.py` lays a piece short side on X for its grooves.** A
  piece whose grooves would all run across the saw with its long side on X
  (a top 560 × 521 with its back-panel groove along the 521) now goes short
  side on X, so the saw runs along them; before, the groove was left out of
  the program. Only when every groove gains by it; INFO says so, and the
  file name and cut list still read grain-wise first. `GROOVE_TURN = False`
  keeps the long side on X for every piece.
- **`check_model.py` matches the cut list by `ObjectName`** when the body
  carries it, and only otherwise by the ID less its copy number.
- **One ID on several bodies is no longer reported.** The copy number
  restarts in every module (`fațada-0` in each), and neither the ID nor
  `ObjectName` says which module a body is in; nothing in the check needs an
  ID to be unique.

### Fixed

- **A panel name ending in a number lost it.** The copy number was cut off
  the cut-list name as well as the body's ID, so `fund mod-1` read as
  `fund mod` while the body `fund mod-1-0` read as `fund mod-1`: on order
  1863-i every cabinet part came out missing from the model and from the cut
  list, 22 errors.
- **A groove in a piece drilled the same both ways round went unchecked.**
  When the bores fit the program on the body two ways, the groove now says
  which: it is checked in whichever pose it fits.

## [0.33.0] — 2026-12-07

### Added

- **Open CASCADE meshes the 3D view.** `Tools/occt_mesh.py` rebuilds each
  ACIS body as an OCCT B-rep — NURBS curves and surfaces, planes and
  cylinders, every edge shared by its two faces — fixes it with
  `ShapeFix` into a solid and meshes it with `BRepMesh_IncrementalMesh`
  (0.1 mm chord, 0.5 rad). On order 1923-B all 49 bodies come out as
  closed solids. Needs `cadquery-ocp` (OCCT 8.0; 7.9 on Python 3.10).
- **`INSTALL.md`**: setting up on a new computer — Python, the packages,
  offline install, LibreDWG, Rhino, the shortcut, where the cache lives,
  troubleshooting.
- **`Tools/requirements.txt`**: the optional packages, `cadquery-ocp` and
  `mapbox-earcut`.

### Changed

- `dwg_dump.py` meshes with OCCT first and falls back to `mapbox-earcut`
  per body; the dump records its `mesher`, and `check_model.py` reads a
  model meshed by earcut again once OCCT is installed.
- The order-check page's status pill names the mesher (Open CASCADE or
  mapbox-earcut), in RU / RO / EN.

## [0.32.0] — 2026-12-07

### Added

- **Banding on a closed edge is a warning.** `check_model.py` flags a
  banded face that other bodies cover all over — touching it or sunk past
  it — naming the bodies that close it; a face covered only in part counts
  as open. Copies are grouped (`×N`). New code `bandclosed`.
- **A drawing mode for the assembly scheme** (Цвет / Чертёж), after the
  Configurator's technical drawing: the parts in their material colours on
  white, the outline thick, visible edges thin, hidden edges dashed in
  their part's colour, greyed. Remembered in the browser.
- **Banding in the assembly scheme**, on screen and in the PDF, in both
  modes, with a legend row; "one of two" is paler and outlined.

### Changed

- **The scheme PDF is vector.** The same code that draws a window on screen
  records it as SVG — hidden lines and faces worked out on the CPU, whole
  CAD faces filled, parts ordered by separating planes — and the server
  prints the pages to PDF with headless Edge (or Chrome). Text stays text.
  Needs Edge or Chrome on the computer.
- **A Ø15 bore needs no mating bore**: it is a Rastex housing, whose bolt
  goes into the other part's edge (`NO_MATE` in `check_model.py`). A
  misaligned mating bore is still an error for any diameter.
- **The order-check page's layout**: the findings in a left column (its
  width dragged, remembered), the 3D view at full height in the middle, the
  verdict, the counts by level (clicking one filters the list) and the
  source cards in a right column; the page fills the window's width. The
  cut-list card counts pieces, copies included; a part's tag carries `×N`.
  A finding's label is bold, its message italic and muted; the file button
  is gone from findings.
- **The scheme windows do not zoom**: each view stays fitted to its window,
  and the wheel scrolls the page of windows.
- **A server left running from older code is replaced.** `/api/hello` now
  reports a version (the newest mtime of `Tools/*.py`); a start that finds
  another version asks it to quit through `/api/quit` and takes the port.

## [0.31.0] — 2026-12-07

### Changed

- **The order-check page's 3D viewer is orthographic only**, like its
  assembly scheme: parallel edges stay parallel and a part is drawn the
  same size however far it lies. The wheel scales the frame; the eye stays
  outside the model, so zooming in never clips a part. Fit, views, pan and
  picking work as before.

## [0.30.0] — 2026-12-07

### Added

- **The findings in Romanian and English too.** Every message of
  `check_model.py`, `check_banding.py` and `check_order.py` — and the
  English ones of `check_mpr.py` — is built in all three languages by the
  new `msgs.py`: a Russian `str`, so the command line and every caller see
  what they saw before, carrying its Romanian and English in `.tr`. The
  JSON report puts them beside each finding as `msg_tr`, and the reasons a
  model was not read as `reason_tr`. The browser page shows them in the
  language picked, in the list, in "copy list" and in the search.

## [0.29.0] — 2026-12-07

### Added

- **The order-check page in Romanian and English.** A RU / RO / EN switch
  top right, remembered in the browser; a Romanian browser opens in
  Romanian. Buttons, labels, the verdict, the check names, the assembly
  scheme and its PDF follow it. The findings' own text still comes from
  the Python checks in Russian.
- **[Docs/check-order-ui.md](Docs/check-order-ui.md): how to use the page**
  — install, start, the order folder, the verdict and findings, the 3D
  view, the assembly scheme and PDF, languages, troubleshooting.

### Changed

- **The assembly scheme is drawn with an orthographic camera**, as an
  assembly drawing is: parallel edges stay parallel and a part is the same
  size wherever it lies. The frame is the smallest that holds every part,
  centred on what is drawn.
- **Drawer windows open seen from behind and above**, so the façade no
  longer hides the drawer box; the explode keeps the assembly order (a
  part standing on another goes up, never the other one down through it)
  and gives panels lying flat on each other a wider gap.

## [0.28.0] — 2026-12-07

### Added

- **Order check: the cut list, the programs and the 3D model, alone and
  against each other.** `check_order.py <order folder>` reads
  `Detaliere\*.xlsx`, `Gaurire\*.mpr` and `3d_model\*.dxf` and returns one
  report: errors, warnings and notes in Russian, for the shop. Exit code
  0 clean, 1 warnings, 2 errors; `--json` for scripts. The rules and what
  they found on order 1863-A are in
  [Docs/order-check-pipeline.md](Docs/order-check-pipeline.md).
  - `check_banding.py`: the banding marks in the programs against the cut
    list's `L-1` … `W-2`, read as `gh_brep2mpr` lays them down; the general
    list against the per-material lists; each mark's place and length.
  - `check_model.py`: the model's bodies against the cut list (material,
    name, size, count), their bores against the programs, coaxial pairs of
    fittings, overlapping bodies. The `Banding` / `BandType` XDATA is read
    as `gh_brep2mpr` reads `BAND` / `BANDTYPE` and compared with the cut
    list and, through the panel's plane (`Bbox` XDATA), with the programs'
    banding marks. A thin panel sunk into another stands in a groove only
    if the other body is empty there and its program saws that groove
    (`<109 Nuten>`, placed by the program's bores).
  - `dwg_dump.py`: a DXF read without Rhino — `dxf2mpr`'s ACIS reader plus
    the XDATA, and a triangle mesh for the 3D view (`mapbox-earcut`). A DWG
    goes through LibreDWG's `dwgread`. `rhino_dump.py` stays as the
    fallback inside a running Rhino 8.
- **The check in a browser.** `check_order_ui.py` (desktop shortcut from
  `make_desktop_shortcut.ps1`, or `check_order_ui.cmd`) serves a page on
  this computer only: pick the order folder, read the findings by part or
  by check. A 3D view of the model sits above the list at a fixed height
  (drag the splitter), with layers to hide, the banded edges drawn on, and
  an **assembly scheme**: the parts exploded apart in their assembly order,
  coloured by material and labelled with their cut-list numbers, one window
  per module (`mod-1`, `mod-2` … in the ID) and per drawer (`OpenType`
  `sertar`), exported as a PDF, a window per page.

### Changed

- **`check_mpr.py`: comments and blocks are not machining.** `<101>`,
  `<121>` and `<152>` — the banding marks among them, which sit outside
  the panel on purpose — are skipped, and a macro name with a space in it
  (`<152 \Grafischer Kommentar\>`) is read. The false
  `Block: XA/YA=-10 outside` errors on banded programs are gone.

### Fixed

- **`dxf2mpr.py` reads the solids AutoCAD 2018+ and DWG 2004/2007 write.**
  The `ASM BinaryFile4` signature is recognised, and an ACIS 4.00 binary
  keeps its own field order instead of being converted as ASM 7.
- **`dxf2mpr.py`: bores on one axis no longer join through the part.** A
  bore's patches are folded together only where they touch along the axis,
  as `gh_brep2mpr` does, so marks punched from both faces stay two holes; a
  patch run short of three quarters of a circle (a rounded corner, a slot
  end) is not a bore.
- **`dxf2mpr.py`: a bore ending in another bore read too deep.** Its depth
  came from the spline's control points, which stand off the curve; edges
  are now sampled on the curve itself (lines, arcs, splines by de Boor).

## [0.27.0] — 2026-12-07

### Added

- **`gh_panels2table.py`: cut list lines for the panels with no fitting.**
  Wired as `gh_brep2mpr.py` is, it gives the panels that go from the saw
  straight to the edge bander lines in the same cut list format, numbered on
  from the last ID `gh_brep2mpr.py` gave out (`LAST` in, `NEXT` out). No MPR
  is written; only each part's bounding box, plane, material, name and
  banding are read. Identical pieces share an ID, the banding compared
  either way round.

### Changed

- **`gh_brep2mpr.py`: the panel name is part of the identical-panel test.**
  Two solids of the same shape named differently on `PNAME` — a left and a
  right side — are different panels: each gets its own program, files and
  `ID`, no longer one program with a cut list line per name. A piece of the
  same size kept apart only by its name says so in `INFO`. This can add
  programs and move the IDs of the pieces after them.

## [0.26.0] — 2026-11-27

### Fixed

- **`gh_brep2mpr.py`: grooves landed on the wrong side of their line.**
  `RK="WRKR"` puts the blade on the right of the direction of travel, so a
  groove run towards +X lies on the −Y side of `YA` — the code had it the
  other way round. The back-panel grooves of a cabinet came out 4 mm
  towards the middle of the top and sides. A groove wider than the blade
  now has its upper edge programmed (its left edge for a run towards +Y).
  The 472x420 pair that settled the side first describes two different
  grooves and could not tell it.

### Added

- **`gh_brep2mpr.py`: `GROOVE_RK_KERF` (`"NoWRK"`).** A groove exactly
  `SAW_KERF` wide is sawn in one pass, so it is now programmed down its
  centre line with `RK="NoWRK"` — no side to get wrong. Checked in woodWOP:
  a 4 mm groove at Y 440.5…444.5 written `YA="442.5"` lands there. Wider
  grooves keep `GROOVE_RK`; `""` switches this off.

## [0.25.2] — 2026-11-26

### Changed

- **`gh_brep2mpr.py`: the Length half of a split groove overlaps the Depth
  half by the saw radius.** It runs on past the split point by
  `SAW_DIA / 2` (52 mm), no further than the groove's far end, so the arc
  it leaves sits under the Depth half's full-depth floor and the groove
  keeps one depth where the two operations meet, with no ridge at the
  split. `INFO` notes how far the Length half was carried.

## [0.25.1] — 2026-11-26

### Changed

- **`gh_brep2mpr.py`: `SAW_DIA` is 104 mm**, the real blade, no longer the
  125 mm placeholder. An end of a groove closer than 52 mm to the edge or an
  opening is now sawn Length.

## [0.25.0] — 2026-11-26

Grooves choose Depth or Length per end, from how far each end is from the
edge or the next opening.

### Added

- **`gh_brep2mpr.py`: `SAW_DIA` (125 mm, a placeholder), `EM_DEPTH`
  (`MOD0`) and `EM_LENGTH` (`MOD1`).** Each end of a groove is measured
  along its line to the panel's edge or to an opening in the same face (a
  bore, a pocket, another groove). An end that runs out into one, or is more
  than `SAW_DIA / 2` from it, is sawn Depth. An end closer than that is sawn
  Length, so the blade's overrun does not break out.
- **A groove whose ends disagree is split in half.** Each half is sawn in
  the mode of its own end, and `INFO` notes the split with both distances.

### Changed

- **A groove through the whole piece is written `EM="MOD0"`** (Depth), as
  woodWOP's own export does, no longer `MOD2`.
- **A blind groove far from every edge is written `MOD0`**, no longer
  always `MOD1`.

## [0.24.0] — 2026-11-26

The machine now has a router: one Ø20 bit, tool 1, for pockets and shaped
outlines.

### Added

- **`gh_brep2mpr.py`: `ROUTER_TOOL` (`"1"`) and `ROUTER_DIA` (20 mm).** One
  place for the router bit. Pockets and the outline both name it, and its
  diameter sets what can be milled: `POCKET_MIN` now follows `ROUTER_DIA`,
  so an opening has to be wider than the bit to become a pocket.
- **INFO notes the corners the bit rounds off.** It leaves R10 in every
  inside corner. A pocket with sharp corners or a corner radius under R10 is
  noted, and so is a routed outline with sharp inside corners or inward arcs
  tighter than R10: "the outline has 1 sharp inside corner - the 20 mm
  router leaves R10 there". Outside corners are not counted.
- `CONTOUR_RK` (`"WRKR"`), `CONTOUR_OVERCUT` (0) and `CONTOUR_FEED`
  (`STANDARD`) for the outline cut.

### Changed

- **Shaped outlines are routed.** `CONTOUR` is on by default. The
  `<105 \Konturfraesen\` block now names `TNO="1"`. It used to name no tool,
  which woodWOP flags as an error. The tool runs on the waste side of the
  counter-clockwise outline (`RK="WRKR"`, was `NoWRK`, which put the tool on
  the line), right through (`ZA` = thickness + `CONTOUR_OVERCUT`, was `@0`),
  with `F_="STANDARD"` (was `0`) and `AB="0"`.
- **Pockets are cut with tool 1**, `T_="1"`, no longer `104`.

### Tested

- With Rhino and Grasshopper stubbed out: an L-shaped 600 × 300 outline gives
  one sharp inside corner whichever way it is walked; an R5 inside fillet is
  listed, an R30 outer round corner is not. The `<105>` block comes out with
  `TNO="1"`, `RK="WRKR"`, `ZA="18"`. A pocket with R0 or R6 corners is noted,
  R10 and R15 are not, and a pocket's `T_` is `1`. The INFO texts format.
- Not run in Grasshopper or on the machine. **`ZA` is unverified**: no woodWOP
  export of a routed outline was available. If woodWOP reads `ZA` as a
  height above the underside, `ZA="18"` puts the bit at the top face and it
  cuts air. Open the first routed program in woodWOP and check it.

## [0.23.0] — 2026-11-26

Pockets for the router, grooves kept off the gripped edge, and two more
Grasshopper components.

### Added

- **`gh_brep2mpr.py`: pockets, `<112 \Tasche\`.** Big openings are no longer
  left as geometry:
  - a round opening along Z wider than `POCKET_MIN` (20 mm) is a round
    pocket (`FO="1"`, `RD` the radius). Exception: a size the vertical array
    carries, such as the 35 mm hinge cup, stays a bore;
  - a rectangle, sharp or round cornered, whose short side is over
    `POCKET_MIN` and that runs out to no edge is a rectangular pocket
    (`FO="0"`, `LA × BR`, `RD` the corner radius). A dead-end one is read off
    its floor, a through one off the matching holes in both faces.

  `XA/YA` is the centre and `TI` the depth from the face it is cut from (the
  thickness for a through pocket). The block is laid out as woodWOP 9.0.152
  writes it, after `Examples/Pocket circle.mpr` and
  `Examples/Pocket rectangle.mpr`. The router is `POCKET_TOOL` (`"104"`),
  with `POCKET_FEED` and `POCKET_XY` (step-over). Pockets go through the
  setup planner like bores: one in the underside needs the piece turned
  over, a through one can be cut either way up. INFO notes sharp corners,
  where the router leaves its own radius. A narrower rectangle is still a
  groove for the saw, and so is a slot that runs out to an edge.
  `POCKET = False` switches it off.
- **`gh_brep2mpr.py`: `GROOVE_MIN_Y` (50 mm).** The gripper holds the lower
  edge (Y = 0), so a groove along X whose near side is closer than this to
  that edge is placed with the piece the other way round: turned end for end
  for a groove in the face, or turned over the other way for one in the
  underside. It then sits as far from the top edge instead. No new turn is
  involved: the existing four placements already swap the top and lower
  edges. The rule ranks after reaching every bore and before the grip, and
  of two setups a groove goes to the one that keeps it clear. When no plan
  keeps it clear (grooves near both edges, a narrow panel), it is cut where
  it is and INFO says why. `0` switches it off.
- **`Tools/gh_brep2holes.py`**: a Grasshopper Script component, raw Brep in,
  the outline of every cut out. Every hole, groove, pocket and cut-out comes
  back as a curve projected onto the face it was cut from (`C`), with its
  depth alongside it (`D`). The curves are left where the solid is, and
  nothing about the machine is involved.
- **`Tools/gh_takebycount.py`**: a Grasshopper Script component that reads
  list `A` as counts over list `B` and returns, per count, the value of the
  block it takes. Mismatched lengths, blocks that straddle two values and
  items that are not whole numbers are named in `INFO`.
- **Examples:** the woodWOP 9.0.152 pocket references `Examples/Pocket.mpr`,
  `Pocket circle.mpr` and `Pocket rectangle.mpr`. Also the Comoda 03 model
  (`Examples/CAD-models/Comoda 03.stp`) with the 25 programs converted from
  it, and three earlier `gh_brep2mpr.py` outputs. All are listed in
  [MANIFEST.md](MANIFEST.md).

### Changed

- **Cylinder patches that are not a whole circle are no longer bores.** A
  rounded pocket corner, a round outer corner of the part or the end of a
  slot was read as a drilling. A run of patches now has to sweep at least
  270° round its axis. The two halves of a bore split along its length add
  up to a whole circle.
- **The grip check counts pockets as material lost**, as it did round
  openings over `MAX_DIA`. Bores that are drilled still do not count.

### Tested

- The setup planner with Rhino stubbed out, on a 600 × 300 panel. A groove
  in the face at Y 20 comes out turned end for end at Y 276, and one in the
  underside at Y 20 comes out turned over at Y 276. A groove at Y 200 is left
  as modelled. Grooves at Y 20 and Y 276 together leave one near the edge,
  with the INFO note. With `GROOVE_MIN_Y = 0` nothing changes.
- The script parses. Not run in Grasshopper: pocket recognition, the groove
  rule on real solids, `gh_brep2holes.py` and `gh_takebycount.py`.

## [0.22.0] — 2026-11-23

File names that say `face` and `back`, grooves that stay inside their line,
and an underside groove that stays with its bores.

### Changed

- **`gh_brep2mpr.py`: file names say `face` and `back`** instead of `Y` and
  `Z`: `<ID>_<face|back>_x<quantity>_<Lungime>x<Latime>.mpr`, so
  `1MM_back_x1_480x232.mpr` (was `1MM_Z_…`). `back` is still the piece face
  up as modelled, the `B` setup; `face` is turned over, `F`. Only the label
  changed. Anything downstream that matches on `_Z_`/`_Y_` must follow.
- **`gh_brep2mpr.py`: a groove now stops at its end points.** `<109 \Nuten\`
  is written with `EM="MOD1"` (woodWOP's insert mode *length*) instead of
  `MOD0` (*depth*). `MOD0` reached full depth at `XA/YA` and `XE/YE`, so the
  blade's arc ran past both ends of the line. `MOD1` keeps the whole blade
  between them. That includes the end of a groove that runs out to an edge,
  which therefore no longer reaches full depth right at the edge. A groove
  through the whole piece keeps `MOD2` (*length + safety distance*). Only
  the mode changed; the coordinates are the same.

### Fixed

- **A groove and the bores beside it no longer split into two programs.**
  `face_normal` in [gh_brep2mpr.py](Tools/gh_brep2mpr.py) and
  `gh_brep2holes.py` reversed the normal for
  `OrientationIsReversed`, but `BrepFace.NormalAt` already honours that
  flag — so every reversed face came out pointing into the material. Bores
  are classified by their Z extent and were right; a groove floor is
  classified by its normal, so a groove in the underside of a reversed-face
  solid read as one in the top and landed in the B program while its bores
  went to F (`8A_back` with the groove, `8A_face` with the bores, for a lid
  that has both on one face). The normal is now used as `NormalAt` gives it.
  The outline's top/bottom face pick, which also reads the normal's sign, is
  fixed with it.

### Tested

- In Rhino 8, a 1011×530×18 panel with a 4 mm groove and six Ø8 bores all in
  its underside, made by Boolean difference (groove floor reversed): before,
  two programs (B: groove, F: bores); after, one (F: groove and bores).
  `gh_brep2holes.py` was changed the same way but not re-run.
- In woodWOP, the `EM="MOD1"` grooves of the Comoda 03 model
  stop inside their line, as intended.

## [0.21.0] — 2026-11-04

A map from programs back to the input solids, and banding marks that stand
out.

### Added

- **`gh_brep2mpr.py`: `MAP` output.** One branch per program, in ID order
  (`{0}` is ID 1), holding the input indices of the solids that program
  covers — the converted one first, then the identical copies folded into
  it. The index is the solid's place in the flattened `B`, empty items
  included, so List Item on the flattened input picks it out. A piece that
  failed to convert keeps its branch. Add the output to the Script
  component by hand.

### Changed

- **Banding marks are red and 20 mm thick** (were blue, 10 mm), set by the
  new `BAND_RGB` and `BAND_WIDTH`. Position, gap and block are unchanged.

### Tested

- The script parses. `MAP` not yet run in Grasshopper.

## [0.20.0] — 2026-10-23

The grain comes from each panel's own plane: `DIR` is gone.

### Removed

- **`gh_brep2mpr.py`: `DIR`.** Delete the input from the Script component;
  a leftover wire is ignored. The unused `as_bool` helper went with it.

### Changed

- **The grain runs along `PLN`'s Y axis.** Y along the long side — the
  program's X — and the piece runs along the grain; Y along the short side
  and it is laid across it, its sizes swapping in the cut list and the file
  name exactly as `DIR` `True` did. The long side is the one the program
  puts on X. As with the banding, only the axes are read, and they have to
  lie square with the panel within `BAND_ANGLE_TOL` (1°).
- **`PLN` is now wanted for every part**, not only banded ones. A part with
  no plane, something that is not a plane, or a plane off the panel's
  thickness or sides is taken along the grain, with a `WARNING` in `INFO`;
  `PLN` not wired at all gives one `WARNING` for the whole run.

### Tested

- `grain_along` run outside Grasshopper on 480 × 232 and 232 × 480 boxes
  with the Y axis along X, along Y, reversed, at 45° and missing. The script
  parses. Not yet run on real Breps in Grasshopper.

## [0.19.0] — 2026-10-19

New file names, `1MM_Z_x1_480x232.mpr` in place of `MM-1_480x232-B_1.mpr`:
the model's code now follows the number, in the cut list too, and the sizes
are written in the cut list's order. `DIR` is read the other way round.

### Changed

- **`gh_brep2mpr.py`: file names** are
  `<ID>_<Y|Z>_x<quantity>_<Lungime>x<Latime>.mpr`. The facing mark is `Z`
  for the old `B` (face up, the operator sees the back) and `Y` for the old
  `F` (turned over). The setups and `INFO` still call them `B` and `F`.
- **The model's code is a suffix:** `2471-MM-fitting.3dm` on `FILE` gives
  `1MM`, `2MM` … in `NAME`, in `TABLE`'s `ID` and in `INFO`, instead of
  `MM-1`. The `ID_SEP` setting is removed. An `ID` wired on `ID` is still
  used as given. Cut lists from 0.18.0 carry `MM-1`-style IDs and no longer
  match newly written files.
- **`DIR` is inverted:** `False`, or unwired, means the first dimension runs
  along the grain; `True` means the piece is laid across it. This matches
  how `DIR` arrives from the definition.

### Fixed

- **`NAME` and `TABLE` gave the sizes in a different order** for a piece
  laid across the grain: the cut list put the grain-wise side first, but the
  file name always put the program's X first. Both now take them from one
  helper, `grain_size`, so a file and its cut list line read the same. The
  program itself is unchanged and still runs the long side along X.

### Changed (docs only)

- `gh_cutlist2json.py` and `gh_name2zpl.py`: docstring examples use the new
  names. `gh_cutlist2json.py` already wrote a non-numeric ID such as `1MM`
  into `Nr.` as text.

### Tested

- `file_name`, `table_row` and `grain_size` run outside Grasshopper on a
  480 × 232 panel with the grain both ways, and on `1A_Z_x1_600x300`. Both
  scripts parse. Not yet run on real Breps in Grasshopper.

## [0.18.0] — 2026-10-16

Programs can carry the model's prefix: `MM-1_480x232-B_1.mpr` in place of
`1_480x232-B_1.mpr`, and `MM-1` in the cut list.

### Added

- **`gh_brep2mpr.py`: `FILE`**, an optional str input (Item access) for the
  input file's name or path, in the form `OrderNumber-ModelPrefix-fitting`.
  The folder and extension are dropped and the second part, after cleaning
  for a file name, goes before every program number, joined by the new
  setting `ID_SEP` (`-`). So `2471-MM-fitting.3dm` gives `MM-1`, `MM-2` …
  in `NAME` and in `TABLE`'s `ID`, and `INFO` names the prefix it used. A
  name without three parts gives a `WARNING` and plain numbers. With `FILE`
  unwired the IDs are plain numbers as before. An `ID` wired on `ID` isn't
  prefixed. The name has to come in on `FILE`, because ShapeDiver doesn't
  let the script read it from the Rhino document.

### Changed

- **The cut list:** `gh_cutlist2json.py` writes a prefixed ID into `Nr.` as
  text, as it already did for any ID that isn't a whole number. Only its
  docstring changed.

### Tested

- `gh_brep2mpr.py` run with Rhino and Grasshopper stubbed, with `B` left
  empty, on these `FILE` values: unwired, a bare name, a name with an
  extension, a Windows path, a POSIX path with a space in the prefix,
  `Noptiera-1.dxf`, an empty prefix, and an empty string. Also checked
  `file_name` and `table_row` on a prefixed ID.
- A `TABLE` with `MM-` IDs run through `gh_cutlist2json.py` and
  `gh_json2xlsx.py`: `Nr.` reads `MM-1`, `MM-2`, `MM-12` and `MM-3`, and
  the blocks and edge cells are unchanged. Not yet run on real Breps in
  Grasshopper.

## [0.17.0] — 2026-10-16

Two more ways to write the cut list's `.xlsx`: one workbook with a single
cell per edge, and a workbook per material.

### Added

- **`gh_json2xlsx_short.py`**, a Grasshopper component with the inputs and
  outputs of `gh_json2xlsx.py`. It writes the same sheet without each edge's
  second and third cells (*Обозначение*, *Толщина*): `Nr. | Lungime |
  Latime | cant. | L-1 | L-2 | W-1 | W-2 | COMENTARII`, columns `A:I`. The
  band row, outlines and merges move with the columns. A sheet that isn't
  the 17-column `A:Q` layout gives no parts and an error.
- **`gh_json2xlsx_split.py`**, a Grasshopper component that writes one
  workbook per block of the JSON. Each has the title row and then that
  material's block moved up to row 3, full `A:Q` layout. `PATH`, `TEXT` and
  `NAME` come as a branch per workbook, `{0}` `{1}` …, in block order.
  `NAME` is `PROJECT - MATERIAL`, and a repeated name gets ` (2)`, ` (3)`.
  `INFO` gives a line per workbook.
- Both carry `gh_json2xlsx.py`'s `.xlsx` code unchanged, so each one runs on
  its own in a Script component. A fix to that code has to be copied into
  all three.

### Tested

- Outside Grasshopper with its types stubbed, on
  `Examples/CutList/sample_cutlist.json`. Every cell kept was compared with
  the full workbook from `gh_json2xlsx.py` for value, bold, fill, alignment
  and all four borders. The three per-material workbooks match their rows
  exactly. The short workbook matches too, except column `H`, which now
  closes the edges' outline and takes the medium right line `P` had.
- All four workbooks opened in Excel and each printed on one landscape
  page. Not yet run on ShapeDiver, and it isn't known whether its archive
  download takes a tree of several workbooks.

## [0.16.0] — 2026-10-16

The cut list reaches Excel without the macro: `Tools/gh_json2xlsx.py` turns
the JSON into the parts of an `.xlsx`, for ShapeDiver's archive download to
zip into a workbook that opens ready to print. Categories that share a
material now share a block.

### Added

- **`gh_json2xlsx.py`**, a Grasshopper component wired after
  `gh_cutlist2json.py`. `JSON` in; out `PATH` and `TEXT`, the six files an
  `.xlsx` is made of (`[Content_Types].xml`, `_rels/.rels`,
  `xl/workbook.xml`, `xl/_rels/workbook.xml.rels`, `xl/styles.xml`,
  `xl/worksheets/sheet1.xml`) as paths and texts side by side, and `NAME`,
  the archive's name without extension. Zipped at the root of the archive and
  named `.xlsx`, they open in Excel as the sheet `CutListImport.bas` builds:
  values, text kept as text, widths and taller rows, fills, fonts,
  alignment, thin rules and medium outlines, merges, landscape A4 one page
  wide. A JSON that is not `gh_cutlist2json`'s, or a newer version, gives no
  parts and an error.
- `Examples/CutList/sample_cutlist.xml`, a short hand-written Excel 2003 XML
  Spreadsheet of the cut list layout.

### Changed

- **Categories that print the same material share one block** in the cut
  list sheet, where the first of them stands on `CAT`, lines in program
  order; `INFO` names the categories it joined. A category missing from
  `CAT`, or one with an empty material name, keeps a block of its own.
- **JSON:** each entry of `sections` carries `categories`, a list, in place
  of `category`. The `sheet` half, the one `CutListImport.bas` reads, is
  unchanged, and so is `version`. `Examples/CutList/sample_cutlist.json`
  updated to match.

### Tested

- Outside Grasshopper with its types stubbed: merging for shared, distinct
  and empty material names and for a stray category named like a material;
  the sample's sheet regenerated identical.
- The `.xlsx` for a 15-line cut list opened in Excel and compared cell by
  cell with the workbook the macro built from the same data: 473 of 475
  checks match — the two left are empty rows above a block, 15 pt where
  Excel makes them 15.75 after the macro. Names with `& < > "`, Romanian
  and Cyrillic letters, `1/2` and a text ID `106F` come through as text,
  `582,5` as the number 582.5. Archives with the parts in a folder, without
  `[Content_Types].xml`, or with one text repeated under all six paths are
  refused by Excel — the last is what a joined `TEXT` list gives, and the
  component's notes say so. Ran on ShapeDiver with the parts still on
  `gh_cutlist2json.py`; not yet run there as its own component.

## [0.15.0] — 2026-10-16

Banding materials: `Tools/gh_brep2mpr.py` names what each banded edge is
banded with, and the Excel cut list carries it. Programs are numbered from 1.

### Added

- **`BANDTYPE` and `BAND_MAP`** on `gh_brep2mpr.py`, both optional.
  `BANDTYPE` is one code per side per part (`1221`, `0111` …), in `BAND`'s
  order — bottom, left, top, right of the plane; `BAND_MAP` names what each
  one-character code stands for (`ABS 22/0.5=0`, `ABS 22/1=1` …, split at the
  last `=`). Only the sides `BAND` bands are read, so `0` is a material code
  like any other; `BAND` alone still says where the banding is.
- Each material is hung on the same world side as its mark and goes through
  the same turns, so it names the edge the mark is on in every setup. `INFO`
  adds it to the marks — `banding marked on the lower edge (ABS 22/1)` — and
  a note per part says which side got which material.
- `TABLE` has four more columns, `L-1;L-2;W-1;W-2`: the materials of the two
  edges along `Lungime` and the two along `Latime`, as the first program
  lies. The first six columns are where they were.
- `gh_cutlist2json.py` reads those columns and fills each edge's three cells
  as the cutting software's Excel import reads them (columns 5–16): *Наим.*
  and *Обозначение* the material, *Толщина* the number after its last `/`
  (`ABS 22/0.5` → 0.5). The JSON's `edges` hold the same three values.
- Setting `FIRST_ID = 1`, where the program count starts.

### Changed

- **Programs are numbered from 1, not 0.** File names and the cut list's
  `ID` start at `1_…`; a project converted before this comes out one number
  higher. IDs wired on `ID` are unchanged.
- **The cut list's `ID` is always the file name's.** With IDs wired on `ID`
  it used to carry the running number instead.
- **`Nr.` in the Excel sheet is the program `ID`** rather than a count of
  the block's rows, so a row leads straight to its `.mpr`. Lines of one
  program share it, a text ID stays text, and a line with no ID gets an empty
  `Nr.`.
- Two solids of one shape banded with different materials are now two pieces,
  as with `MAT`; `INFO` says so when it keeps them apart.
- `Examples/CutList/sample_cutlist.json` regenerated: IDs from 1, banding on
  six lines.

### Unchanged

- With or without `BANDTYPE`, the marks, setups, macros and `.mpr` text are
  the same. Unreadable banding codes — a code not on `BAND_MAP`, a type that
  is not four codes, a banded part with no type — leave those materials out
  with a `WARNING` and still write the marks.

### Tested

- Both components with Grasshopper stubbed: `BAND_MAP` parsing and its
  warnings, `BANDTYPE` read against `BAND` (codes under a 0 ignored, unmapped
  and lost-zero codes reported), each material landing on the same edge as
  its mark for every subset of sides in all eight placements, the `.mpr`
  byte-identical with and without materials, the cut list cells, thickness
  read from `22/0.5` and `2/0,8 mm` and left empty for a name without one,
  old six-column cut lists, programs numbered from 1, wired IDs reaching the
  cut list, and `Nr.` across blocks. Not yet run in Rhino or through the
  cutting software's import.

## [0.14.0] — 2026-10-16

The cut list goes to Excel: `Tools/gh_cutlist2json.py` lays it out as the
shop's Excel cut lists are, and `Tools/CutListImport.bas` builds the sheet.

### Added

- **`gh_cutlist2json.py`**, a Grasshopper component. `TABLE` from
  `gh_brep2mpr.py` (or the CSV as text), `CAT` and `MATERIAL` — the exact
  material name for each category — and `PROJECT` in; one JSON out, no file
  written. The layout follows *1. Mobilier birou copii str. Victoriei 8.xlsx*:
  the project name across A:Q, then a block per material in `CAT`'s order,
  two empty rows apart — `Material: <name>` and `COMENTARII`, the header row
  `Nr. | Lungime (L) | Latime (W) | cant. | L-1 | L-2 | W-1 | W-2` (three cells
  per edge), then one row per cut list line with the sizes and quantity
  unchanged and the panel name as its comment. The program `ID` is kept in
  the data. The JSON carries the data by material (`sections`, readable by
  Power Query) and the same rows placed on the grid with their styles,
  outlines, merges, widths and page setup (`sheet`).
- **The component refuses Item access.** On Item access Grasshopper runs a
  script once per item, which turned a 15-line cut list into 15 one-line
  JSON documents that did not import. If `TABLE`, `CAT` or `MATERIAL` is on
  Item access the component now turns red, names which, and gives no JSON.
- **`CutListImport.bas`**, an Excel VBA module: `ImportCutList` builds the
  sheet in a new workbook, `ImportCutListHere` on a new sheet of the open
  one. Text stays text, UTF-8 is read as UTF-8, and a file that is not a cut
  list — or holds several, one after another — is turned away with the
  reason. Its own JSON reader; Windows Excel only.
- `Examples/CutList/sample_cutlist.json`, a small cut list to try the importer
  on.

### Known limits

- The edge columns `L-1` … `W-2` stay empty: the cut list carries no banding
  (filled since 0.15.0).
- Where the reference workbook is uneven — the fill of its first material row
  stopping at column J, a few stray medium lines — the generated sheet keeps
  one even pattern instead.

### Tested

- The component with Grasshopper stubbed, on a sample cut list and on the
  15 lines of the Comoda test: blocks, numbering, warnings for unnamed and
  unused categories, unreadable lines, a reordered header, a byte order mark,
  and the Item-access error on each of the three inputs.
- The JSON rebuilt into an `.xlsx` with openpyxl and compared cell by cell
  with the reference: the borders drawn, fills and alignment agree except
  where the reference itself is uneven.
- The importer's JSON reader, carried over to VBScript and run under
  `cscript` against Python's reading of the same files — escapes, surrogate
  pairs, exponents, diacritics, and four broken files, each refused at the
  right character. The import itself was run in Excel by the user, on the
  regenerated Comoda cut list.

## [0.13.0] — 2026-10-16

`Tools/gh_brep2mpr.py` names setups from the operator's side, drills marks
the way the machine's woodWOP can, and carries each panel's name into the
cut list.

### Changed

- **The `-F` / `-B` in a file name are swapped: they now name the side the
  operator sees.** The head works the face that is up, so the operator faces
  the other one: a piece face up as modelled is now `-B`, one turned over is
  `-F`. Only the letters move — placement, the setups chosen and their order
  are unchanged. `INFO` uses the same letters. **A part converted before
  this comes out under the other letter**; programs already written keep
  their old names.
- **Center punch is off.** The woodWOP on the machine predates
  `BM="CP"`, so `PUNCH_DEPTH` is now `0` and a mark under 1 mm deep is
  drilled like any dead-end bore, `BM="LS"` — *slow-fast to depth* — to its
  modelled depth. `BM_PUNCH` stays; set `PUNCH_DEPTH = 1.0` again once the
  machine runs woodWOP 9.
- `TABLE` has a sixth column, `Denumire`:
  `Material;ID;Lungime;Latime;Cantitate;Denumire`. The first five are where
  they were.

### Added

- **`PNAME`, the panel name per part** — a plain list like `DIR` and `MAT`,
  optional, written to `Denumire` as given (a `;` or line break becomes a
  space). The name is not part of the identical-panel test, so copies of one
  shape still share a program; where they carry different names, the program
  gets a cut list line per name, each with that name's quantity and the same
  `ID`, and the lines of one `ID` add up to the total in the file name.
  `INFO` lists a program's names and names each folded-in copy. A `PNAME`
  list of the wrong length is reported as `DIR` and `MAT` are.

### Removed

- From `Tools/README.md`, the note about 80 mm banding marks on small panels,
  left over from before 0.12.2.

## [0.12.2] — 2026-10-15

`Tools/gh_brep2mpr.py` draws the banding marks as woodWOP draws them.

### Changed

- **A banded edge is now a blue line just outside it.** Each mark is
  `_hline1.ply`, 10 mm thick (`WIDTH="10"`), 10 mm outside its edge and the
  edge's full length, in place of the 80 mm `_s0.ply` square near it. The
  layout is copied field for field from a woodWOP 9.0.152 save,
  `Examples/Banding/0_330x163-B_1_banding-correct.mpr`: the line is carried
  in the comment (`LOCAL="1"`, `STARTLOCAL … ENDLOCAL`), so woodWOP needs no
  polygon file; `BR` is twice the edge and `HE` is `0`; the positions are
  plain numbers, the far ones written as a sum (`330+10`); each comment is
  named `Banding lower`, `left`, `upper` or `right`; and the block and its
  comments carry woodWOP's `AX`…`KO` fields, `ORI` numbering on from the
  macros and a separator line after each. Marks are written lower, left,
  upper, right. The upper edge is not in any example and is the lower one
  mirrored.
- Settings: `BAND_SIZE` is gone; `BAND_WIDTH = 10.0`, `BAND_GAP = 10.0` and
  `BAND_LOCAL` are new, and `BAND_MARKS` holds each edge's `MNM`, corner,
  run and angle.

### Removed

- The `INFO` note that a mark reaches past the middle of a small panel — a
  line along the edge cannot.

### Added

- `Examples/Banding/0_330x163-B_1_banding-correct.mpr`, the reference; the
  same part as written before the fix, `…-wrong.mpr`; and
  `6_290x114-F_1_banding.mpr`, an earlier layout with the lines inside the
  panel.

## [0.12.1] — 2026-10-15

`Tools/gh_brep2mpr.py` reads `BAND` patterns in the shop's order.

### Fixed

- **Banding patterns are read bottom, left, top, right.** On the part's
  plane seen down its Z axis (X right, Y away), clockwise from the bottom:
  character 1 is the bottom side (lowest Y), 2 the left (lowest X), 3 the
  top, 4 the right. 0.12.0 read them left, top, right, bottom, so every
  pattern marked the wrong edges — `1000` the left side instead of the
  bottom. `BAND_SIDES` now holds the new order; the directions of the sides
  and everything after them are unchanged. **Patterns written for 0.12.0
  need re-entering** — all of them but `0000` and `1111`.

## [0.12.0] — 2026-10-15

`Tools/gh_brep2mpr.py` marks the banded edges of each piece on its programs,
for the operator, and turns the marks with the piece.

### Added

- **Edge banding marks.** Two new inputs, both plain lists with one item per
  part: `BAND`, a pattern such as `0011` (text, so leading zeros survive),
  and `PLN`, the part's own plane. The pattern is read on the plane from its
  lower-left corner, clockwise looking down its Z axis: left (along the
  plane's Y), top, right, bottom (along its X). `BAND_SIDES` holds that order.
  Only the plane's axes are read — its origin may be anywhere, so a panel cut
  after its plane was set still reads correctly.
- Each banded edge is written as `<152 \Grafischer Kommentar\` (`_s0.ply`,
  80 × 80, blue) inside one `<121 \Block\` named
  `Graphischer Kommentar Kante`, at the positions and in the layout of the
  shop's own programs: `_BSX/2-40`/`10`, `_BSX/2-40`/`_BSY-60`,
  `10`/`_BSY/2-40`, `_BSX-90`/`_BSY/2-40`, `DP` counting the marks, no
  separator lines inside the block. New settings `BAND_SIDES`,
  `BAND_ANGLE_TOL = 1.0`, `BAND_MARKS`, `BAND_PLY`, `BAND_SIZE`,
  `BAND_BLOCK`.
- `Examples/Banding/` — three of those shop programs, the reference for the
  block.
- `INFO` names the banded edges of every setup, and how the pattern was
  read.

### Changed

- **The marks follow the piece through every setup.** A banded side is
  carried through the same quarter turn and the same setup map as the bores,
  so on a two-setup piece each program marks the edge that is banded in that
  placement. The marks are added after the setups are planned and are not
  among the macros: placement, setups, macros and file names are the same as
  with `BAND` unwired.
- **Banding is part of what makes two pieces the same.** Copies of one shape
  banded on different sides of the solid stay separate programs, and `INFO`
  says that the banding kept them apart. The comparison is by side of the
  solid, not by pattern text, so `1010` read against two planes turned 180°
  apart is the same piece.
- `place()` also returns whether it gave the part the quarter turn, and
  `brep_to_setups()` takes the banded sides and the part's notes.

### Refused rather than guessed

- No marks, and a `WARNING` in `INFO`, for a pattern that is not four 0s and
  1s (`11` — a pattern wired as a number — gets a note that its leading zeros
  were lost), for banding with no plane, and for a plane more than
  `BAND_ANGLE_TOL` out of the panel or off square with its sides.
- A note when a mark reaches past the middle of a panel narrower than about
  180 mm, where it may read as the opposite edge's.
- A `BAND` or `PLN` list of the wrong length is reported, as `DIR` and `MAT`
  are.

### Verification

- Not yet run. The component parses; a Rhino test over 192 generated
  panels, with a marker bore beside each banded side, was stopped before it
  reported, and the user is testing by hand. The first banded programs —
  including one that splits into `F` and `B` — should be opened in woodWOP
  and checked against the model.
- `_s0.ply` is not in the repository, so the look of a mark and the top
  edge's `_BSY-60`, copied as found, are unconfirmed.

## [0.11.0] — 2026-10-12

`Tools/gh_brep2mpr.py` folds identical solids together reliably, and says
why when two pieces of the same size stay apart.

### Fixed

- **Identical solids came out as separate programs.** Five copies of the
  323 × 78 bent-facade piece (`pieces.3dm`) gave `0_…_1` and `1_…_4` —
  byte-identical programs under two numbers. `geometry_key` rounded every
  measurement to a `DUP_TOL` grid and compared the cells. The flat bottom of
  each Ø4.5 side bore reports a bounding box 2.295 mm off the axis, so its
  edge sits at Z = 6.705 — exactly half way between two cells on a 0.01 grid
  — and one copy read 6.705000000000004 and fell into the next one. The
  2.295 is 2.25 × 1.02, so every bore with a radius on a quarter millimetre
  lands on a half step: this was systematic, not bad luck.

### Changed

- **Shapes are compared within `DUP_TOL`, as documented.** `geometry_key`
  keeps raw measurements, and only the vertex count and the count of each
  kind of face are compared exactly, to pick the candidates. The new
  `shape_mismatch` pairs every vertex and face with its closest unused
  counterpart — a bore's axis either way round — and each value may differ
  by up to `DUP_TOL`. The pairing searches a sorted window, so 40 copies of
  the test piece group in 0.1 s.

### Added

- `INFO` line for a piece that is the same size as an earlier one but still
  gets a program of its own: `same size as 0 but not folded into it:`
  followed by the material, the grain, the vertex and face counts, or the
  one measurement that is out, with both values and the gap.

### Verification

Run in Rhino 8 through RhinoCode, with the component file executed unchanged
on Breps imported into a headless document:

- `pieces.3dm` (the five copies from the report): one program ×5 — before,
  ×4 and ×1, matching the files produced in the field. `Pieces.dxf`: ×5.
- A copy moved 1.2 m across the model and one stretched 0.003 mm fold in; a
  copy stretched 0.03 mm and one mirrored end for end do not, the mirrored
  one with a note naming the vertex that has no match.
- The same solid in another material, or along the grain instead of across,
  stays apart with a note saying so; the 3dm piece against its DXF
  round-trip (22 faces against 31) is reported by its face counts.

## [0.10.0] — 2026-10-09

`Tools/gh_brep2mpr.py` places each piece so the machine can hold it, drills
through bores slow-fast-slow, and stops writing contour milling the machine
cannot do.

### Added

- **Placement for the gripper.** The machine grips the piece by its edges and
  corners, ranked in `GRIP_ZONES` as seen from the piece's back: lower-right
  corner, right edge, upper-right corner, lower edge, lower-left corner,
  upper-left corner, left edge, upper edge — right being X = 0 in the
  program. Each zone is measured on the solid with `Brep.IsPointInside`, as
  the share of it where the panel is there through its whole thickness, so
  cut corners, rebates and pockets from either face all count; drilled bores
  do not. The shares are weighted 128, 64 … down the ranking. New settings
  `GRIP`, `GRIP_ZONES`, `GRIP_CORNER = 100`, `GRIP_EDGE = 40`,
  `GRIP_GRID = 4`, `GRIP_CHECK = 3`, `GRIP_WARN = 0.9`. An open Brep is
  placed by tool access alone, with a note.
- **Turned end for end.** Besides face up (`F`) and turned over about X
  (`B`), each setup may be turned 180° in its own plane — so `B` may also be
  turned over about the short axis. Every bore and groove is tried all four
  ways. A piece with only Ø4.5 holes in its top edge now needs one setup, not
  two.
- **Through bores** are written `BM="LSL"`, woodWOP's *Slow-fast-slow
  through*, with no `TI`, as woodWOP saves them. New setting
  `BM_THRU = "LSL"`; `BM_VERT` is for dead-end bores.
- `INFO` names each setup's placement, how the piece is turned between the
  two, why a second setup was taken for the grip, and any of the first three
  zones under 90 % solid.

### Changed

- **The plan is chosen by reach, then grip, then setup count.** Holding the
  piece outranks the number of setups: the 323 × 78 test piece with an R78
  corner, all reachable face up in one clamping, now comes out as `B` turned
  over about its short axis for the edge bores, then `F` turned end for end
  for the Ø15 — the radius at the upper-left, then the lower-left, instead of
  across the right edge.
- **Of two setups, the better-held one goes first** — it can now be `B`.
  Ties still fall to face up, as modelled.
- **`CONTOUR` is off by default.** A shaped outline is no longer written as
  `]1` + `<105 \Konturfraesen\`: the machine has no router, and woodWOP
  flagged the block (`TNO=""`) as an error. `INFO` now says the piece must
  arrive cut to shape. `CONTOUR = True` restores the old output exactly.
- `place()` also returns the map back to world coordinates, and
  `setup_maps()` takes a `turned` flag. `SETUPS` is replaced by `ORIENTS` and
  `PLANS`.

### Verification

- Offline, with Rhino stubbed and point-in-solid answered by synthetic
  pieces: 12 placement cases — plain panel, a cut corner at each end, a
  rebate, an edge pocket, a blind bore, Ø4.5 in the top edge, the old
  two-setup case (still `F` then `B`), the same with a cut corner, an open
  Brep, a piece modelled along Y.
- The 323 × 78 piece rebuilt from `piece 323x78.dxf` and its MPR: the
  expected sequence above, all nine bores placed; `check_mpr.py` passes both
  programs, which hold boring blocks only.
- A dowel in the X 0 edge and a Ø35 cup hole at the X 0 / Y 0 corner leave a
  piece in one face-up setup.
- Not yet run in Grasshopper or on the machine.

## [0.9.0] — 2026-09-22

Both Grasshopper components pass ShapeDiver's review: neither reads the Rhino
document nor touches the file system.

### Removed

- **`gh_name2zpl.py` writes no file.** The `PATH` and `WRITE` inputs and the
  `FILE` output are gone, with the `os`/`io` code behind them — ShapeDiver
  forbids saving to a local path. `ZPL` is unchanged; save it downstream, as
  UTF-8 with its CRLF kept. Unwire the three parameters in existing
  definitions.
- **`gh_brep2mpr.py` no longer reads `RhinoDoc.ActiveDoc`.** The document's
  tolerance is replaced by a `TOL = 0.001` setting — the value it already
  fell back on — and the "document is not in millimetres" warning is gone
  with it. The model is taken to be in mm.

### Added

- A [ShapeDiver](Tools/README.md#shapediver) section in `Tools/README.md`.

### Verification

- No `RhinoDoc`, `open(`, `os` or `io` left in any `gh_*.py`.
- `gh_name2zpl.py` with Grasshopper stubbed: two names give two whole
  `^XA … ^XZ` labels. `gh_brep2mpr.py`'s drilling and planner checks from
  0.8.0 give the same output.

## [0.8.0] — 2026-09-22

`Tools/gh_brep2mpr.py` punches shallow marks instead of drilling them, and no
longer joins marks on opposite faces into a through bore.

### Added

- **Center punch.** A vertical dead-end bore shallower than `PUNCH_DEPTH`
  (1 mm) is written as `<102 \BohrVert\` with `BM="CP"`, woodWOP's *Center
  punch* mode, which allows for the drill's pointed tip. `TI` stays the depth
  as modelled; deeper bores and through bores keep `BM_VERT`. New settings
  `BM_PUNCH = "CP"` and `PUNCH_DEPTH = 1.0`; `0` turns punching off.
- The vertical array's dead-end bits now include **7 mm**, the punching bit.
- `Examples/WoodWop_export/0_340x252-B_1_Center-punch-mode.mpr` — woodWOP
  9.0.152's own save of the mode, the source for `BM="CP"`; the spec does not
  list it.
- `Examples/CAD-models/320x234.dxf` — a panel with marks on both faces.

### Fixed

- **Marks on opposite faces came out as one through bore.** Cylinder faces
  were joined by axis and diameter alone, from the lowest end to the highest,
  so a 0.5 mm mark on each face at the same X/Y became one 18 mm bore. Faces
  are now joined only where their extents overlap or touch; the two marks
  stay two dead-end bores and the planner gives each its own setup.

### Changed

- `Examples/WoodWop_export/0_472x420-F_1.mpr` renamed
  `0_472x420-F_1_Standard-mode.mpr`, beside its Center-punch counterpart.

### Verification

- The drilling writer on its own: 0.5 mm deep → `BM="CP" TI="0.5"`, exactly
  1 mm → `LS`, 14 mm → `LS`, through → `LS TI="18"`.
- The 320 × 234 part: two marks face up and one on the underside at the same
  X/Y give `F` with two `CP` marks and `B` with the underside mark and the Ø8
  dowels — previously `F` held two `TI="18"` through bores. Confirmed in
  Grasshopper.

## [0.7.0] — 2026-09-09

`Tools/gh_name2zpl.py`, a new Grasshopper component: the panel names become
Code 128 labels and one ZPL file that goes straight to the printer.

### Added

- **`gh_name2zpl.py`.** `NAME` in — the same tree `gh_brep2mpr.py` hands out —
  and `ZPL` out, one string holding a complete `^XA … ^XZ` format per label,
  line endings embedded. `LABEL` is the same labels one by one on `NAME`'s
  paths, for printing only some of them; `PATH` and `WRITE` write the file,
  the same boolean gate the other components use. Standard library only, and
  only `io` and `os`, and only when a file is written.
- **The barcode is the printer's.** `^BC` in auto mode, so subsets, check
  digit and quiet zones are its business and nothing is encoded here by hand.
  The component lays the label out: the name centred on top over the Code 128
  of the same name, everything in millimetres in a settings block and turned
  into dots against `DPI`.
- **The bars are sized to the stock.** The widest module from `MODULE_MAX`
  down to `MODULE_MIN` that fits between the margins, centred on that width.
  It will not go below 2 dots, where a handheld starts to miss: a name too
  long is still written out and `INFO` says by how many dots it would be
  clipped, which on the default 70 × 40 mm stock is about 20 characters —
  roughly what `<ID>_<length>x<width>-<F|B>_<qty>.mpr` comes to.
- **`QTY` becomes `^PQ`**, so a piece needing four labels is four labels and
  one format, repeated by the printer itself.
- **What a name may hold.** Code 128 carries printable ASCII, so a name with
  an accented letter gets no label rather than a wrong one, and `INFO` names
  the characters that did it. `^`, `~` and `\` are ZPL's own controls and are
  written as hex under `^FH`, `_` with them, so they come back off the scanner
  as themselves. The same name twice is printed twice and reported: two pieces
  under one name cannot be told apart at the stack.
- The centred name field ends with `\&`. `^FB` centres only lines it has been
  told are finished, so without the separator a one-line name sits at the left
  margin instead — which is what a ZPL validator reports as *"field block is
  centered but does not end with a line separator"*.

## [0.6.0] — 2026-09-08

`Tools/gh_brep2mpr.py` takes the material and the grain direction beside the
geometry, and returns the cut list along with the programs.

### Added

- **Two per-part inputs, `DIR` and `MAT`.** Plain lists as long as the list of
  parts, read straight through in the order the parts arrive on `B` — unlike
  `ID` and `QTY` there is nothing to match up by branch. `DIR` is the grain
  direction (`True`: the first dimension runs along the grain; `False`: the
  piece is laid 90° across it), taken as a boolean, a number or `"true"` /
  `"false"` as text; `MAT` is free text carried through as given. Either may
  be left unwired — all along the grain, no material named — and a list of
  the wrong length is read as far as it goes and reported in `INFO`.
- **`TABLE`, the cut list**: a header line and then one line per piece,
  `Material;ID;Lungime;Latime;Cantitate`. `ID` is where the piece sits in the
  geometry input, counting from zero, so folded-in copies share the number of
  the first of them; `Lungime` is the dimension along the grain and
  `Cantitate` the same total the file name carries. A part the converter
  throws out still gets a line, sized from its bounding box.
- `column` / `at` read a per-part list, `as_bool` accepts the three shapes a
  Grasshopper boolean arrives in, `table_row` writes one cut-list line and
  `panel_size` sizes a part the planner refused.

### Changed

- **Material and grain join the identical-panel test.** The grouping key is
  now the shape fingerprint together with the material and the direction, so
  the very same solid cut from another board, or laid across the grain, is a
  piece of its own and gets a program of its own.
- `INFO` names the material, and says when a piece is turned across the grain
  and what the cut list therefore reads.
- `DIR` changes the cut list only, never the program — the machine has no
  notion of grain, so the two sizes swap on the sheet while every hole stays
  where the model put it.

## [0.5.0] — 2026-09-08

`Tools/gh_brep2mpr.py` converts a repeated panel once. A nested sheet where
the same part appears twenty times now gives one program named for the total
quantity, instead of twenty identical files that differ only in their `_1`.

### Added

- **Identical solids are folded together.** The whole input is read before
  anything is planned, solids of the same shape are grouped, and only the
  first of each group goes through the planner and the MPR writer. Their
  quantities are added up, so `file_name` writes the total and the existing
  `<ID>_<length>x<width>-<F|B>_<quantity>.mpr` convention carries it with no
  change of form.
- `geometry_key` — the shape fingerprint the grouping runs on: bounding-box
  size, every vertex, and every face with its type and, for a cylinder, its
  radius and axis. Everything is measured from the corner of the part's own
  bounding box and quantised to `DUP_TOL`, so where a solid sits in the model
  does not matter. It touches no part of the converter, so a duplicate costs
  a bounding box and a walk over the vertices rather than a conversion.
- `MERGE_IDENTICAL` (on) and `DUP_TOL` (0.01 mm) join the settings block.
  Off converts every solid separately, as before.
- The report names what was folded in: the surviving `INFO` entry lists the
  copies and says their quantities are in its own, and each copy's branch
  gets a line naming the program that covers it. Where the copies carried
  IDs of their own — the programs are named after the first — `INFO` says so.

### Notes

- **Orientation is deliberately not normalised.** A copy turned end for end
  has its holes at the other end and is a genuinely different program, so it
  is left alone. Only position is factored out.
- `MPR` and `NAME` stay parallel to each other, but a merged copy's branch
  now carries no program — that branch appears in `INFO` only.

### Verification

Not run in Grasshopper; the two new pieces were exercised against stub
geometry outside Rhino, and the file compiles.

- `geometry_key` matches a copy translated across the sheet, ignores the
  order Rhino hands the vertices back in, and separates two panels that
  differ only in one bore's radius or one vertex's position.
- The grouping pass sums quantities (2 + 3 + 1 into one x6), keeps the input
  order of the groups, and collapses to one group per solid with
  `MERGE_IDENTICAL = False`.
- Reading `ID` and `QTY` moved out of the per-part `try` when the loop was
  split in two, and is now guarded on its own, so a bad value still falls
  back to a default instead of stopping the component.

## [0.4.0] — 2026-09-07

`Tools/gh_brep2mpr.py` reads grooves off the solid and writes them as
`<109 \Nuten\`. What the macro actually has to look like was settled against a
woodWOP export of a part this repository also holds as a mesh, which is now
kept as the reference for it.

### Added

- **Groove detection.** A flat rectangular cavity floor lying between the two
  faces becomes a sawn groove. Its short dimension is the width, its long one
  the run, and its height gives the depth. Round-ended slots, pockets and
  free-form cavities are reported and left alone, as before.
- **The grooving saw** joins the machine model: `SAW_KERF` (4 mm blade),
  `SAW_ALONG` (`"X"` — the directions the unit can run), and
  `GROOVE_MAX_WIDTH`, above which a flat cavity is read as a pocket rather
  than a groove. A groove narrower than the blade, or running a direction the
  saw cannot, is reported and left out. `GROOVE` turns the whole thing off.
- Grooves go through the same setup planner as bores. `<109 Nuten>` saws from
  the top face and has no Z reference — MPR 4.x has no below-table sawing
  macro at all, only `<131 UfluBohr>`, `<151 UflurTasche>` and
  `<113 Unterflur-Fraesen>` — so a groove in the underside needs the piece
  turned over exactly as an underside bore does, and rides along with that
  setup when the drilling already calls for one.
- `Tools/check_mpr.py` checks the new macro: `XE`/`YE` inside the part, `TI`
  not sawing through it, `NB` a real width, start and end not the same point.
- `Examples/WoodWop_export/` and `Examples/Meshes/` — the woodWOP program and
  the 3D model of one part, the ground truth for everything below.

### Fixed

- **A groove was written down its middle.** woodWOP programs a groove by one
  of its **edges** and offsets the blade a full `NB` to one side with `RK`;
  the tool wrote the centre line with `RK="NoWRK"`, putting every groove half
  a blade-width out of position. The edge is now programmed and `RK` carries
  the offset, controlled by the new `GROOVE_RK`.
- **A groove that ran out to an edge was routed round.** Such a groove
  notches the face it was sawn into, so that face's outer loop is no longer
  the bounding rectangle and `outline` followed the notch — emitting a
  `<105 Konturfraesen>` that would have cut the panel to the shape of its own
  grooving. `outline` now considers both faces: if either still goes round
  the plain rectangle the part is a rectangle and there is nothing to rout,
  and if neither does, the less interrupted of the two is the outline.
- **The flat bottom of every blind bore was reported as an unconvertible
  cavity.** A loop made only of arcs is a drill bottom and is now passed over
  in silence.
- The obstacle a flip cannot fix is reported first. A groove running the
  wrong direction said it was an underside problem in the turned-over setup;
  the same applied to a bore whose diameter was wrong as well as its face.
  Failures that classify no feature at all now quote X only, which the flip
  leaves alone, so they are worded the same in both setups and reported once.

### Verification

Against `Examples/WoodWop_export/0_472x420-F_1.mpr`, a woodWOP 9.0.152
program, and `Examples/Meshes/472x420.gltf`, the same 472 × 420 × 18 part:

- The mesh decodes into the part frame with the two Ø15 bores at (438, 50)
  and (438, 351) pinning the mapping. Rebuilt as Brep-shaped input, all ten
  bores come out identical to the export — four `BohrHoriz` on `XM`
  including the 27.655 mm depth, six `BohrVert` from Ø5 to Ø15.
- The groove agrees on position, run and side: `XA="75" YA="410" XE="472"
  YE="410" RK="WRKR" EM="MOD0"`, against a modelled floor spanning Y 410…414
  at Z 9. It disagrees on section — the model has 4 mm × 9 deep where the
  woodWOP program says 8 × 7 — which is a difference between those two files,
  not something the converter decides.
- No contour is emitted, matching the export, and no notes about the bore
  bottoms.
- The file name comes out `0_472x420-F_1.mpr`, the export's own name.
- `check_mpr.py` still passes on all 82 production programs and on everything
  generated here. The one finding in `Examples/CAD-models/Noptiera-2.mpr`
  predates this work and is in a hand-built scratch file.

### Notes

- `<109 \Nuten\` is confirmed by the export. The spec is machine-translated
  and calls it `<109 \grooveen\` — "Nuten" with *Nut* → *groove*, the same
  artefact that turns `\Konturfraesen\` into `\Contourfraesen\`.
- The `RK="WRKR"` side convention is confirmed for a run towards **+X**, the
  only direction this saw runs. The +Y case, reachable by setting
  `SAW_ALONG = "XY"`, is derived by rotating that result and is unverified.

## [0.3.0] — 2026-09-07

`Tools/gh_brep2mpr.py` now writes programs the machine can actually run: what
the drilling head is fitted with is modelled explicitly, and a part whose holes
do not all fit in one clamping comes out as more than one program.

### Added

- **A machine model.** One `MACHINE` dict holds what the head carries: the
  vertical array's dead-end bits (35, 20, 15, 10, 8, 5 mm) and through bits
  (7, 5 mm), and the horizontal bits per side — Ø8 in the top edge (Y = `BR`),
  Ø4.5 in the lower edge (Y = 0), both in the left and right edges. A measured
  diameter counts as a listed one within `DIA_TOL` (0.2 mm).
- **Setup planning.** Every bore is tried face up (`F`) and turned over (`B`),
  a 180° flip about the X axis that swaps the top and lower edges and brings
  the underside up. A bore that works only one way forces that setup; one that
  works either way — a through bore, anything in the left or right edge —
  rides along with the first setup already needed, so a part that fits in one
  clamping stays one file. Left and right carry the same bits, so no other
  rotation buys anything and none is used.
  - A piece with Ø8 *and* Ø4.5 holes in its top edge now yields two programs:
    the Ø8 face up, the Ø4.5 written for the flipped piece where they sit in
    the lower edge. Turned back, every hole is where the model put it.
  - A bore reachable in neither setup is named in `INFO` and left out.
    `STRICT = False` writes it anyway, still reported.
  - The contour is cut in the first program only; when a part needs two
    setups and has one, `INFO` warns that a piece cut free in the first setup
    may no longer be held for the second.
- **`NAME` output** — `<ID>_<length>x<width>-<F|B>_<quantity>.mpr`, a tree
  parallel to `MPR`: item *i* of a branch names item *i* of the program tree.
  Duplicate names are caught and reported rather than silently overwriting.
  `EXT` sets the extension.
- **`ID` and `QTY` inputs**, both optional and both wireable either
  branch-for-branch with `B` or as one flat list in part order. With no `ID`
  the branch path is used. The component still runs with only `B` wired.
- Contour outlines are now forced counter-clockwise, so `RI="1"` keeps its
  meaning after a flip mirrors the outline.

### Removed

- **The `LINES` output.** `MPR` is again the only program output, one string
  per program with the line ending inside it (`EOL`, CRLF by default) — as
  asked. Set `EOL` to `\n` if the export path applies CRLF itself.
- **The `FLIP` setting** and the `<131 UfluBohr>` branch. Drilling from below
  is exactly what the setup planner now handles, and it is a machining
  decision per part rather than a global switch.

### Changed

- `emit_hole` is split into `feature` (what the bore is, in a given setup
  frame), `reachable` (can the head do it, and as which bit) and `macro`
  (what to write). The planner calls the first two per setup, so the same
  classification decides the split and the output.
- `place` no longer decides which face ends up on top; it does `LONG_X` and
  the shift onto the zero point only.
- `INFO` now reports per part rather than per program: size, quantity, how
  many files, what each setup drills, and the notes.

### Verification

- Five synthetic parts through the planner, with Rhino stubbed out: a mixed
  part needing both setups, one drilled entirely on its underside (single `B`
  file), one reachable face up in one go, one where nothing is reachable, and
  a plain blank. Coordinates in the `B` files check out by hand — the Ø15
  bottom bore at X=600 Y=100 z 0…4 lands at Y=300, `TI=4`, and the Ø4.5 top
  edge bore at Y=400 lands at `YA=0`, `BM="YP"`, `ZA` mirrored.
- Both programs of the mixed part written out and passed by `check_mpr.py`:
  64 and 42 CRLF, zero bare LF, `!` last.
- Contour winding: an L-shaped outline and its mirror both come out
  counter-clockwise; a plain rectangle still yields no contour.
- `ID`/`QTY` lookup by branch, by flat index, past the end of a branch, and
  with nothing wired.

## [0.2.2] — 2026-09-04

### Fixed

- **ShapeDiver ignored its CRLF setting when exporting the component's
  output.** `MPR` was one string per branch with LF newlines already inside
  it, so an exporter that applies a line ending while joining a *list* of
  lines had nothing to join and wrote the embedded LFs verbatim — producing
  exactly the empty-blank failure of 0.1.1, one layer further out.
  - `MPR` now carries the line ending itself, CRLF by default, set by the new
    `EOL` setting.
  - New `LINES` output: the same program as one line per item with no line
    endings attached, for exporters that join and apply their own ending.
    Use `LINES` with ShapeDiver and `MPR` with anything that writes verbatim;
    using `MPR` with a converting exporter yields CR CR LF, so `EOL` can be
    set to LF for that case.
  - `render_mpr` is now a thin join over the new `mpr_lines`, which is the
    single source of the program text.

### Notes

- The "double space between blocks" seen when copying the output is not in
  the data. Checked byte for byte: neither the generated programs nor the
  production files in `Examples/PAL_8681_SM_Alb_Diamant/` contain a double
  space anywhere. The block separator is a line holding one space, required
  by the format and present in every real woodWOP program — an export path
  that trims trailing whitespace will break the file.

### Verification

- `MPR` output for `Noptiera-1.dxf`'s features: 152 CRLF, zero bare LF, and
  byte-identical to `Examples/CAD-models/MPR/Noptiera-1.mpr`.
- `LINES` holds 153 items, none containing a line ending, and joining them
  with `EOL` reproduces `MPR` exactly.

## [0.2.1] — 2026-09-04

### Changed

- `Tools/gh_brep2mpr.py` now assumes parts already lie flat in the world XY
  plane, thickness along Z, and never rotates anything out of that plane.
  - Dropped the panel-plane detection: the largest-planar-face search, the
    longest-edge search for X, the plane construction and the remapping of
    every point and direction into plane coordinates. Sizes now come straight
    from the world bounding box, and `Rhino.Geometry` is no longer needed at
    all.
  - `ORIENT` is replaced by two independent settings, `LONG_X` (turn the long
    side onto X) and `FLIP` (turn the part over when all vertical drilling
    would come from underneath). Both are rotations about Z or about X by 180
    degrees, so the part stays flat either way.
  - A part that is not lying flat is now reported in `INFO` as a `WARNING`
    naming the offending direction and the resulting `DI`, instead of being
    silently rotated. Correcting it would contradict the layout the
    definition produced, and a wrong `DI` is otherwise easy to miss.

### Verification

- Still renders a program byte-identical to
  `Examples/CAD-models/MPR/Noptiera-1.mpr` from the features `dxf2mpr.py`
  recovers from `Noptiera-1.dxf`.
- New checks: a flat part with X shorter than Y keeps its thickness in Z and
  gets its long side turned onto X; a part fed in standing on edge raises the
  warning rather than being rotated. The earlier checks (turn-over, all four
  horizontal directions, filleted outline, plain rectangle, and the three
  guards) all still pass.

## [0.2.0] — 2026-09-04

### Added

- `Tools/gh_brep2mpr.py` — Grasshopper Script component (Rhino 8, Python 3).
  Takes a data tree of raw Breps, one part per branch, and returns one MPR
  program as text per branch plus a per-part report. Self-contained: paste it
  into a single Script component, nothing needs to be on the module path.
  - Recognises everything from the geometry alone, with no attached data:
    the largest planar face gives the panel plane, its longest straight edge
    gives X, and cylindrical faces become drillings classified by which face
    they break out through.
  - Uses `Surface.TryGetCylinder` and `Curve.TryGetArc` instead of the
    NURBS fitting in `dxf2mpr.py`, so roughly 600 lines of DXF reading and
    ACIS decoding are simply not needed — Rhino already holds the Brep.
  - Same orientation handling as the CLI: laid flat, long side along X,
    turned over when all vertical drilling would come from underneath.
  - Emits text, not files, so the writing step (and its CRLF requirement)
    stays under the definition's control.

### Verification

- Driven with the exact features `dxf2mpr.py` recovers from `Noptiera-1.dxf`,
  the component renders a program **byte-identical** to
  `Examples/CAD-models/MPR/Noptiera-1.mpr`.
- Separately exercised: turn-over of a part drilled only from below; all four
  horizontal drilling directions (`XP`/`XM`/`YP`/`YM`); a filleted outline
  producing a contour with the correct `DS`; a plain rectangle correctly
  producing no contour; and the guards for closed internal bores, bores over
  `MAX_DIA`, and slanted bores.
- The RhinoCommon calls themselves are **not** covered by these tests —
  they were stubbed out. Run the component on one known part and compare
  against the DXF route before trusting it on a batch.

## [0.1.1] — 2026-09-04

### Fixed

- **Generated programs opened in woodWOP as an empty 1500 × 120 × 19 blank
  with no machining.** The files were written with LF line endings; woodWOP
  splits an MPR on CRLF, so the whole program was read as one unparseable
  line and the editor fell back to its default blank without reporting an
  error. All MPR files in `Docs`-adjacent examples — production and
  woodWOP-authored alike — are CRLF. `dxf2mpr.py` now writes CRLF.
- `check_mpr.py` could not see the fault: it read files in text mode, where
  Python normalises line endings. It now reads bytes and rejects LF-only and
  mixed-ending files.

### Changed

- `!` is written immediately after the last block, with no separator line
  before it, as real woodWOP files do.
- Contour element coordinates (`X`, `Y`, `R` of `KP`/`KL`/`KA`) are written
  with four decimals, matching woodWOP's own formatting; `Z`, `KO` and `DS`
  stay plain integers.

### Verification

- `Examples/CAD-models/MPR/Noptiera-1.mpr` is now structurally identical to
  the production file `Examples/PAL_8681_SM_Alb_Diamant/15_1.MPR`: same CRLF
  encoding, same data-head lines, same `WerkStck` block, same `BohrVert`
  parameter names in the same order.
- All 12 regenerated programs pass `check_mpr.py`, which now includes the
  line-ending check.

## [0.1.0] — 2026-09-04

First working DXF → MPR path. Motivated by `Noptiera-1.dxf` refusing to load in
woodWOP DXF-Import.

### Diagnosis

- Established why the DXF exports cannot be imported: model space contains a
  single ACIS `3DSOLID` on layer `PancakeDefault` and **no** 2D drawing
  elements. woodWOP DXF-Import Basic works only on lines, arcs, circles,
  polylines and blocks sorted onto its own layer names
  (`Docs/Bpp50BasicENU.md` §1.2, §3.3), and has no ACIS interpreter. The layer
  name carries no meaning for the converter either. Same cause in
  `Noptiera-2.dxf` (1 solid) and `Test-noptiera.dxf` (9 solids).

### Added

- `Tools/dxf2mpr.py` — batch DXF → woodWOP MPR converter, Python 3.8+,
  standard library only.
  - Reads ACIS solids in both encodings: obfuscated ASCII **SAT** (DXF up to
    AC1024) and binary **SAB/ASM** carried in the `ACDSDATA` section
    (DXF AC1027+), matched to its `3DSOLID` by entity handle.
  - Rebuilds the B-rep (body → lump → shell → face → loop → coedge → edge)
    and recovers cylinders from `cone-surface`, from NURBS `spline-surface`
    patches, and — where the surface is only a back-reference — from the
    circular edges bounding the face.
  - Emits `<100 WerkStck>`, `<102 BohrVert>`, `<131 UfluBohr>`,
    `<103 BohrHoriz>`, `<104 BohrUniv>`, and contour `]n` +
    `<105 Konturfraesen>` for outlines that are not the bounding rectangle.
  - One MPR per ACIS body, so an assembly DXF splits into `<name>_1.mpr` …
    `<name>_n.mpr`.
  - Automatic orientation for parts modelled in assembly position: thinnest
    direction rotated to Z, long side to X, part turned over when all vertical
    drilling would otherwise come from underneath, then moved to the zero
    point. Every move is reported and logged.
  - Second input route for flat DXF on woodWOP layer names
    (`Werkstk_<t>`, `ProcPart_<t>`, `V_Bohr<m>[_<d>]`, `V_Drill…`,
    `H_Bohr_<z>`, `H_Drill_<z>`, `V_Fraes_<z>T<n>`, `V_Trim…`,
    `Geometrie_<z>`, `Geometry_<z>`, `Nest_…`), including LWPOLYLINE bulge
    arcs and contour chaining.
  - CSV report (`--log`), dry run (`-n`), recursion (`-r`), and switches for
    thickness, diameter snapping, drill mode, orientation and output
    extension.
- `Tools/check_mpr.py` — pre-flight validator: file structure, coordinates
  inside the part, `ZA` within the thickness, `TI` not deeper than the part,
  plausible diameters, `Konturfraesen` referencing contour elements that
  exist, `WerkStck` agreeing with the data head.
- `Tools/dxf2mpr.cmd` — Windows drag-and-drop wrapper writing to an `MPR`
  sub-folder next to the dropped files.
- `Tools/README.md` — usage, input/output mapping tables, orientation rules,
  option list and limits.
- `Examples/CAD-models/MPR/` — 11 generated programs plus `convert-log.csv`.
- `MANIFEST.md`, `CHANGELOG.md`.

### Verification

- `check_mpr.py` reports no findings on all 82 production programs in
  `Examples/PAL_8681_SM_Alb_Diamant/` and on all 13 generated programs
  (11 from the example DXFs, 1 from `Noptiera-1.dxfbak`, 1 from a synthetic
  2D-layer DXF exercising all four layer families).
- `Noptiera-1.dxf` → 401 × 261 × 18 mm, 6 × Ø7 through + 6 × Ø8 blind 14 deep.
  All 12 positions and diameters match the hand-built woodWOP 9 program in
  `Examples/Noptiera-1.mpr` exactly. Depths differ there because that program
  was drawn on a 410 × 410 × 19 blank and drills every hole through.
- `Noptiera-2.dxf` (binary SAB) → 401 × 261 × 18 mm, 6 × Ø5 deep 9 +
  6 × Ø8 deep 14, consistent with the geometry read out of the ACIS stream.
- `Test-noptiera.dxf` → 9 parts, all laid flat to 18 mm thickness, 5–16
  macros each.
- **Not yet run on a machine.** The first converted program should be opened
  in woodWOP and dry-run before it cuts.

### Known limitations

- Only cylindrical bores become drilling macros. Countersinks, chamfers,
  spherical and toroidal faces are reported as notes and skipped.
- Cavities modelled as solid pockets or grooves are not converted;
  `<112 Tasche>` and `<109 Grooving>` are never generated. From a solid, only
  the outer outline and the bores are read.
- Feeds, speeds and tool numbers stay at `STANDARD` / woodWOP defaults.
- Binary DXF is rejected with a message rather than parsed.
- Route B does not handle `V_Tasche`, `F_Tasche`, `H_Tasche`, `Uni_Bohr`,
  `U_Bohr`, sawing or clamp/suction-cup layers; those layers are ignored and
  reported.

### Notes

- `DS` (arc direction in contour elements) follows the MPR parser constants in
  `Docs/homag-mpr4x-format-us_compress.md` §4 — `_cc` = 0 counter clockwise
  short, `_cw` = 1 clockwise short, `_CC` = 2 and `_CW` = 3 for the same over
  180°. An earlier reading inferred from `Examples/PAL_8681_SM_Alb_Diamant/15_1.MPR`
  had this reversed; the spec was taken as the authority.
- Output is written LF / cp1252. (Wrong — corrected in 0.1.1.)

## [0.0.1] — 2026-09-03

Initial working set assembled; no tooling yet.

### Added

- `Docs/homag-mpr4x-format-us_compress.md` — HOMAG MPR 4.x format spec
  (9-080-42-7190-D00).
- `Docs/Bpp50BasicENU.md` — WEEKE woodWOP DXF-Import Basic 4.7.4 manual
  (9-882-47-4264 ENU11).
- `Examples/Grasshopper/Noptiera ND01xx_test_suruburi.gh` — the parametric
  model the DXF exports come from.
- `Examples/CAD-models/` — `Noptiera-1` (DXF/DWG/backup), `Noptiera-2`
  (DXF + woodWOP scratch MPR), `Test-noptiera.dxf`.
- `Examples/PAL_8681_SM_Alb_Diamant/` — 82 production MPR programs for one
  18 mm board type, part numbers 15…121 (files dated 2026-07-23).
- `Examples/Model-associated/Test-300x600.{mpr,var,ktrx,png}` — one part in
  every woodWOP-related format.
- `Examples/Noptiera-1.mpr` — hand-built woodWOP 9 program for the same
  drilling pattern.

# -*- coding: utf-8 -*-
r"""
gh_brep2mpr.py -- Grasshopper Script component: raw Brep -> woodWOP MPR text.

Paste the whole file into a Rhino 8 Script component set to **Python 3**.
It is self-contained; nothing else needs to be on the module path.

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
                                            optional: the programs' suffix
    output  MPR    -                        one whole program per setup,
                                            line endings already embedded
    output  NAME   -                        the file name for each program
    output  INFO   -                        one report per part
    output  TABLE  -                        the cut list, one line per piece
    output  MAP    -                        which input pieces each program
                                            covers, one branch per program

MPR and NAME are parallel trees: item *i* of a branch is the program, item *i*
of the same branch in NAME is what to call it. Write MPR out verbatim -- the
line endings are inside the string (CRLF by default). woodWOP splits a program
on CRLF; an LF-only file is read as one unparseable line and opens silently as
an empty default panel.

Takes raw solids with no attached data: the panel size and every drilling are
recognised from the geometry itself.

**Parts are assumed to arrive lying flat in the world XY plane** -- thickness
along Z. Nothing is rotated out of that plane; a part that is not flat is
reported in INFO rather than corrected. **Sizes are read as millimetres**:
the Rhino document is never consulted, so its units are not checked either.

    - the world bounding box gives the panel size
    - the long side of the part is turned to X (LONG_X) -- unless its
      grooves would then run across the saw, when the short side goes on X
      instead (GROOVE_TURN)
    - cylindrical faces become drillings, classified by where they break out:
        along Z, open at the top      -> <102 \BohrVert\
          (dead-end: BM="LS" Slow-fast to depth, marks included;
           through: BM="LSL" Slow-fast-slow through, no TI;
           BM="CP" Center punch for marks is off -- see PUNCH_DEPTH)
        along X or Y, open at an edge -> <103 \BohrHoriz\
        any other angle               -> <104 \BohrUniv\
    - a flat rectangular cavity floor between the two faces becomes a sawn
      groove, <109 \Nuten\
    - a big round or rectangular opening clear of the edges becomes a
      router pocket, <112 \Tasche\
    - an outline that is not the bounding rectangle is routed through: a
      contour ]1 plus <105 \Konturfraesen\, with the router
      (ROUTER_TOOL, ROUTER_DIA mm) outside it. CONTOUR = False leaves it
      out, and the piece must arrive cut to shape

What the machine can actually reach
-----------------------------------
The drilling head cannot do every hole in one clamping, so one part may come
out as more than one program (see MACHINE below):

    - the vertical drill array works from **one side only**, so a hole that
      opens at the underside is reachable only with the piece turned over;
    - the horizontal spindles carry a different bit on each side: the **top
      edge** (Y = BR) drills 8 mm only, the **lower edge** (Y = 0) 4.5 mm
      only, the **left and right edges** (X = 0, X = LA) do both;
    - the grooving saw runs **along X only** and its blade is 4 mm thick, so
      a groove running across the part, or narrower than the blade, cannot be
      cut. <109 \Nuten\ saws from the top face, so a groove in the underside
      needs the piece turned over just as an underside bore does;
    - the gripper holds the **lower edge**, so a groove less than
      GROOVE_MIN_Y (50 mm) from it is sawn with the piece turned the other
      way round, where it sits as far from the top edge instead.

The piece lies with its long side on X (its short side, when only that
puts its grooves along the saw -- GROOVE_TURN), and four ways round: face up
(B) or **turned over about the X axis** (F), and either of them **turned end
for end** -- 180 deg in its own plane. The letter is the side the operator
sees: the tools work the face that is up, so the operator faces the other
one -- with the modelled face up, that is the back. Turning over brings the
underside up and swaps the top and lower edges; turning end for end swaps them too, and
left with right, but keeps the face up. Every bore and groove is tried all
four ways, and at most two setups are used: one face up, one turned over.

So a piece with 8 mm *and* 4.5 mm holes in its top edge comes out as two
programs: the first drills the 8 mm with the piece face up, the second is
written for the flipped piece, where those 4.5 mm holes now sit in the lower
edge. Turn the finished part back and every hole is where the model put it.
A piece with only 4.5 mm holes in its top edge needs no flip at all: turned
end for end, they sit in the lower edge, in one setup.

Anything the machine still cannot reach is reported in INFO and left out of
the program (set STRICT = False to have it written out anyway).

Holding the piece
-----------------
The machine grips the piece at its edges and corners, so of the placements
that reach the bores, the one chosen is the one that holds best by the
panel's real shape: a cut corner, a rebate or a pocket is kept away from
where the gripper holds. Holding comes before the number of setups -- a
piece is turned over and clamped twice rather than held by a cut-away
corner -- and of two setups, the one that holds better goes first, since it
also cuts the outline. Only between placements that hold equally well do
fewer setups win.

The zones are ranked in GRIP_ZONES, lower-right corner first, as the panel
is seen from its back. Each is measured on the solid itself, through the
full thickness, so this needs a closed solid; drilled bores are not counted
as missing material. A zone at the top of the list that is still weak in
the chosen placement is reported in INFO, and so is a second setup taken
for the grip alone.

Identical panels
----------------
Solids of the same shape are converted once. A nested sheet where the same
panel appears twenty times gives one program, not twenty: the copies are
recognised before anything is planned, and their quantities are added up, so
the file comes out named for the total. The copies still get a line in INFO
saying which program covers them.

Two solids count as the same shape when they measure the same from the corner
of their own bounding boxes, within DUP_TOL -- so it does not matter where in
the model they sit. Every vertex and face is paired with its closest
counterpart and may be out by up to DUP_TOL; nothing is rounded to a grid,
where a value on a half step would split identical copies on floating point
noise. Orientation is deliberately not normalised: a copy turned end for end
has its holes at the other end and is a different program. Set
MERGE_IDENTICAL = False to convert every solid separately.

A piece the same size as an earlier one that still gets a program of its own
gets an INFO line saying what kept them apart -- the name, the material,
the grain, or the first vertex or face that differs, with both values.

Folding copies in does not eat any numbers: the programs are numbered by
program, 1, 2, 3 ... -- 1MM, 2MM, 3MM ... with a model suffix, see File
names -- in the order the pieces come in, so the numbering runs on without
gaps however many solids were folded together. A piece with an ID
of its own on ID keeps it -- the ID of the first solid of a group names the
programs, and where the copies carried IDs of their own, INFO says so.

Material and grain direction
----------------------------
PLN and MAT carry the per-part data the geometry does not. Each is a plain
list as long as the list of parts, read in the order the parts arrive on B:

    PLN   the part's own plane: the grain runs along its Y axis. Y along the
          long side -- the program's X -- and the piece runs along the grain;
          Y along the short side and it is laid 90 deg across the grain, so
          its two dimensions swap in the cut list and the file name. Only
          the axes are read, and they have to lie square with the panel's
          sides, within BAND_ANGLE_TOL.
    MAT   interior, base, ... -- free text, carried through as given.

Either may be left unwired: the pieces then all run along the grain, with no
material named, and INFO warns that PLN is missing. A list of the wrong
length is read as far as it goes -- the parts past its end fall back on
those defaults -- and INFO says so. A missing or crooked plane is taken
along the grain too, with a WARNING for that part.

Both take part in the identical-panel test above, and so does the name on
PNAME: two solids of the same shape cut from different material, with the
grain the other way, or named differently, are different pieces and each
gets a program.

Edge banding
------------
BAND and PLN say which edges of each piece are banded, so the operator sees
it in woodWOP. Both are plain lists, one item per part, like PLN and MAT:

    BAND  "0011", "1010", "1000" ... four characters, 1 = banded. Text, so a
          leading zero survives: 0011 wired as a number arrives as 11.
    PLN   the part's own plane, lying in the panel: it says which way round
          the piece is, so the pattern can be read against it.

The pattern is read on the plane as seen looking down its Z axis -- X to
the right, Y away, Z up towards the viewer -- starting from the bottom side
and going clockwise:

    character 1   the bottom side  lowest Y, the side along the plane's X axis
    character 2   the left side    lowest X, the side along the plane's Y axis
    character 3   the top side     highest Y
    character 4   the right side   highest X

Each banded side becomes a graphic comment, <152 \Grafischer Kommentar\, on
that edge of every program -- a red line just outside it, its full length
-- all of them in one <121 \Block\ the way woodWOP writes them. The marks
are carried through exactly
the turns the bores are -- long side to X, turned over, end for end -- so
whichever way the piece lies on the machine, the mark is on the edge that
is banded. They are drawn only: nothing is machined, and nothing about the
placement or the setups depends on them.

A pattern that is not four 0s and 1s, a missing plane, or a plane that does
not lie square with the panel gives no marks at all and a WARNING in INFO --
no marks is safer than marks on the wrong edges. Only the plane's axes are
read, never its origin: a panel cut after its plane was set may no longer
have the origin on its corner, or on it at all. Two solids of the same
shape whose banding differs are different pieces.

Banding materials
-----------------
BAND says where a piece is banded; BANDTYPE and BAND_MAP say with what.

    BANDTYPE  "1221", "0111", "0212" ... one code per side, in the same
              order as BAND -- bottom, left, top, right of the plane. Text,
              like BAND, so a leading zero survives.
    BAND_MAP  "ABS 22/0.5=0", "ABS 22/1=1", "ABS 36/1=2" ... a material and
              the one-character code that stands for it. Split at the last
              "=", so the name is taken as given.

Only the sides BAND bands are read: with BAND 1001 and BANDTYPE 1221, the
bottom is ABS 22/1 and the right ABS 22/1, and the 2s under BAND's 0s are
not looked at. So 0 is a material code like any other -- it does not mean
"not banded"; BAND alone says that, and the marks, the setups and the
machining are exactly what they are without BANDTYPE.

Each material is hung on the same world side as its banding mark and goes
through the same turns, so it names the edge the mark is on. INFO adds it to
each setup's marks -- "banding marked on the lower edge (ABS 22/1)" -- and
the cut list carries it in L-1, L-2, W-1 and W-2. The MPR is unchanged.

A code with no material on BAND_MAP, a BANDTYPE that is not four codes, or a
banded piece with no BANDTYPE while the input is wired gives a WARNING in
INFO and leaves those materials out; the marks are still written. Two solids
of the same shape banded with other materials are different pieces.

The cut list
------------
TABLE is the cut list: a header line and then one line per piece.

    Material;ID;Lungime;Latime;Cantitate;Denumire;L-1;L-2;W-1;W-2
    base;0;480;232;1;Bottom;ABS 22/1;;;
    base;1;560;300;1;Side left;ABS 22/1;;ABS 22/0.5;ABS 22/0.5
    base;1;560;300;1;Side right;ABS 22/1;;ABS 22/0.5;ABS 22/0.5

ID is which program the line is for, counting from FIRST_ID (1) -- 1MM,
2MM ... with a model suffix -- and is the one the file name starts with.
Identical solids folded into one program share that one number, and the
numbering has no gaps. Lungime is the dimension along the
grain -- the long side of the panel unless PLN's Y axis says otherwise.

L-1 and L-2 are the banding materials of the two edges along Lungime, W-1
and W-2 of the two along Latime, as the first program lies: L-1 is its
lower edge and L-2 its upper one, W-1 its left and W-2 its right -- turned
the other way round for a piece laid across the grain. An edge with no
banding, or no material, is left empty.

Denumire is the panel's name, from PNAME: a plain list, one item per part,
like PLN and MAT, carried through as given. It takes part in the
identical-panel test: a left and a right side of the same shape are
different panels and each gets a program of its own, so a program has one
name, or none, one cut list line, and Cantitate is the total the file name
carries.

The piece map
-------------
MAP says which input solids ended up in which program. It has one branch per
program, in the order the programs are numbered -- {0} is ID 1 (FIRST_ID),
{1} is ID 2, and so on -- and each branch holds the input indices of the
solids that program covers: the first one, the one converted, then the
copies folded into it, in input order. A piece with no identical copies has
a branch of one index; one that took in three copies has four.

The index is where the solid sat in B, counted through the whole tree as
Flatten would lay it out -- branch by branch, item by item, empty items
included -- so List Item on the flattened B (or on any list running parallel
to it, like PNAME) picks the solid back out. A piece that failed to convert
still has its branch, so the branches line up with the cut list's IDs.

File names
----------
    <ID>_<face|back>_x<quantity>_<Lungime>x<Latime>.mpr
    1MM_back_x1_480x232.mpr

The sizes are the cut list's Lungime and Latime, the grain-wise one first,
so a piece laid across the grain (PLN's Y axis along the short side) reads
232x480 here and there
even though its program runs 480 along X.

The ID is the number with FILE's model suffix, 1MM -- see below. The label is the side facing the
operator, not the tools: `back` = the piece face up as modelled (the
B setup); `face` = turned over (F). The quantity is
the sum of QTY over the identical solids folded into this program (1 per
solid if nothing came in on QTY), and is the same on every program of one
piece. With no ID
input the programs are simply numbered 1, 2, 3 ... in order -- from
FIRST_ID, the way the cut list's Nr. counts.

The model suffix
----------------
FILE names the model the parts come from, as OrderNumber-ModelPrefix-fitting
-- 2471-MM-fitting.3dm, or the whole path to it. Its second part, MM, goes
right after every number the component gives out, in the file name and the
cut list alike:

    1MM_back_x1_480x232.mpr     1MM in the cut list's ID, and its Nr.

A folder or an extension on FILE is dropped first; the order number is not
used. A name without three parts -- Noptiera-1.dxf -- gives no suffix and a
WARNING in INFO, and the programs are numbered as before; so does FILE left
unwired, without the warning. An ID wired on ID is the piece's own and gets
no suffix. The component never reads the file name off the Rhino document
itself: ShapeDiver forbids that, so it has to come in on FILE.
"""

import bisect
import math

import Rhino
from Grasshopper import DataTree
from Grasshopper.Kernel.Data import GH_Path

# ---------------------------------------------------------------------------
# settings
# ---------------------------------------------------------------------------

SNAP = 0.0          # round drill diameters to this step (0 = leave exact)
MAX_DIA = 60.0      # larger round openings are not treated as drillings
                    # (a vertical one is a pocket instead, see POCKET)
BM_VERT = "LS"      # woodWOP's "Slow-fast to depth", for dead-end bores
BM_THRU = "LSL"     # woodWOP's "Slow-fast-slow through", for through bores
BM_PUNCH = "CP"     # woodWOP 9's "Center punch" mode, for marking holes
PUNCH_DEPTH = 0.0   # dead-end vertical bores shallower than this, mm, are
                    # punched with BM_PUNCH rather than drilled (0 = never).
                    # Off: the woodWOP on the machine predates "CP", so a mark
                    # is drilled BM_VERT to its depth. 1.0 once it has it.
THICKNESS = None    # force a thickness in mm, or None to measure it
LONG_X = True       # turn the part so its long side runs along X
CONTOUR = True      # mill the outline when it is not a rectangle: ]1 plus
                    # <105 Konturfraesen> with the router (ROUTER_TOOL).
                    # Off: the piece has to arrive already cut to shape.
SAMPLES = 96        # points sampled per face loop
EXT = ".mpr"        # appended to every NAME ("" for a bare name)
FIRST_ID = 1        # the number of the first program, when ID is unwired

MERGE_IDENTICAL = True  # solids of the same shape share one program
DUP_TOL = 0.01          # two solids count as the same shape within this, mm

TABLE_SEP = ";"
TABLE_HEADER = ("Material", "ID", "Lungime", "Latime", "Cantitate",
                "Denumire", "L-1", "L-2", "W-1", "W-2")

# ---------------------------------------------------------------------------
# the machine
# ---------------------------------------------------------------------------
#
# What the drilling head is actually fitted with. A bore whose diameter is not
# on the matching list cannot be drilled in that position; the planner below
# tries the flipped setup, and reports the bore if that fails too.
#
# The vertical array is a bank of fixed spindles working from above only, so
# these two lists are the bits in it -- not depths. A bore that breaks out the
# far side comes off the through list, the rest off the dead-end list.

MACHINE = {
    "vert_blind": (35.0, 20.0, 15.0, 10.0, 8.0, 7.0, 5.0),  # dead-end, from above
    "vert_thru": (7.0, 5.0),                            # right through
    "YM": (8.0,),                # top edge,   Y = BR, drills towards -Y
    "YP": (4.5,),                # lower edge, Y = 0,  drills towards +Y
    "XM": (8.0, 4.5),            # right edge, X = LA, drills towards -X
    "XP": (8.0, 4.5),            # left edge,  X = 0,  drills towards +X
}

EDGE_NAME = {"YM": "top edge", "YP": "lower edge",
             "XM": "right edge", "XP": "left edge"}

# The grooving saw. It runs along X only -- SAW_ALONG may be "X", "Y" or
# "XY" if the unit ever swivels -- and the blade is SAW_KERF thick, so a
# groove narrower than that cannot be cut at all. A wider one is fine:
# woodWOP makes it in several passes, which is what OP="1" asks for.
#
# A groove is read off the solid as a flat rectangular cavity floor lying
# between the two faces. GROOVE_MAX_WIDTH is where that stops being a groove
# and starts being a pocket, which this tool does not convert.

GROOVE = True             # detect grooves at all
SAW_KERF = 4.0            # blade thickness, mm
SAW_ALONG = "X"           # directions the saw can run: "X", "Y" or "XY"
GROOVE_MAX_WIDTH = 40.0   # wider flat cavities are pockets, not grooves

# A piece whose grooves all run along its long side's neighbour -- across
# the saw once the long side is on X -- is laid the other way round: short
# side on X, so the saw runs along them. Only when every groove gains by it;
# a piece with grooves both ways keeps its long side on X. False keeps
# LONG_X for every piece, and such grooves are left out as before.
GROOVE_TURN = True

# The gripper holds the piece along its lower edge (Y = 0), so a groove too
# close to it is better sawn with the piece the other way round. A groove
# along X whose near side is less than GROOVE_MIN_Y from Y = 0 is placed,
# where the plan allows it, with the piece turned end for end (or turned
# over the other way) -- which brings it the same distance from the top edge
# instead. No extra axis is needed: those turns already swap the top and
# lower edges. This ranks after reaching every bore and before the grip; if
# no plan keeps a groove clear, it is cut where it is and INFO says so.
# 0 switches it off.
GROOVE_MIN_Y = 50.0

# woodWOP does not program a groove down its middle: XA/YA..XE/YE is one
# EDGE of the groove and RK offsets the blade a full NB to one side: "WRKR"
# puts the blade on the right of the direction of travel, as it does for
# CONTOUR_RK. So with RK="WRKR" the groove lies on the -Y side of a run
# towards +X (the line is its upper edge) and on the +X side of a run towards
# +Y (the line is its left edge); "WRKL" is the other side. Checked in
# woodWOP on Comoda.stp, where the back panel's groove at Y 440.5..444.5
# came out at 436.5..440.5 while the line was written on its lower edge.
# (Examples/WoodWop_export/0_472x420-F_1_Standard-mode.mpr and
# Examples/Meshes/472x420.gltf, used for this at first, describe different
# grooves -- 8x7 in the program, 4x9 in the model -- so they cannot settle
# the side.) Set "NoWRK" to go back to programming the centre line.
GROOVE_RK = "WRKR"

# A groove exactly one blade wide (SAW_KERF, within GEO_TOL) is sawn in a
# single pass, so it is programmed down its centre line with this RK instead
# -- no side to get wrong. Checked in woodWOP on Comoda.stp: a 4 mm groove
# at Y 440.5..444.5 written YA="442.5" RK="NoWRK" lands on 440.5..444.5.
# Wider grooves, sawn in several passes, keep GROOVE_RK. "" switches it off.
GROOVE_RK_KERF = "NoWRK"

# How each end of a groove is entered, EM in <109 \Nuten\. "Depth" (MOD0)
# has the full depth right at the end point, so the blade's arc runs past it
# by up to its radius; "Length" (MOD1) keeps the whole blade between the end
# points and leaves the arc in the floor. Each end is measured along the
# groove's line to whatever stops it: the panel's edge, or another opening
# in the face on that line (a bore, a pocket, another groove).
#   - an end that runs out into the edge or an opening      -> Depth
#   - an end closer than SAW_DIA / 2 to the edge or opening -> Length, so
#     the overrun does not break out into it
#   - an end further away than that                         -> Depth
# When the two ends want different modes the line is cut in half and each
# half is sawn in the mode of its own end; the Length half carries on past
# the split by SAW_DIA / 2 (no further than the groove's other end), so its
# run-out arc lies under the Depth half and the floor has no ridge where the
# two meet. The edge is the panel's bounding
# rectangle: a shaped outline is not looked at.
SAW_DIA = 104.0           # grooving saw blade diameter, mm
EM_DEPTH = "MOD0"
EM_LENGTH = "MOD1"

# The router: one bit, tool number ROUTER_TOOL in woodWOP's tool list, used
# for the outline (<105 \Konturfraesen\) and for pockets (<112 \Tasche\).
# Its diameter is what an opening has to be wider than to be milled at all,
# and half of it is the radius it leaves in every inside corner -- INFO says
# where that rounds off a corner the model has sharper.
ROUTER_TOOL = "1"         # T_ / TNO: the router's tool number
ROUTER_DIA = 20.0         # mm, the bit's diameter

# The outline is routed right through, from the top face, with the bit kept
# outside the part: the contour is walked counter-clockwise, so RK="WRKR"
# puts the tool on the waste side. ZA is written as the panel thickness plus
# CONTOUR_OVERCUT. No woodWOP export of a routed outline has been checked
# yet -- open the first one in woodWOP and confirm the depth it shows.
CONTOUR_RK = "WRKR"       # tool on the right of a counter-clockwise outline
CONTOUR_OVERCUT = 0.0     # mm past the underside
CONTOUR_FEED = "STANDARD" # F_: feed, m/min, or "STANDARD"

# Pockets: big openings milled with the router, <112 \Tasche\. Checked
# against woodWOP 9.0.152 exports -- Examples/Pocket circle.mpr and
# Examples/Pocket rectangle.mpr: XA/YA is the centre, FO="1" a round pocket
# with RD its radius (LA = BR = 0), FO="0" a rectangle LA x BR with RD the
# corner radius, TI the depth from the face it is cut from -- the panel
# thickness for one that goes right through.
#
#   - a round opening along Z over POCKET_MIN across is a round pocket --
#     unless the vertical array carries a bit of that size (35 mm hinge
#     cups stay bores);
#   - a rectangular opening, sharp or round cornered, whose short side is
#     over POCKET_MIN and that runs out to no edge of the part, is a
#     rectangular pocket -- a dead-end one read off its floor, a through
#     one off the hole it leaves in both faces. Narrower ones are still
#     grooves for the saw.
#
# Like a bore, a pocket is cut from the top face only, so one in the
# underside needs the piece turned over; a through pocket can be cut either
# way up.

POCKET = True             # convert big openings into pockets at all
POCKET_MIN = ROUTER_DIA   # mm: round over this across, rectangles whose
                          # short side is over this, are pockets -- no
                          # narrower than the bit, or it does not fit
POCKET_TOOL = ROUTER_TOOL # T_: the router the pocket is cut with
POCKET_FEED = "5"         # F_: feed, m/min, or "STANDARD"
POCKET_XY = "80"          # XY: step-over, % of the tool diameter

# ---------------------------------------------------------------------------
# the gripper
# ---------------------------------------------------------------------------
#
# The machine holds the piece by its edges and corners, so a placement that
# puts a cut corner, a rebate or a pocket where the gripper takes hold gives a
# piece that cannot be held. Each setup may be turned end for end -- 180 deg
# in its own plane -- which keeps the long side on X and the same face up,
# but carries whatever is cut away to the other end. Of the placements that
# reach the most bores, the one that keeps these zones most solid is used --
# even when that costs a second setup, since a piece that cannot be held
# cannot be machined either. Drilled bores do not count as material lost.
#
# The zones, most important first. They are named as the panel is seen from
# its BACK, with its face towards the tools -- the mirror image of the woodWOP
# view, so "right" here is X = 0 in the program. (u, v) puts each zone in
# woodWOP terms: 0 = X 0 / Y 0, 1 = X LA / Y BR, 0.5 = along that edge.
#
# A zone is measured as the share of it where the panel is there through its
# whole thickness. The scores are weighted 128, 64, 32 ... down the list, so
# losing one whole zone costs more than losing all the zones below it, while
# a small nick in a high zone can still lose to a large cut in a low one.

GRIP = True
GRIP_ZONES = (
    ("lower-right corner", (0.0, 0.0)),
    ("right edge", (0.0, 0.5)),
    ("upper-right corner", (0.0, 1.0)),
    ("lower edge", (0.5, 0.0)),
    ("lower-left corner", (1.0, 0.0)),
    ("upper-left corner", (1.0, 1.0)),
    ("left edge", (1.0, 0.5)),
    ("upper edge", (0.5, 1.0)),
)
GRIP_CORNER = 100.0  # side of the square checked at each corner, mm
GRIP_EDGE = 40.0     # depth of the strip checked along each edge, mm
GRIP_GRID = 4        # sample columns across a corner square (more = slower)
GRIP_CHECK = 3       # INFO warns when one of the first this-many zones ...
GRIP_WARN = 0.9      # ... is less solid than this

# ---------------------------------------------------------------------------
# edge banding marks
# ---------------------------------------------------------------------------
#
# What each character of a BAND pattern names, in order: a side of the panel
# as seen looking down its plane's Z axis -- X to the right, Y away, Z up
# towards the viewer. Clockwise from the bottom, so the first character is
# the side along the plane's X axis and the second the side along its Y
# axis. Reorder to read the patterns another way.
BAND_SIDES = ("bottom", "left", "top", "right")

# Where the plane's sides point, in its own X and Y.
SIDE_DIR = {"left": (-1.0, 0.0), "top": (0.0, 1.0),
            "right": (1.0, 0.0), "bottom": (0.0, -1.0)}

# How far, in degrees, the plane may sit off square with the panel -- its Z
# off the thickness, its X off the panel's sides -- and still be read. Past
# that, which side is meant is a guess, and no marks are written.
BAND_ANGLE_TOL = 1.0

# The marks, as woodWOP draws them in Examples/Banding/
# 0_330x163-B_1_banding-correct.mpr: a line BAND_WIDTH mm thick along each
# banded edge, BAND_GAP mm outside the panel, in a <121 Block> named as
# below. The example's line is blue and 10 mm; ours is BAND_RGB and twice
# that, so it stands out. The line is the polygon _hline1.ply, carried in the comment itself
# (LOCAL="1", BAND_LOCAL) so woodWOP needs no file for it. It inks only the
# second half of its 2 x 1 box, which starts at XA/YA -- so BR is twice the
# edge, and the line runs from the corner the full length of the edge.
# Each mark is (edge, MNM, its corner as (share of LA, plus mm) and (share
# of BR, plus mm), the axis it runs along, WI). A corner past the far edge
# is written as woodWOP's example has it, "330+10". The order is the order
# they are written in. The upper edge is not in the examples; it is the
# lower one mirrored, as left and right are.
BAND_PLY = "_hline1.ply"
BAND_WIDTH = 20.0
BAND_RGB = (255, 0, 0)    # ROT, GRUEN, BLAU: red
BAND_GAP = 10.0
BAND_BLOCK = "Graphischer Kommentar Kante"
BAND_MARKS = (
    ("YP", "Banding lower", (0, 0.0), (0, -BAND_GAP), "X", 0),   # Y = 0
    ("XP", "Banding left", (0, -BAND_GAP), (0, 0.0), "Y", 90),   # X = 0
    ("YM", "Banding upper", (0, 0.0), (1, BAND_GAP), "X", 0),    # Y = BR
    ("XM", "Banding right", (1, BAND_GAP), (0, 0.0), "Y", 90),   # X = LA
)
BAND_LOCAL = ("STARTLOCAL", "SIZE X2.0000 Y1.0000", "SPINDLE X0.0000 Y0.0000",
              "U", "X0.0000 Y0.5000 ", "X1.0000 Y0.5000 ", "D",
              "X2.0000 Y0.5000 ", "ENDLOCAL")

DIA_TOL = 0.2       # a measured diameter counts as a listed one within this
STRICT = True       # True: leave unreachable bores out and report them
                    # False: write them anyway, still reported

# Line endings. The MPR output carries EOL inside the string already. Set it
# to "\n" only if the export path applies CRLF itself, otherwise the file ends
# up with CR CR LF.
EOL = "\r\n"

FACE_TOL = 0.02     # "breaks out through this face", mm
GEO_TOL = 1e-4

# Model tolerance for recognising cylinders, planes, lines and arcs, mm. Set
# here rather than read off the Rhino document, which ShapeDiver forbids --
# so the model has to be in millimetres, as woodWOP expects.
TOL = 0.001


# ---------------------------------------------------------------------------
# vector helpers -- plain 3-tuples, so no RhinoCommon operator overloading
# ---------------------------------------------------------------------------

def p3(p):
    return (p.X, p.Y, p.Z)


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vmul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def vdot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def vlen(a):
    return math.sqrt(vdot(a, a))


def vnorm(a):
    n = vlen(a)
    return (0.0, 0.0, 0.0) if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def canonical_axis(a):
    """+Z and -Z are the same hole axis; pick one representative direction."""
    a = vnorm(a)
    for c in a:
        if c > 1e-6:
            return a
        if c < -1e-6:
            return vmul(a, -1.0)
    return a


def rot_z90(p):
    """In-plane quarter turn -- keeps the part flat in XY."""
    return (p[1], -p[0], p[2])


# ---------------------------------------------------------------------------
# MPR output
# ---------------------------------------------------------------------------

TWO_PI = 2.0 * math.pi
SEP = " "


def fnum(v, nd=3):
    """Macro parameter value: trimmed, e.g. 9.5 / 18 / 0."""
    try:
        v = round(float(v), nd)
    except (TypeError, ValueError):
        return "0"
    if abs(v) < 10 ** (-nd):
        v = 0.0
    s = ("%.*f" % (nd, v)).rstrip("0").rstrip(".")
    return "0" if s in ("", "-", "-0") else s


def cnum(v, nd=4):
    """Contour element coordinate: woodWOP writes these with four decimals."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "0.0000"
    if abs(v) < 10 ** -(nd + 1):
        v = 0.0
    return "%.*f" % (nd, v)


def ds_code(ccw, sweep):
    """MPR parser constants: _cc=0 _cw=1 _CC=2 _CW=3 (section 4 of the spec)."""
    big = sweep > math.pi + 1e-9
    if ccw:
        return 2 if big else 0
    return 3 if big else 1


def arc_ds(p0, p1, centre, mid):
    """Direction code, using a point known to lie inside the arc."""
    def ang(p):
        return math.atan2(p[1] - centre[1], p[0] - centre[0])

    a0 = ang(p0)
    d1 = (ang(p1) - a0) % TWO_PI
    if mid is not None:
        dm = (ang(mid) - a0) % TWO_PI
        if 1e-9 < dm < d1:
            return ds_code(True, d1)
        return ds_code(False, TWO_PI - d1)
    return ds_code(True, d1) if d1 <= math.pi else ds_code(False, TWO_PI - d1)


class Part(object):
    def __init__(self):
        self.lx = self.ly = self.lz = 0.0
        self.turned = False         # turned end for end on the machine
        self.across = False         # short side on X, for its grooves
        self.macros = []            # (id, name, [(key, value), ...])
        self.contour = None         # [(kind, [(param, value), ...]), ...]
        self.bands = []             # banded edges in this setup, BAND_MARKS keys
        self.band_mats = {}         # their materials: {edge: material}
        self.notes = []
        self.tight = (0, [])        # outline corners the router rounds off


def mpr_lines(part):
    """The MPR program as a list of lines, with no line endings attached.

    The single-space entries are the block separators the format requires --
    every production woodWOP file has them. Do not let an export path strip
    trailing whitespace.
    """
    out = []
    a = out.append
    a("[H")
    a('VERSION="4.0 Alpha"')
    a('INCH="0"')
    a('OP="0"')
    a('FM="1"')
    a('FW="700"')
    a('VIEW="NOMIRROR"')
    a("_BSX=%.6f" % part.lx)
    a("_BSY=%.6f" % part.ly)
    a("_BSZ=%.6f" % part.lz)
    a(SEP)

    if part.contour:
        a("]1")
        for i, (kind, vals) in enumerate(part.contour):
            a("$E%d" % i)
            a(kind)
            for k, v in vals:
                a("%s=%s" % (k, v))
            a(SEP)

    a("<100 \\WerkStck\\")
    a('LA="%s"' % fnum(part.lx))
    a('BR="%s"' % fnum(part.ly))
    a('DI="%s"' % fnum(part.lz))
    a('FNX="0"')
    a('FNY="0"')
    a('AX="0"')
    a('AY="0"')
    a(SEP)

    if part.contour:
        a("<105 \\Konturfraesen\\")
        a('EA="1:0"')
        a('MDA="TAN"')
        a('RK="%s"' % CONTOUR_RK)
        a('EE="1:%d"' % (len(part.contour) - 1))
        a('MDE="TAN_AB"')
        a('EM="0"')
        a('RI="1"')
        a('TNO="%s"' % ROUTER_TOOL)
        a('S_="STANDARD"')
        a('F_="%s"' % CONTOUR_FEED)
        a('AB="0"')
        a('ZA="%s"' % fnum(part.lz + CONTOUR_OVERCUT))
        a('STUFEN="0"')
        a('ZSTART="0"')
        a('ANZZST="1"')
        a(SEP)

    for mid, name, params in part.macros:
        a("<%d \\%s\\" % (mid, name))
        for k, v in params:
            a('%s="%s"' % (k, v))
        a(SEP)

    out.extend(band_lines(part))

    while out and out[-1] == SEP:
        out.pop()               # '!' follows the last block directly
    a("!")
    a("")                       # so a join reproduces the trailing line end
    return out


def band_pos(pos, size):
    """A mark corner as woodWOP's example writes it: "0", "-10", "330+10"."""
    share, mm = pos
    if not share:
        return fnum(mm)
    text = fnum(share * size)
    if abs(mm) > 1e-9:
        text += ("+" if mm > 0 else "-") + fnum(abs(mm))
    return text


def band_lines(part):
    """The banding marks: one <121 Block> holding a <152> per banded edge.

    Laid out exactly as woodWOP writes them -- DP counting the comments
    that belong to the block, ORI numbering on from the macros before it,
    and the last comment followed directly by '!'.
    """
    marks = [m for m in BAND_MARKS if m[0] in part.bands]
    if not marks:
        return []
    ori = len(part.macros) + (2 if part.contour else 1)
    out = ["<121 \\Block\\", 'XP="0.0"', 'YP="0.0"', 'ZP="0.0"',
           'AX="1"', 'AY="1"', 'RX="0.0"', 'RY="0.0"', 'CS="0"', 'OC="0"',
           'KAT="BlockMakro"', 'MNM="BlockMakro"', 'ORI="%d"' % ori,
           'NM="%s"' % BAND_BLOCK, 'DP="%d"' % len(marks), 'KO="00"', SEP]
    for _edge, name, xa, ya, along, angle in marks:
        ori += 1
        out += ["<152 \\Grafischer Kommentar\\",
                'NM="%s"' % BAND_PLY, 'LOCAL="1"', 'MD="0"',
                'XA="%s"' % band_pos(xa, part.lx),
                'YA="%s"' % band_pos(ya, part.ly),
                'BR="%s"' % fnum(2 * (part.lx if along == "X" else part.ly)),
                'HE="0"',
                'WI="%d"' % angle, 'ROT="%d"' % BAND_RGB[0],
                'GRUEN="%d"' % BAND_RGB[1], 'BLAU="%d"' % BAND_RGB[2],
                'STYLE="0"', 'WIDTH="%s"' % fnum(BAND_WIDTH),
                'WW7TMODE="0"', 'TFONT="OLF ModernOC"', 'TSIZE="24"',
                'TSTYLE="0"', 'TVSPACE="0"', 'THALIGN="1"', 'TDISTCHAR="0"',
                'KAT="Grafischer Kommentar"', 'MNM="%s"' % name,
                'ORI="%d"' % ori]
        out += BAND_LOCAL
        out += ['KO="00"', SEP]
    return out


def render_mpr(part):
    """The MPR program as one string, line endings already embedded."""
    return EOL.join(mpr_lines(part))


# ---------------------------------------------------------------------------
# reading the Brep
# ---------------------------------------------------------------------------

class Hole(object):
    """A bore, as the two ends of its axis plus a diameter."""

    def __init__(self, p0, p1, dia):
        self.p0 = p0
        self.p1 = p1
        self.dia = dia

    def axis(self):
        return canonical_axis(vsub(self.p1, self.p0))

    def moved(self, fn):
        """A copy in another frame; the original is left alone."""
        return Hole(fn(self.p0), fn(self.p1), self.dia)

    def transform(self, fn):
        self.p0 = fn(self.p0)
        self.p1 = fn(self.p1)


class Seg(object):
    """One outline segment: a line, or an arc with centre and interior point."""

    def __init__(self, p0, p1, centre=None, radius=None, mid=None):
        self.p0 = p0
        self.p1 = p1
        self.centre = centre
        self.radius = radius
        self.mid = mid

    def moved(self, fn):
        return Seg(fn(self.p0), fn(self.p1),
                   None if self.centre is None else fn(self.centre),
                   self.radius,
                   None if self.mid is None else fn(self.mid))

    def reversed_(self):
        """The same segment walked the other way round."""
        return Seg(self.p1, self.p0, self.centre, self.radius, self.mid)

    def transform(self, fn):
        self.p0 = fn(self.p0)
        self.p1 = fn(self.p1)
        if self.centre is not None:
            self.centre = fn(self.centre)
            self.mid = fn(self.mid)


class Groove(object):
    """A slot sawn into a face, held as the rectangle of its floor.

    `lo` and `hi` are the two opposite corners of that rectangle, both at the
    floor height; `normal` is which way the floor looks, and so which face the
    slot was cut into.
    """

    def __init__(self, lo, hi, normal):
        self.lo = lo
        self.hi = hi
        self.normal = normal

    def moved(self, pt, vec):
        """A copy in another setup frame. Both maps keep the floor flat and
        axis aligned, so re-sorting the corners is all it takes."""
        a, b = pt(self.lo), pt(self.hi)
        return Groove((min(a[0], b[0]), min(a[1], b[1]), a[2]),
                      (max(a[0], b[0]), max(a[1], b[1]), b[2]),
                      vec(self.normal))


class Pocket(object):
    """A rectangular pocket: centre, size along X and Y, corner radius.

    `z` is the floor height -- None for one that goes right through --
    and `normal` which way the floor looks, so which face it was cut from.
    """

    def __init__(self, centre, w, h, rd, normal, thru=False):
        self.centre = centre
        self.w = w
        self.h = h
        self.rd = rd
        self.normal = normal
        self.thru = thru

    def moved(self, pt, vec):
        """A copy in another setup frame. The setup maps turn by 180 deg
        only, so the size along X and Y is kept as it is."""
        return Pocket(pt(self.centre), self.w, self.h, self.rd,
                      vec(self.normal), self.thru)


def rect_shape(segs):
    """(x0, y0, x1, y1, corner radius) if the loop is a rectangle square to
    X and Y -- sharp cornered, or with the same arc on all four corners --
    else None."""
    lines = [s for s in segs if not s.radius]
    arcs = [s for s in segs if s.radius]
    if len(lines) != 4 or len(arcs) not in (0, 4):
        return None
    pts = [p for s in segs for p in (s.p0, s.p1)]
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    if x1 - x0 < GEO_TOL or y1 - y0 < GEO_TOL:
        return None
    for s in lines:
        on_x = (abs(s.p0[0] - s.p1[0]) <= GEO_TOL
                and min(abs(s.p0[0] - x0), abs(s.p0[0] - x1)) <= GEO_TOL)
        on_y = (abs(s.p0[1] - s.p1[1]) <= GEO_TOL
                and min(abs(s.p0[1] - y0), abs(s.p0[1] - y1)) <= GEO_TOL)
        if not (on_x or on_y):
            return None
    rd = 0.0
    if arcs:
        rd = arcs[0].radius
        if any(abs(a.radius - rd) > 0.01 for a in arcs):
            return None
    return x0, y0, x1, y1, rd


def face_normal(face):
    """Outward normal of a face.

    BrepFace.NormalAt already honours the face's orientation flag -- it is
    the face's normal, not its underlying surface's -- so it is used as it
    is. Reversing it again for OrientationIsReversed points every reversed
    face into the material: a groove floor sawn from the underside then
    reads as one sawn from the top, and the groove lands in the other
    setup from the bores beside it (checked in Rhino 8: on a reversed floor
    BrepFace.NormalAt gives the outward -Z, the surface +Z).

    Only ever called on planar faces, where the normal is the same everywhere,
    so evaluating at the middle of the domain is safe even when the face is
    trimmed.
    """
    return p3(face.NormalAt(face.Domain(0).Mid, face.Domain(1).Mid))


def loop_points(face, count=SAMPLES):
    """Points sampled along the outer loop of a face."""
    crv = face.OuterLoop.To3dCurve()
    if crv is None:
        return []
    pts = []
    ts = crv.DivideByCount(count, True)
    if ts:
        pts = [p3(crv.PointAt(t)) for t in ts]
    if not pts:
        pts = [p3(crv.PointAtStart), p3(crv.PointAtEnd)]
    return pts


def loop_segments(face, notes, loop=None):
    """Outer loop of a face -- or `loop` -- as line / arc segments, in curve
    order."""
    crv = (loop or face.OuterLoop).To3dCurve()
    if crv is None:
        return []
    parts = crv.DuplicateSegments()
    if not parts:
        parts = [crv]
    segs = []
    for s in parts:
        p0, p1 = p3(s.PointAtStart), p3(s.PointAtEnd)
        if s.IsLinear(TOL):
            segs.append(Seg(p0, p1))
            continue
        ok, arc = s.TryGetArc(TOL)
        if ok:
            segs.append(Seg(p0, p1, p3(arc.Center), arc.Radius,
                            p3(arc.MidPoint)))
            continue
        notes.append("outline segment is neither line nor arc - "
                     "replaced by a straight chord")
        segs.append(Seg(p0, p1))
    return segs


def read_brep(brep, notes):
    """Everything we machine, in world coordinates.

    The part is taken to be lying flat already: thickness along Z. A part that
    clearly is not flat is reported rather than rotated, because turning it
    would silently contradict the layout the definition produced.
    """
    box = brep.GetBoundingBox(True)          # accurate, world aligned
    corners = [(x, y, z)
               for x in (box.Min.X, box.Max.X)
               for y in (box.Min.Y, box.Max.Y)
               for z in (box.Min.Z, box.Max.Z)]

    cylinders = []
    planars = []
    inner = []
    for face in brep.Faces:
        ok, cyl = face.UnderlyingSurface().TryGetCylinder(TOL)
        if ok:
            pts = loop_points(face)
            if not pts:
                continue
            axis = canonical_axis(p3(cyl.Axis))
            centre = p3(cyl.Center)
            base = vsub(centre, vmul(axis, vdot(centre, axis)))
            ts = [vdot(p, axis) for p in pts]
            cylinders.append((axis, base, cyl.Radius, min(ts), max(ts),
                              _sweep(pts, axis, base)))
            continue
        ok, _pl = face.TryGetPlane(TOL)
        if ok:
            normal = face_normal(face)
            planars.append((normal, loop_segments(face, notes)))
            # The holes a face has in it: a through cut-out shows as one
            # in both faces -- see find_pockets.
            for loop in face.Loops:
                if loop.LoopType == Rhino.Geometry.BrepLoopType.Inner:
                    inner.append((normal, loop_segments(face, notes, loop)))

    holes = []
    for axis, base, radius, tmin, tmax, sweep in _merge(cylinders):
        if tmax - tmin < 0.05:
            continue
        if sweep < 0.75 * TWO_PI:
            # Not a whole circle: a rounded corner of a pocket, a round
            # outer corner of the part, the end of a slot. None is a bore.
            # The margin is wide on purpose: the sweep is measured between
            # sampled points, and on a small deep bore they lie far apart.
            continue
        holes.append(Hole(vadd(base, vmul(axis, tmin)),
                          vadd(base, vmul(axis, tmax)), 2.0 * radius))

    return corners, holes, planars, inner


def _sweep(pts, axis, base):
    """How far round its axis a cylinder patch goes, radians (up to 2 pi)."""
    ref = (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = vnorm(vsub(ref, vmul(axis, vdot(ref, axis))))
    v = (axis[1] * u[2] - axis[2] * u[1],
         axis[2] * u[0] - axis[0] * u[2],
         axis[0] * u[1] - axis[1] * u[0])
    angles = []
    for p in pts:
        d = vsub(p, base)
        d = vsub(d, vmul(axis, vdot(d, axis)))
        if vlen(d) < 1e-9:
            continue
        angles.append(math.atan2(vdot(d, v), vdot(d, u)))
    if len(angles) < 2:
        return 0.0
    angles.sort()
    gaps = [b - a for a, b in zip(angles, angles[1:])]
    gaps.append(angles[0] + TWO_PI - angles[-1])
    return TWO_PI - max(gaps)


def _merge(cylinders):
    """Fold the half-cylinder patches of one bore back into a single hole.

    Only patches that overlap or touch along the axis are one bore. Two bores
    on the same axis with material between them -- marks punched from both
    faces -- stay two holes rather than joining into one through the part.
    """
    groups = {}
    for cyl in cylinders:
        axis, base, radius = cyl[:3]
        key = (tuple(round(c, 3) for c in axis),
               tuple(round(c, 3) for c in base),
               round(radius, 3))
        groups.setdefault(key, []).append(cyl)

    # The sweep of a run is the patches' sweeps added up, so the two halves
    # of a bore split along its length make a whole circle between them.
    merged = []
    for patches in groups.values():
        patches.sort(key=lambda c: c[3])
        run = list(patches[0])
        for axis, base, radius, tmin, tmax, sweep in patches[1:]:
            if tmin <= run[4] + GEO_TOL:
                run[4] = max(run[4], tmax)
                run[5] += sweep
            else:
                merged.append(tuple(run))
                run = [axis, base, radius, tmin, tmax, sweep]
        merged.append(tuple(run))
    return merged


# ---------------------------------------------------------------------------
# placement
# ---------------------------------------------------------------------------

def _bbox(corners, holes):
    pts = list(corners)
    for h in holes:
        pts.append(h.p0)
        pts.append(h.p1)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    zs = [p[2] for p in pts]
    return min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)


def _apply(fn, corners, holes, planars):
    corners = [fn(c) for c in corners]
    for h in holes:
        h.transform(fn)
    for n, segs in planars:
        for s in segs:
            s.transform(fn)
    planars[:] = [(fn(n), segs) for n, segs in planars]
    return corners


def place(corners, holes, planars, notes, inner=None, across=False):
    """Long side along X, part sitting on the zero point, face up as modelled.
    `across` lays it the other way, short side along X -- see GROOVE_TURN.

    Which face ends up on top, and which end of the piece is where -- and so
    which edge is the top edge -- is left to the setup planner below. That is
    a machining decision, not a property of the model.

    Returns the placed corners, a map from placed coordinates back to the
    world, where the Brep itself still sits, and whether the part was given
    the quarter turn rot_z90 -- directions such as a banded side's follow it.
    """
    if inner is None:
        inner = []
    turned = False
    if LONG_X:
        x0, y0, _z0, x1, y1, _z1 = _bbox(corners, holes)
        long_y = (x1 - x0) < (y1 - y0) - GEO_TOL
        if long_y != bool(across):
            corners = _apply(rot_z90, corners, holes, planars)
            _apply(rot_z90, [], [], inner)
            turned = True
            if not across:
                notes.append("turned 90 deg so the long side runs along X - "
                             "the top and lower edges follow the turn")

    x0, y0, z0, _x1, _y1, _z1 = _bbox(corners, holes)
    if abs(x0) > GEO_TOL or abs(y0) > GEO_TOL or abs(z0) > GEO_TOL:
        corners = _apply(lambda p: vsub(p, (x0, y0, z0)),
                         corners, holes, planars)
        _apply(lambda p: vsub(p, (x0, y0, z0)), [], [], inner)
    else:
        x0 = y0 = z0 = 0.0

    def to_world(p):
        q = (p[0] + x0, p[1] + y0, p[2] + z0)
        return (-q[1], q[0], q[2]) if turned else q     # undoes rot_z90

    return corners, to_world, turned


# ---------------------------------------------------------------------------
# setups: B = face up as modelled, F = turned over about the X axis,
# either of them possibly turned end for end as well. The letter names the
# side facing the operator, which is the one facing away from the tools.
# ---------------------------------------------------------------------------

# (mark, turned end for end). The mark alone names the file; the turn is a
# matter of which way round the piece goes on the machine, and INFO says it.
ORIENTS = (("B", False), ("B", True), ("F", False), ("F", True))

ORIENT_NAME = {
    ("B", False): "face up",
    ("B", True): "face up, turned end for end",
    ("F", False): "turned over",
    ("F", True): "turned over about its short axis",
}

# What may be tried, best first when nothing else tells them apart: one
# clamping before two, face up before turned over, as modelled before turned
# end for end. A pair is always face up first, then turned over.
PLANS = ([(o,) for o in ORIENTS]
         + [(f, b) for f in ORIENTS[:2] for b in ORIENTS[2:]])


def setup_maps(mark, lx, ly, lz, turned=False):
    """(point map, direction map) taking base coordinates into a setup.

    F is a 180 deg turn about the X axis followed by the shift that puts the
    part back on the zero point. The placed part spans 0..lx, 0..ly, 0..lz,
    so that shift is exactly (0, ly, lz). X is untouched, so a bore in the
    left edge stays in the left edge; the top and lower edges swap, and the
    two faces swap.

    Turned end for end adds a 180 deg turn in the panel's own plane: left and
    right swap, and so do the top and lower edges, while the face that is up
    stays up. On top of F that makes a turn about the Y axis.

    Every one of these maps is its own inverse.
    """
    if mark == "F" and turned:
        return (lambda p: (lx - p[0], p[1], lz - p[2]),
                lambda v: (-v[0], v[1], -v[2]))
    if mark == "F":
        return (lambda p: (p[0], ly - p[1], lz - p[2]),
                lambda v: (v[0], -v[1], -v[2]))
    if turned:
        return (lambda p: (lx - p[0], ly - p[1], p[2]),
                lambda v: (-v[0], -v[1], v[2]))
    ident = lambda v: v
    return (ident, ident)


# ---------------------------------------------------------------------------
# gripping: how much of each zone the gripper takes hold of is still there
# ---------------------------------------------------------------------------

def _fraction(solid, x0, y0, w, h, nx, ny):
    """Share of the columns sampled over a rectangle that are solid."""
    hits = 0
    for i in range(nx):
        for j in range(ny):
            if solid(x0 + (i + 0.5) * w / nx, y0 + (j + 0.5) * h / ny):
                hits += 1
    return float(hits) / (nx * ny)


def zone_solid(solid, u, v, lx, ly):
    """How solid one zone is, 0..1, the zone given as (u, v) -- see
    GRIP_ZONES. Corners are squares; edges are strips the length of the
    edge, so a corner cut away also shortens the edges it sits on."""
    n = GRIP_GRID
    thin = max(2, n // 2)
    if u != 0.5 and v != 0.5:
        cx, cy = min(GRIP_CORNER, lx / 2.0), min(GRIP_CORNER, ly / 2.0)
        return _fraction(solid, 0.0 if u == 0 else lx - cx,
                         0.0 if v == 0 else ly - cy, cx, cy, n, n)
    if u == 0.5:
        dy = min(GRIP_EDGE, ly / 2.0)
        return _fraction(solid, 0.0, 0.0 if v == 0 else ly - dy,
                         lx, dy, 3 * n, thin)
    dx = min(GRIP_EDGE, lx / 2.0)
    return _fraction(solid, 0.0 if u == 0 else lx - dx, 0.0,
                     dx, ly, thin, 3 * n)


class Grip(object):
    """How well each placement leaves the gripping zones solid.

    `solid(x, y)` answers, in the placed frame, whether the panel is there
    through its whole thickness at that point. Each zone is sampled once in
    that frame, and only when a choice actually hangs on it; a placement
    then just looks up which of those zones it puts where.
    """

    def __init__(self, solid, lx, ly):
        self.solid = solid
        self.lx, self.ly = lx, ly
        self.cache = {}
        n = len(GRIP_ZONES)
        self.weights = [2.0 ** (n - 1 - i) for i in range(n)]

    def _base(self, u, v):
        key = (u, v)
        if key not in self.cache:
            self.cache[key] = zone_solid(self.solid, u, v, self.lx, self.ly)
        return self.cache[key]

    def zones(self, orient):
        """Solid share of each GRIP_ZONES entry, in the setup `orient`."""
        pt, _vec = setup_maps(orient[0], 1.0, 1.0, 1.0, orient[1])
        out = []
        for _name, (u, v) in GRIP_ZONES:
            b = pt((u, v, 0.0))
            out.append(self._base(round(b[0], 3), round(b[1], 3)))
        return out

    def score(self, orient):
        """One number, 0..1: the zones weighted down the list."""
        s = self.zones(orient)
        return round(sum(w * x for w, x in zip(self.weights, s))
                     / sum(self.weights), 4)


def in_bore(p, hole, margin=0.5):
    """Is the point inside this bore's cylinder, give or take `margin`?"""
    d = vsub(hole.p1, hole.p0)
    n = vlen(d)
    if n < 1e-9:
        return False
    a = vmul(d, 1.0 / n)
    t = vdot(vsub(p, hole.p0), a)
    if t < -margin or t > n + margin:
        return False
    r = vsub(vsub(p, hole.p0), vmul(a, t))
    return vlen(r) <= 0.5 * hole.dia + margin


def grip_for(brep, to_world, lx, ly, thick, holes, notes):
    """A Grip measured on the solid itself, or None if it cannot be.

    A column counts as solid when the point at the middle of the thickness
    and the points just inside both faces are all in the solid -- so a pocket
    or a rebate from either face takes it away, as a cut corner does.

    Drilled bores do not count against a zone: a dowel hole near a corner
    does not stop the gripper holding the panel, and it must not cost the
    piece a setup. Pockets are left counting -- they do take material
    away -- and so are round openings over MAX_DIA.
    """
    if not GRIP:
        return None
    if not brep.IsSolid:
        notes.append("not a closed solid - the gripping zones were not "
                     "checked, the placement follows tool access alone")
        return None
    tol = max(TOL, 0.01)
    levels = [thick * f for f in (0.5, 0.1, 0.9)]
    bores = [h for h in holes if is_drilling(h)]

    def solid(x, y):
        for z in levels:
            w = to_world((x, y, z))
            if brep.IsPointInside(Rhino.Geometry.Point3d(w[0], w[1], w[2]),
                                  tol, False):
                continue
            if not any(in_bore((x, y, z), h) for h in bores):
                return False
        return True

    return Grip(solid, lx, ly)


# ---------------------------------------------------------------------------
# features -> macros
# ---------------------------------------------------------------------------

def nominal(dia, allowed):
    """The listed diameter this bore is, or None if the head has no such bit."""
    best = None
    for d in allowed:
        if abs(d - dia) <= DIA_TOL and (best is None
                                        or abs(d - dia) < abs(best - dia)):
            best = d
    return best


def feature(hole, lx, ly, lz):
    """What this bore is, in the setup frame it is handed in.

    Returns a dict keyed on 't': 'vert', 'horiz', 'univ' or 'none'.
    """
    p0, p1 = hole.p0, hole.p1
    ax, ay, az = hole.axis()

    if abs(abs(az) - 1.0) < 1e-3:
        zlo, zhi = min(p0[2], p1[2]), max(p0[2], p1[2])
        top = abs(zhi - lz) <= FACE_TOL
        bot = abs(zlo) <= FACE_TOL
        if not top and not bot:
            return {"t": "none",
                    "why": "closed internal bore at X=%s - it reaches neither "
                           "face" % fnum(p0[0])}
        if is_round_pocket(hole.dia, top and bot):
            thru = top and bot
            return {"t": "pocket", "fo": 1, "x": p0[0], "y": p0[1],
                    "la": 0.0, "br": 0.0, "rd": 0.5 * hole.dia,
                    "up": top, "thru": thru,
                    "ti": lz if thru else zhi - zlo}
        return {"t": "vert", "x": p0[0], "y": p0[1],
                "zlo": zlo, "zhi": zhi, "top": top, "bot": bot,
                "thru": top and bot}

    along_x = abs(abs(ax) - 1.0) < 1e-3
    along_y = abs(abs(ay) - 1.0) < 1e-3
    if abs(az) < 1e-3 and (along_x or along_y):
        i = 0 if along_x else 1
        lo, hi = (p0, p1) if p0[i] <= p1[i] else (p1, p0)
        limit = lx if along_x else ly
        if abs(lo[i]) <= FACE_TOL:
            bm, entry = ("XP" if along_x else "YP"), lo
        elif abs(hi[i] - limit) <= FACE_TOL:
            bm, entry = ("XM" if along_x else "YM"), hi
        else:
            return {"t": "none",
                    "why": "internal horizontal bore at X=%s - it reaches no "
                           "edge" % fnum(p0[0])}
        return {"t": "horiz", "bm": bm, "entry": entry, "len": hi[i] - lo[i]}

    d = vnorm(vsub(p0, p1))
    entry = p1
    if d[2] > 0:
        d = vmul(d, -1.0)
        entry = p0
    return {"t": "univ", "entry": entry,
            "wi": math.degrees(math.acos(max(-1.0, min(1.0, -d[2])))),
            "ca": math.degrees(math.atan2(d[1], d[0])) % 360.0,
            "len": vlen(vsub(p1, p0))}


def is_round_pocket(dia, thru):
    """Is a round opening along Z this wide one for the router?

    Over POCKET_MIN, and no bit of that size in the vertical array -- a
    35 mm hinge cup stays a bore.
    """
    if not POCKET or dia <= POCKET_MIN + GEO_TOL:
        return False
    return nominal(dia, MACHINE["vert_thru" if thru else "vert_blind"]) is None


def is_drilling(hole):
    """Is this bore drilled, rather than milled as a pocket or left alone?"""
    if hole.dia > MAX_DIA:
        return False
    ax = hole.axis()
    if abs(abs(ax[2]) - 1.0) < 1e-3 and POCKET and hole.dia > POCKET_MIN:
        return (nominal(hole.dia, MACHINE["vert_blind"]) is not None
                or nominal(hole.dia, MACHINE["vert_thru"]) is not None)
    return True


def pocket_feature(pk, lz):
    """What this rectangular pocket is, in the setup frame it is handed in."""
    up = pk.thru or pk.normal[2] > 0
    if pk.thru:
        ti = lz
    else:
        z = pk.centre[2]
        ti = (lz - z) if pk.normal[2] > 0 else z
    return {"t": "pocket", "fo": 0, "x": pk.centre[0], "y": pk.centre[1],
            "la": pk.w, "br": pk.h, "rd": pk.rd,
            "up": up, "thru": pk.thru, "ti": ti}


def is_pocket(shape, lx, ly):
    """Is this rectangle (rect_shape) one for the router?

    Over POCKET_MIN on its short side, and clear of every edge of the part:
    a slot that runs out to an edge is the saw's, however wide.
    """
    if not POCKET or shape is None:
        return False
    x0, y0, x1, y1, _rd = shape
    if min(x1 - x0, y1 - y0) <= POCKET_MIN + GEO_TOL:
        return False
    return (x0 > FACE_TOL and y0 > FACE_TOL
            and x1 < lx - FACE_TOL and y1 < ly - FACE_TOL)


def find_pockets(planars, inner, lx, ly, lz, notes):
    """Rectangular pockets read off the solid -- see POCKET.

    A dead-end one by its floor: a flat face between the two faces of the
    part, a rectangle (rect_shape) that is_pocket takes. A through one by
    the hole it leaves: an inner loop of the top face with the same
    rectangle in the bottom face. Round ones are bores grown big, and come
    from the cylinders instead -- see feature.
    """
    out = []
    if not POCKET:
        return out
    for normal, segs in planars:
        if abs(abs(normal[2]) - 1.0) > 1e-3 or not segs:
            continue
        z = segs[0].p0[2]
        if z <= FACE_TOL or z >= lz - FACE_TOL:
            continue
        if not all(abs(p[2] - z) <= GEO_TOL
                   for sg in segs for p in (sg.p0, sg.p1)):
            continue
        shape = rect_shape(segs)
        if not is_pocket(shape, lx, ly):
            continue
        x0, y0, x1, y1, rd = shape
        out.append(Pocket((0.5 * (x0 + x1), 0.5 * (y0 + y1), z),
                          x1 - x0, y1 - y0, rd, normal))

    def side(up):
        found = []
        for normal, segs in inner:
            if not segs or abs(abs(normal[2]) - 1.0) > 1e-3:
                continue
            if (normal[2] > 0) != up:
                continue
            z = segs[0].p0[2]
            if abs(z - (lz if up else 0.0)) > 0.5:
                continue
            if all(sg.radius for sg in segs):
                continue                # a round hole: a cylinder says it
            found.append(segs)
        return found

    def key(shape):
        return tuple(round(c, 2) for c in shape[:4])

    below = set()
    for segs in side(False):
        shape = rect_shape(segs)
        if shape is not None:
            below.add(key(shape))
    for segs in side(True):
        shape = rect_shape(segs)
        if shape is None or key(shape) not in below:
            if shape is None and _through(segs, side(False)):
                notes.append("through cut-out at X=%s is not a rectangle "
                             "- not converted" % fnum(segs[0].p0[0]))
            continue                    # dead-end: its floor says it
        if not is_pocket(shape, lx, ly):
            if min(shape[2] - shape[0], shape[3] - shape[1]) > POCKET_MIN:
                notes.append("through cut-out %s x %s mm at X=%s runs out to "
                             "an edge - not converted"
                             % (fnum(shape[2] - shape[0]),
                                fnum(shape[3] - shape[1]), fnum(shape[0])))
            continue
        x0, y0, x1, y1, rd = shape
        out.append(Pocket((0.5 * (x0 + x1), 0.5 * (y0 + y1), lz),
                          x1 - x0, y1 - y0, rd, (0.0, 0.0, 1.0), thru=True))

    for p in out:
        if p.rd < 0.5 * ROUTER_DIA - GEO_TOL:
            notes.append("%s x %s mm pocket at X=%s has %s corners - the "
                         "%s mm router leaves R%s in them"
                         % (fnum(p.w), fnum(p.h), fnum(p.centre[0]),
                            "sharp" if p.rd < GEO_TOL
                            else "R%s" % fnum(p.rd),
                            fnum(ROUTER_DIA), fnum(0.5 * ROUTER_DIA)))
    return out


def _through(segs, others):
    """Does a loop of the same extent sit in the other face?"""
    def box(sg):
        xs = [p[0] for s in sg for p in (s.p0, s.p1)]
        ys = [p[1] for s in sg for p in (s.p0, s.p1)]
        return (round(min(xs), 1), round(min(ys), 1),
                round(max(xs), 1), round(max(ys), 1))
    mine = box(segs)
    return any(box(o) == mine for o in others)


def find_grooves(planars, lz, notes, lx=None, ly=None):
    """Slots read off the solid: a flat rectangular floor between the faces.

    A face whose normal is +/-Z and whose height is neither 0 nor the panel
    thickness is the bottom of something cut into the part. If it is a plain
    axis-aligned rectangle of straight edges it is a sawn slot; one that
    is_pocket takes is find_pockets' business; anything else -- a
    round-ended slot, a free-form cavity, a floor split over several faces
    -- is reported and left alone.
    """
    out = []
    for normal, segs in planars:
        if abs(abs(normal[2]) - 1.0) > 1e-3 or not segs:
            continue
        z = segs[0].p0[2]
        if z <= FACE_TOL or z >= lz - FACE_TOL:
            continue                    # the part's own top or bottom face

        if len(segs) < 3 or all(sg.radius for sg in segs):
            continue                    # the flat bottom of a blind bore

        if lx is not None and is_pocket(rect_shape(segs), lx, ly):
            continue                    # milled as a pocket

        flat = all(abs(p[2] - z) <= GEO_TOL
                   for sg in segs for p in (sg.p0, sg.p1))
        if len(segs) != 4 or not flat or any(sg.radius for sg in segs):
            notes.append("flat cavity floor at Z=%s is not a plain rectangle "
                         "- round-ended slots and pockets are not converted"
                         % fnum(z))
            continue

        xs = [sg.p0[0] for sg in segs]
        ys = [sg.p0[1] for sg in segs]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        got = set((round(x, 3), round(y, 3)) for x, y in zip(xs, ys))
        want = set((round(a, 3), round(b, 3))
                   for a in (x0, x1) for b in (y0, y1))
        if got != want or x1 - x0 < GEO_TOL or y1 - y0 < GEO_TOL:
            notes.append("flat cavity floor at Z=%s is not square to X and Y "
                         "- not converted" % fnum(z))
            continue

        out.append(Groove((x0, y0, z), (x1, y1, z), normal))
    return out


def grooves_across(grooves):
    """Would these grooves rather have the piece turned 90 deg? True when
    some run in a direction the saw cannot, and none in one it can -- turning
    swaps X and Y for every one of them. See GROOVE_TURN."""
    good = bad = 0
    for g in grooves:
        w, h = g.hi[0] - g.lo[0], g.hi[1] - g.lo[1]
        if abs(w - h) <= GEO_TOL or min(w, h) > GROOVE_MAX_WIDTH:
            continue                    # a pocket either way
        if ("X" if h < w else "Y") in SAW_ALONG:
            good += 1
        else:
            bad += 1
    return bad > 0 and good == 0


def groove_feature(g, lx, ly, lz):
    """What this slot is, in the setup frame it is handed in."""
    z = g.lo[2]
    up = g.normal[2] > 0
    w = g.hi[0] - g.lo[0]
    h = g.hi[1] - g.lo[1]
    if abs(w - h) <= GEO_TOL:
        return {"t": "none",
                "why": "square flat cavity %s x %s mm at X=%s - that is a "
                       "pocket, not a groove"
                       % (fnum(w), fnum(h), fnum(g.lo[0]))}

    # The run is always written towards +X or +Y, so which edge to programme
    # follows straight from RK: see the note on GROOVE_RK above.
    # A groove one blade wide is sawn down its centre line: see GROOVE_RK_KERF.
    nb = min(w, h)
    rk = GROOVE_RK
    if GROOVE_RK_KERF and abs(nb - SAW_KERF) <= GEO_TOL:
        rk = GROOVE_RK_KERF
    if h < w:
        dirn, run = "X", w
        if rk == "NoWRK":
            edge = 0.5 * (g.lo[1] + g.hi[1])
        else:
            edge = g.hi[1] if rk == "WRKR" else g.lo[1]
        xa, ya, xe, ye = g.lo[0], edge, g.hi[0], edge
    else:
        dirn, run = "Y", h
        if rk == "NoWRK":
            edge = 0.5 * (g.lo[0] + g.hi[0])
        else:
            edge = g.lo[0] if rk == "WRKR" else g.hi[0]
        xa, ya, xe, ye = edge, g.lo[1], edge, g.hi[1]

    return {"t": "groove", "up": up, "dirn": dirn, "nb": nb, "run": run,
            "rk": rk,
            "ti": (lz - z) if up else z,
            "xa": xa, "ya": ya, "xe": xe, "ye": ye,
            "low": (GROOVE_MIN_Y > 0 and dirn == "X"
                    and g.lo[1] < GROOVE_MIN_Y - GEO_TOL),
            "ylo": g.lo[1],
            "box": (g.lo[0], g.lo[1], g.hi[0], g.hi[1])}


def face_openings(jobs, pt, vec, lx, ly, lz):
    """Footprints (x0, y0, x1, y1) of everything open in the top face of a
    setup: bores and round pockets that reach it, pockets and grooves cut
    from it. What a groove's end is measured to -- see SAW_DIA."""
    out = []
    for kind, item, _size in jobs:
        if kind == "hole":
            f = feature(item.moved(pt), lx, ly, lz)
            if f["t"] == "vert" and f["top"]:
                r = 0.5 * item.dia
            elif f["t"] == "pocket" and f["up"]:
                r = f["rd"]
            else:
                continue
            out.append((f["x"] - r, f["y"] - r, f["x"] + r, f["y"] + r))
        elif kind == "pocket":
            f = pocket_feature(item.moved(pt, vec), lz)
            if f["up"]:
                out.append((f["x"] - 0.5 * f["la"], f["y"] - 0.5 * f["br"],
                            f["x"] + 0.5 * f["la"], f["y"] + 0.5 * f["br"]))
        else:
            g = item.moved(pt, vec)
            if g.normal[2] > 0:
                out.append((g.lo[0], g.lo[1], g.hi[0], g.hi[1]))
    return out


def end_gaps(feat, openings, lx, ly):
    """(start, end): how far each end of a groove is from what stops it
    along its line -- the panel's edge or an opening in the face."""
    x0, y0, x1, y1 = feat["box"]
    if feat["dirn"] == "X":
        a, b, c0, c1, size, k = x0, x1, y0, y1, lx, 0
    else:
        a, b, c0, c1, size, k = y0, y1, x0, x1, ly, 1
    lo, hi = 0.0, size
    for o in openings:
        if o == feat["box"]:
            continue                    # the groove itself
        if o[1 - k] >= c1 - GEO_TOL or o[3 - k] <= c0 + GEO_TOL:
            continue                    # not on the groove's line
        if o[k] <= a + FACE_TOL:        # behind the start, or over it
            lo = max(lo, min(o[2 + k], a))
        if o[2 + k] >= b - FACE_TOL:    # past the end, or over it
            hi = min(hi, max(o[k], b))
    return max(a - lo, 0.0), max(hi - b, 0.0)


def end_mode(gap):
    """EM for one end of a groove that far from what stops it."""
    if gap <= FACE_TOL or gap >= 0.5 * SAW_DIA - GEO_TOL:
        return EM_DEPTH
    return EM_LENGTH


def groove_runs(feat, openings, lx, ly, notes):
    """One groove feature -> the features to saw: itself with its EM, or its
    two halves, each in the mode its own end wants. See SAW_DIA."""
    ga, gb = end_gaps(feat, openings, lx, ly)
    ma, mb = end_mode(ga), end_mode(gb)
    if ma == mb:
        one = dict(feat)
        one["em"] = ma
        return [one]
    k = "xa" if feat["dirn"] == "X" else "ya"
    e = "xe" if feat["dirn"] == "X" else "ye"
    mid = 0.5 * (feat[k] + feat[e])
    # The Length half runs on past the split by the saw's radius, so the arc
    # it leaves in the floor lies under the Depth half's full-depth floor and
    # the depth stays even where the two meet -- no ridge at the split. It
    # stops at the groove's far end if the other half is shorter than that.
    over = min(0.5 * SAW_DIA, 0.5 * feat["run"])
    first, second = dict(feat), dict(feat)
    first[e], first["em"], first["run"] = mid, ma, 0.5 * feat["run"]
    second[k], second["em"], second["run"] = mid, mb, 0.5 * feat["run"]
    longer = first if ma == EM_LENGTH else second
    if longer is first:
        first[e] = mid + over
    else:
        second[k] = mid - over
    longer["run"] += over
    notes.append(
        "%s mm groove at %s=%s split in half at %s=%s - its ends are %s and "
        "%s mm from the edge or an opening (saw radius %s mm), so one half is "
        "sawn Depth and the other Length, the Length half carried %s mm past "
        "the split"
        % (fnum(feat["nb"]), "Y" if feat["dirn"] == "X" else "X",
           fnum(feat["ya"] if feat["dirn"] == "X" else feat["xa"]),
           feat["dirn"], fnum(mid), fnum(ga), fnum(gb),
           fnum(0.5 * SAW_DIA), fnum(over)))
    return [first, second]


def diameters(key):
    return ", ".join(fnum(d) for d in MACHINE[key])


def pocket_size(feat):
    """"60 mm round", "120 x 80 mm" -- a pocket's size, for INFO."""
    if feat["fo"] == 1:
        return "%s mm round" % fnum(2.0 * feat["rd"])
    return "%s x %s mm" % (fnum(feat["la"]), fnum(feat["br"]))


def reachable(feat, dia):
    """Can the head do this bore in this setup? -> (ok, nominal dia, why not)."""
    if feat["t"] == "none":
        return False, dia, feat["why"]

    if feat["t"] == "vert":
        key = "vert_thru" if feat["thru"] else "vert_blind"
        nom = nominal(dia, MACHINE[key])
        if nom is None:
            return False, dia, (
                "%s mm %s vertical bore - the array carries %s"
                % (fnum(dia), "through" if feat["thru"] else "dead-end",
                   diameters(key)))
        if not feat["top"]:
            return False, dia, (
                "%s mm vertical bore opens at the underside - the array only "
                "drills from above" % fnum(dia))
        return True, nom, None

    if feat["t"] == "groove":
        nb = feat["nb"]
        if feat["dirn"] not in SAW_ALONG:
            return False, nb, (
                "%s mm groove runs along %s - the saw runs along %s"
                % (fnum(nb), feat["dirn"], " and ".join(SAW_ALONG)))
        if nb < SAW_KERF - GEO_TOL:
            return False, nb, (
                "%s mm groove - the blade is %s mm thick and will not fit"
                % (fnum(nb), fnum(SAW_KERF)))
        if nb > GROOVE_MAX_WIDTH:
            return False, nb, (
                "%s mm wide flat cavity - over GROOVE_MAX_WIDTH, so it is "
                "read as a pocket rather than a groove" % fnum(nb))
        if not feat["up"]:
            return False, nb, (
                "%s mm groove in the underside - <109 Nuten> saws from the "
                "top face only, so the piece has to be turned over"
                % fnum(nb))
        return True, nb, None

    if feat["t"] == "pocket":
        if not feat["up"]:
            return False, dia, (
                "%s pocket in the underside - the router works from above "
                "only, so the piece has to be turned over" % pocket_size(feat))
        return True, dia, None

    if feat["t"] == "horiz":
        bm = feat["bm"]
        nom = nominal(dia, MACHINE[bm])
        if nom is None:
            return False, dia, (
                "%s mm bore in the %s - that side drills %s"
                % (fnum(dia), EDGE_NAME[bm], diameters(bm)))
        return True, nom, None

    return False, dia, ("bore %s deg off vertical - the head does not swivel"
                        % fnum(feat["wi"]))


def macro(feat, dia, lz):
    """The MPR macro for a bore, or None if there is nothing to write."""
    if feat["t"] == "vert":
        if feat["thru"]:
            # A through bore is drilled slow-fast-slow, so the bit breaks out
            # of the underside gently. woodWOP writes it with no TI: the
            # cycle drills the part's own thickness.
            return (102, "BohrVert", [
                ("XA", fnum(feat["x"])), ("YA", fnum(feat["y"])),
                ("DU", fnum(dia)),
                ("BM", BM_THRU), ("S_", "2"),
                ("AN", "1"), ("AB", "0"), ("WI", "0")])
        # TI is the depth as modelled, whether the bit is flat or pointed.
        depth = lz - feat["zlo"]
        # A mark too shallow to be a hole is punched: woodWOP writes it as
        # the same bore with BM="CP" and lets the cycle allow for the tip.
        # PUNCH_DEPTH = 0 turns this off and the mark is drilled BM_VERT.
        punch = depth < PUNCH_DEPTH - GEO_TOL
        return (102, "BohrVert", [
            ("XA", fnum(feat["x"])), ("YA", fnum(feat["y"])),
            ("TI", fnum(depth)), ("DU", fnum(dia)),
            ("BM", BM_PUNCH if punch else BM_VERT), ("S_", "2"),
            ("AN", "1"), ("AB", "0"), ("WI", "0")])

    if feat["t"] == "horiz":
        e = feat["entry"]
        return (103, "BohrHoriz", [
            ("XA", fnum(e[0])), ("YA", fnum(e[1])), ("ZA", fnum(e[2])),
            ("DU", fnum(dia)), ("TI", fnum(feat["len"])),
            ("BM", feat["bm"]),
            ("AN", "1"), ("AB", "0"), ("F_", "STANDARD")])

    if feat["t"] == "groove":
        # Parameters and their order follow woodWOP's own export of this
        # macro; TV="0" leaves the scoring pass off. EM is the insert mode,
        # picked per end by groove_runs -- see SAW_DIA. A feature that never
        # went through it is sawn Length, which cannot run past either end.
        return (109, "Nuten", [
            ("XA", fnum(feat["xa"])), ("YA", fnum(feat["ya"])), ("WI", "0"),
            ("XE", fnum(feat["xe"])), ("YE", fnum(feat["ye"])),
            ("NB", fnum(dia)),
            ("RK", feat.get("rk", GROOVE_RK)),
            ("EM", feat.get("em", EM_LENGTH)),
            ("AD", "0"),
            ("TI", fnum(feat["ti"])),
            ("TV", "0"), ("VT", "0"), ("MV", "GL"),
            ("XY", "80"), ("MN", "GL"), ("BL", "0"),
            ("OP", "0"), ("AN", "0"),
            ("S_", "STANDARD"), ("F_", "STANDARD")])

    if feat["t"] == "pocket":
        # Laid out as woodWOP 9.0.152 writes it -- Examples/Pocket circle.mpr
        # and Examples/Pocket rectangle.mpr -- with only the size, the place,
        # the depth and the tool filled in.
        round_ = feat["fo"] == 1
        return (112, "Tasche", [
            ("RPX", "1"), ("RPY", "1"),
            ("XA", fnum(feat["x"])), ("YA", fnum(feat["y"])),
            ("FO", "1" if round_ else "0"),
            ("LA", "0.0" if round_ else fnum(feat["la"])),
            ("BR", "0.0" if round_ else fnum(feat["br"])),
            ("RD", fnum(feat["rd"])),
            ("WI", "0"), ("TI", fnum(feat["ti"])), ("ZT", "0"),
            ("UXY", "1"), ("XY", POCKET_XY),
            ("T_", POCKET_TOOL), ("F_", POCKET_FEED),
            ("DS", "1"), ("OSZI", "0"), ("BL", "0"), ("OSZVS", "0"),
            ("SM", "0"), ("S_", "STANDARD"), ("UZU", "1"), ("ZU", "0"),
            ("BM", "0"), ("DHR", "80"), ("LZR", "80"), ("WZHR", "30"),
            ("SZHR", "5"), ("ABS", "0"), ("HP", "0"), ("SP", "0"),
            ("YVE", "0"), ("WW", "1,2,3,401,402,403"), ("ASG", "2"),
            ("HP_A_O", "STANDARD"), ("KG", "0"), ("RP", "STANDARD"),
            ("KAT", "Tasche"), ("MNM", "Trimming Pocket Vertical"),
            ("MX", "0"), ("MY", "0"), ("MZ", "0"),
            ("MXF", "1"), ("MYF", "1"), ("MZF", "1"),
            ("SYA", "0"), ("SYV", "0"), ("KO", "00")])

    if feat["t"] == "univ":
        e = feat["entry"]
        return (104, "BohrUniv", [
            ("XA", fnum(e[0])), ("YA", fnum(e[1])), ("ZA", fnum(e[2])),
            ("CA", fnum(feat["ca"])), ("WI", fnum(feat["wi"])),
            ("DU", fnum(dia)), ("TI", fnum(feat["len"])),
            ("AN", "1"), ("AB", "0"), ("F_", "STANDARD")])

    return None


def loop_area(segs):
    """Twice the signed area of the polygon through the segment ends.

    Only the sign is wanted -- counter-clockwise from clockwise -- so the
    chord across each arc is close enough.
    """
    total = 0.0
    for s in segs:
        total += s.p0[0] * s.p1[1] - s.p1[0] * s.p0[1]
    return total


def is_rectangle(segs, lx, ly):
    """Does this loop go round the panel's bounding rectangle and nothing else?"""
    if len(segs) != 4 or any(s.radius for s in segs):
        return False
    corners = set((round(s.p0[0], 2), round(s.p0[1], 2)) for s in segs)
    return corners == {(0.0, 0.0), (round(lx, 2), 0.0),
                       (round(lx, 2), round(ly, 2)), (0.0, round(ly, 2))}


def _tangent(s, at_end):
    """Unit direction of travel along a segment, at its start or its end."""
    if not s.radius:
        return vnorm(vsub(s.p1, s.p0))
    p = s.p1 if at_end else s.p0
    r = vsub(p, s.centre)
    ccw = arc_ds(s.p0, s.p1, s.centre, s.mid) in (0, 2)
    return vnorm((-r[1], r[0], 0.0) if ccw else (r[1], -r[0], 0.0))


def router_corners(segs):
    """Inside corners of a counter-clockwise outline the router rounds off.

    -> (sharp, radii): how many corners turn inwards with no radius at all,
    and the radii of the inward arcs tighter than the bit's own. The router
    leaves ROUTER_DIA / 2 in both.
    """
    sharp = 0
    for i, s in enumerate(segs):
        a = _tangent(s, True)
        b = _tangent(segs[(i + 1) % len(segs)], False)
        if a[0] * b[1] - a[1] * b[0] < -0.02:      # turns right, > ~1 deg
            sharp += 1
    radii = [s.radius for s in segs
             if s.radius and s.radius < 0.5 * ROUTER_DIA - GEO_TOL
             and arc_ds(s.p0, s.p1, s.centre, s.mid) in (1, 3)]
    return sharp, radii


def outline(planars, part):
    """Contour elements for the panel outline, when it is not the rectangle.

    Both faces are looked at, not only the top one. A groove that runs out to
    an edge cuts a notch in the face it was sawn into, and that notch belongs
    to the groove, not to the outline -- following it would rout the panel to
    the shape of its own grooving. So if either face still goes round the
    plain rectangle the part is a rectangle and there is nothing to rout; if
    neither does, the less interrupted of the two is the outline.
    """
    faces = []
    for normal, segs in planars:
        if not segs or abs(abs(normal[2]) - 1.0) > 1e-3:
            continue
        z = segs[0].p0[2]
        if normal[2] > 0 and abs(z - part.lz) <= 0.5:
            faces.append(segs)
        elif normal[2] < 0 and abs(z) <= 0.5:
            faces.append(segs)
    if not faces:
        return None
    for segs in faces:
        if is_rectangle(segs, part.lx, part.ly):
            return None                 # plain rectangle: WerkStck covers it
    best = max(faces, key=lambda sg: abs(loop_area(sg)))

    if loop_area(best) < 0:
        # Turning the part over mirrors the outline. Walk it the other way so
        # the contour stays counter-clockwise and RI="1" keeps its meaning.
        best = [s.reversed_() for s in reversed(best)]
    part.tight = router_corners(best)

    elems = [("KP", [("X", cnum(best[0].p0[0])), ("Y", cnum(best[0].p0[1])),
                     ("Z", "0"), ("KO", "0")])]
    for s in best:
        if s.radius:
            elems.append(("KA", [("X", cnum(s.p1[0])), ("Y", cnum(s.p1[1])),
                                 ("R", cnum(s.radius)),
                                 ("DS", str(arc_ds(s.p0, s.p1, s.centre,
                                                   s.mid)))]))
        else:
            elems.append(("KL", [("X", cnum(s.p1[0])), ("Y", cnum(s.p1[1]))]))

    return elems


def check_flat(lx, ly, lz, notes):
    """The script assumes the part already lies flat: thickness along Z.

    Nothing is rotated out of plane to fix it -- that would contradict the
    layout the definition produced -- but a part fed in on edge would quietly
    yield a program with the wrong size and the wrong drilling, so say so.
    """
    dims = (lx, ly, lz)
    thin = min(range(3), key=lambda i: dims[i])
    if thin != 2 and dims[thin] < 0.6 * sorted(dims)[1]:
        notes.append(
            "WARNING: this part is not lying flat in XY - its thinnest "
            "direction is %s (%s mm), so DI reads %s mm. Size and drilling "
            "below are almost certainly wrong."
            % ("XYZ"[thin], fnum(dims[thin]), fnum(lz)))


# ---------------------------------------------------------------------------
# edge banding
# ---------------------------------------------------------------------------
#
# A banded side is carried as the way it faces -- (-1, 0) is the side at the
# lowest X -- first in the world, then through the very turns the bores take:
# rot_z90 if the part was turned long side to X, then the setup's own map.
# Whichever way it then faces names the edge it is on in that program.

EDGE_OF = {(-1, 0): "XP", (1, 0): "XM", (0, -1): "YP", (0, 1): "YM"}
WORLD_SIDE = {(-1, 0): "-X", (1, 0): "+X", (0, -1): "-Y", (0, 1): "+Y"}


def band_pattern(value):
    """A BAND item -> (the BAND_SIDES it bands, why it cannot be read).

    Nothing at all means no banding. Anything that is not exactly one 0 or 1
    per side is refused rather than guessed at: a pattern that lost its
    leading zeros on the way in -- 0011 wired as a number arrives as 11 --
    would otherwise band the wrong edges.
    """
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


def side_list(names):
    """Names run together for INFO: a, a and b, a, b and c."""
    names = list(names)
    if len(names) < 2:
        return "".join(names)
    return "%s and %s" % (", ".join(names[:-1]), names[-1])


def band_world(sides, plane):
    """The banded sides of the plane, as the ways they face in the world.

    -> (frozenset of directions, None) or (None, why not). Only the plane's
    axes are read: it has to lie in the panel and square with its sides,
    or which side is meant is a guess. Its origin is not checked -- a panel
    cut after its plane was set leaves the two apart, and that is fine.
    """
    facing, why = band_world_sides(sides, plane)
    if facing is None:
        return None, why
    return frozenset(facing.values()), None


def band_world_sides(sides, plane):
    """band_world, keeping which side of the plane faces which way.

    -> ({side: direction}, None) or (None, why not). The banding materials
    are hung on the very directions the marks are drawn from, so the two
    cannot part company.
    """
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


def grain_along(brep, plane):
    """Whether the grain runs along the piece's long side, read off its plane.

    -> (along, None) or (True, why not). The grain runs along the plane's Y
    axis; the long side is the one place turns to X -- world X, or world Y
    for a piece longer that way. Like the banding, only the axes are read,
    and they have to lie square with the panel's sides: anything else falls
    back on along the long side, with the reason.
    """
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
    box = brep.GetBoundingBox(True)
    quarter = LONG_X and (box.Max.X - box.Min.X
                          < box.Max.Y - box.Min.Y - GEO_TOL)
    along = abs(ya[1]) if quarter else abs(ya[0])
    across = abs(ya[0]) if quarter else abs(ya[1])
    if along >= cos_tol:
        return True, None
    if across >= cos_tol:
        return False, None
    ang = math.degrees(math.atan2(ya[1], ya[0])) % 90.0
    return True, ("the plane on PLN has its Y axis %s deg off the panel's "
                  "sides" % fnum(min(ang, 90.0 - ang), 1))


def same_bands(a, b):
    """Two pieces banded alike -- on the same sides as they lie in the world.

    Banding that could not be read matches nothing, not even another that
    could not: folding it into a readable copy would give it marks it never
    asked for.
    """
    return a is not None and b is not None and a == b


def bands_text(bands):
    """The banded sides as they face in the world, for INFO."""
    if bands is None:
        return "unreadably"
    if not bands:
        return "nowhere"
    names = sorted(WORLD_SIDE[d] for d in bands)
    return "on the %s side%s" % (side_list(names),
                                 "" if len(names) == 1 else "s")


def band_edges(bands, quarter, mark, turned):
    """The banded sides as edges of one setup, in BAND_MARKS order.

    `bands` face as in the world; `quarter` is whether place() gave the part
    its quarter turn. The setup map is the one the bores go through, so the
    marks and the bores cannot part company.
    """
    if not bands:
        return []
    edges = set(band_edge_map(bands, quarter, mark, turned).values())
    return [m[0] for m in BAND_MARKS if m[0] in edges]


def band_edge_map(dirs, quarter, mark, turned):
    """{world direction: the edge it is in one setup} -- see band_edges."""
    _pt, vec = setup_maps(mark, 1.0, 1.0, 1.0, turned)
    out = {}
    for dx, dy in dirs:
        d = (float(dx), float(dy), 0.0)
        if quarter:
            d = rot_z90(d)
        d = vec(d)
        out[(dx, dy)] = EDGE_OF[(int(round(d[0])), int(round(d[1])))]
    return out


def band_mat_edges(mats, quarter, mark, turned):
    """The banding materials as edges of one setup: {edge: material}.

    `mats` face as in the world, like the banded sides they belong to, and
    go through band_edge_map, the same turns the marks take. A side whose
    material is not known is left out.
    """
    if not mats:
        return {}
    edges = band_edge_map(mats, quarter, mark, turned)
    return dict((edges[d], m) for d, m in mats.items() if m)


# ---------------------------------------------------------------------------
# edge banding materials
# ---------------------------------------------------------------------------
#
# BAND says where a panel is banded; BANDTYPE says with what. A BANDTYPE
# item is one code per side, in BAND_SIDES order like a BAND pattern, and
# BAND_MAP names the material each code stands for. Only the sides BAND
# bands are read: the code under a 0 in BAND is not looked at, so 0 can be
# a material code like any other.

def band_map(items):
    """BAND_MAP items -> ({code: material}, [warnings]).

    Each item is "<material>=<code>", "ABS 22/1=1"; the last "=" splits it,
    so a material name may hold one. A code is one character, as BANDTYPE
    gives one per side. An item may hold several lines, one mapping each.
    A code given twice for two materials keeps the first, and says so.
    """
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
    """A BANDTYPE item -> (one code per BAND_SIDES side, why it cannot be read).

    Nothing at all gives (None, None): no codes for this part. Anything but
    exactly one character per side is refused, as BAND does -- 0111 wired
    as a number arrives as 111, and every code would land a side out.
    """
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


def band_materials(facing, codes, mapping):
    """The materials of the banded sides, as the ways they face in the world.

    -> ({direction: material, or None where the code is not on BAND_MAP},
    [what INFO should say]). `facing` is band_world_sides' {side: direction}
    for the sides BAND bands, so a material goes exactly where its mark is.
    """
    mats, by_mat, unknown = {}, {}, []
    for side, code in zip(BAND_SIDES, codes):
        if side not in facing:
            continue
        mat = mapping.get(code)
        mats[facing[side]] = mat
        if mat is None:
            unknown.append((side, code))
        else:
            by_mat.setdefault(mat, []).append(side)
    notes = []
    if by_mat:
        notes.append("banding type %s: %s" % ("".join(codes), "; ".join(
            "%s on the %s side%s" % (m, side_list(s),
                                     "" if len(s) == 1 else "s")
            for m, s in by_mat.items())))
    for side, code in unknown:
        notes.append("WARNING: banding type %s gives the %s side code %s, "
                     "which is not on BAND_MAP - no material for it"
                     % ("".join(codes), side, code))
    return mats, notes


def same_band_mats(a, b):
    """Two pieces banded with the same materials on the same world sides.

    As with same_bands, materials that could not all be read match nothing:
    folding such a piece into another would hand it materials it never had.
    """
    return (a is not None and b is not None and a == b
            and None not in a.values())


def band_mats_text(mats):
    """The banding materials as they face in the world, for INFO."""
    if mats is None:
        return "with materials that could not be read"
    if not mats:
        return "with no materials given"
    parts = sorted("%s on %s" % (m or "an unknown material", WORLD_SIDE[d])
                   for d, m in mats.items())
    return "with " + side_list(parts)


def table_edges(edge_mats, along_grain):
    """The cut list's L-1, L-2, W-1, W-2 cells from {edge: material}.

    L-1 and L-2 are the edges along Lungime, W-1 and W-2 those along Latime,
    as the first program lies: along the grain, Lungime runs along X, so
    L-1 is the lower edge, L-2 the upper, W-1 the left and W-2 the right.
    Across the grain the two pairs swap. An unbanded edge is left empty.
    """
    order = (("YP", "YM", "XP", "XM") if along_grain
             else ("XP", "XM", "YP", "YM"))
    return [edge_mats.get(e, "") for e in order]


# ---------------------------------------------------------------------------
# planning the setups
# ---------------------------------------------------------------------------

# How one setup of a pair lies relative to the other, by which of X and Y
# change direction between them.
_SIGNS = {("B", False): (1, 1), ("B", True): (-1, -1),
          ("F", False): (1, -1), ("F", True): (-1, 1)}
TURN_NAME = {(1, -1): "turned over about its long axis",
             (-1, 1): "turned over about its short axis",
             (-1, -1): "turned end for end"}


def turn_between(a, b):
    """What the operator does to the piece to go from setup a to setup b."""
    sa, sb = _SIGNS[a], _SIGNS[b]
    return TURN_NAME[(sa[0] * sb[0], sa[1] * sb[1])]


def _grip_key(p, grip):
    """Smaller is better: the weaker setup's grip, then fewer setups, then
    the stronger setup's grip. Without a Grip only the count is left."""
    s = sorted(grip.score(o) for o in p) if grip is not None else [0.0]
    return (-s[0], len(p), -s[-1])


def _choose(tried, grip):
    """The plan to use, in machining order, and every plan that reaches as
    many bores.

    Reaching the bores comes first: no placement is worth a bore the machine
    cannot drill. Then the grip, judged by the weaker of the setups -- it
    outranks the number of setups, so a piece is turned over and clamped a
    second time rather than held by a cut-away corner. Only between plans
    that hold the piece equally well do fewer setups win, and after that the
    order of PLANS, which keeps the face up when nothing else decides.

    Between reach and grip sits GROOVE_MIN_Y: of the plans that reach as
    many, those that saw the fewest grooves near the lower edge go on.

    Of two setups, the one that holds better goes first: it is where the
    piece is worked hardest -- and where the outline is cut, if CONTOUR is
    on.
    """
    def missed(p):
        return sum(1 for _k, _i, _s, opts, _w in tried
                   if not any(o in opts for o in p))

    def low(p):
        # Grooves this plan can only saw near the lower edge: GROOVE_MIN_Y.
        return sum(1 for _k, _i, _s, opts, _w in tried
                   if any(o in opts for o in p)
                   and all(opts[o][0].get("low") for o in p if o in opts))

    least = min((missed(p), low(p)) for p in PLANS)
    able = [p for p in PLANS if (missed(p), low(p)) == least]
    best = min(able, key=lambda p: _grip_key(p, grip))  # first of equals
    if (len(best) == 2 and grip is not None
            and grip.score(best[1]) > grip.score(best[0])):
        best = (best[1], best[0])
    return best, able


def plan(holes, grooves, lx, ly, lz, notes, grip=None, pockets=()):
    """Split the drilling over the setups that reach it and hold the piece.

    Every bore is tried in each of the four ways the piece can lie: face up
    or turned over, either way round. A bore that works only some ways steers
    the choice; one that works in every setup chosen rides along with the
    first. Whatever works in none of them is reported and, under STRICT,
    left out. Which plan wins is _choose's business: reach, then grip, then
    the number of setups.

    Turning the piece end for end swaps its top and lower edges, which carry
    different bits, so it can save the second setup a flip would cost -- or
    move a cut corner or a pocket away from where the gripper holds: see
    GRIP_ZONES.

    Grooves go through the same mill: the saw cuts from the top face only,
    so a slot in the underside needs the piece turned over exactly as an
    underside bore does, and rides along with that setup when there is one.
    A groove near the lower edge steers the piece end for end, or turned over
    the other way, to bring it up to the top edge: see GROOVE_MIN_Y.

    Pockets too: the router works from above, like the vertical array, so
    a pocket in the underside wants the piece turned over; a through one can
    be cut either way up.

    Returns [(orient, [(feature, size), ...]), ...], first setup first, where
    orient is (mark, turned) and size is the nominal diameter of a bore, the
    width of a groove, or the size of a pocket.
    """
    jobs = []
    for hole in holes:
        dia = hole.dia
        if SNAP > 0:
            dia = round(dia / SNAP) * SNAP
        vertical = abs(abs(hole.axis()[2]) - 1.0) < 1e-3
        if dia > MAX_DIA and not (POCKET and vertical):
            notes.append("round opening %s mm left as geometry, not drilled "
                         "(over MAX_DIA)" % fnum(dia))
            continue
        jobs.append(("hole", Hole(hole.p0, hole.p1, dia), dia))
    for groove in grooves:
        jobs.append(("groove", groove, 0.0))
    for pocket in pockets:
        jobs.append(("pocket", pocket, 0.0))

    tried = []
    for kind, item, size in jobs:
        opts = {}
        why = {}
        for orient in ORIENTS:
            pt, vec = setup_maps(orient[0], lx, ly, lz, orient[1])
            if kind == "hole":
                feat = feature(item.moved(pt), lx, ly, lz)
                want = size
            elif kind == "pocket":
                feat = pocket_feature(item.moved(pt, vec), lz)
                want = 0.0
            else:
                feat = groove_feature(item.moved(pt, vec), lx, ly, lz)
                want = feat.get("nb", 0.0)
            ok, nom, reason = reachable(feat, want)
            if ok:
                opts[orient] = (feat, nom)
            else:
                why[orient] = reason
        tried.append((kind, item, size, opts, why))

    needed, able = _choose(tried, grip)

    work = dict((o, []) for o in needed)
    for kind, item, size, opts, why in tried:
        here = [o for o in needed if o in opts]
        if here:
            # A groove goes to the setup that keeps it off the lower edge.
            here.sort(key=lambda o: bool(opts[o][0].get("low")))
            feat, nom = opts[here[0]]
            work[here[0]].append((feat, nom))
            if feat.get("low"):
                clear = [o for o in ORIENTS if o in opts
                         and not opts[o][0].get("low")]
                notes.append(
                    "%s mm groove sawn %s mm from the lower edge - under "
                    "GROOVE_MIN_Y (%s mm), %s"
                    % (fnum(nom), fnum(feat["ylo"]), fnum(GROOVE_MIN_Y),
                       "but no plan that reaches everything else keeps it "
                       "clear too" if clear else
                       "and no way round keeps it clear of both edges"))
            if kind == "hole" and abs(nom - size) > 0.001:
                notes.append("%s mm bore taken as the %s mm bit"
                             % (fnum(size), fnum(nom)))
            continue
        # Reachable in no setup chosen. Say so; under STRICT the bore is
        # simply not in the program, otherwise it goes in the first setup so
        # that at least it shows in woodWOP and someone has to look at it.
        first = why.get(needed[0])
        other = why.get(needed[1]) if len(needed) > 1 else None
        reason = first or other or "not reachable"
        if first and other and other != first:
            reason = "%s (%s: %s)" % (first, ORIENT_NAME[needed[1]], other)
        notes.append(reason + (" - left out of the program" if STRICT
                               else " - WRITTEN ANYWAY (STRICT is off)"))
        if not STRICT:
            pt, vec = setup_maps(needed[0][0], lx, ly, lz, needed[0][1])
            if kind == "hole":
                feat = feature(item.moved(pt), lx, ly, lz)
            elif kind == "pocket":
                feat = pocket_feature(item.moved(pt, vec), lz)
            else:
                feat = groove_feature(item.moved(pt, vec), lx, ly, lz)
            if feat["t"] != "none":
                work[needed[0]].append(
                    (feat, feat["nb"] if kind == "groove" else size))

    if len(needed) > 1:
        notes.append("two setups: %s first, %s; then the piece is %s for %s"
                     % (needed[0][0], ORIENT_NAME[needed[0]],
                        turn_between(needed[0], needed[1]), needed[1][0]))
    grip_notes(needed, able, grip, notes)

    # Each groove's ends, measured in the setup it is sawn in.
    for o in needed:
        if not any(f["t"] == "groove" for f, _n in work[o]):
            continue
        pt, vec = setup_maps(o[0], lx, ly, lz, o[1])
        openings = face_openings(jobs, pt, vec, lx, ly, lz)
        done = []
        for feat, nom in work[o]:
            if feat["t"] == "groove":
                done.extend((f, nom)
                            for f in groove_runs(feat, openings, lx, ly, notes))
            else:
                done.append((feat, nom))
        work[o] = done
    return [(o, work[o]) for o in needed]


def _where(u, v):
    """A zone's place in the program, e.g. "X 0, Y BR"."""
    out = []
    if u != 0.5:
        out.append("X " + ("0" if u == 0 else "LA"))
    if v != 0.5:
        out.append("Y " + ("0" if v == 0 else "BR"))
    return ", ".join(out)


def grip_notes(needed, able, grip, notes):
    """Say what the grip cost or bought, and where it is still weak."""
    fewest = min(len(p) for p in able)
    if grip is not None and len(needed) > fewest:
        # What the fewest setups would have done to the grip: the first zone,
        # by rank, that the weaker of its setups holds worse than this plan.
        alt = min([p for p in able if len(p) == fewest],
                  key=lambda p: _grip_key(p, grip))
        weak = min(alt, key=grip.score)
        mine = min(needed, key=grip.score)
        for (name, (u, v)), was, now in zip(GRIP_ZONES, grip.zones(weak),
                                            grip.zones(mine)):
            if was < now:
                notes.append(
                    "%d setups where %d would reach every bore - %s the %s "
                    "(seen from the back; %s in the program) would be only "
                    "%d%% solid"
                    % (len(needed), fewest,
                       "placed " + ORIENT_NAME[weak] + ",",
                       name, _where(u, v), int(round(was * 100))))
                break
    elif len(needed) == 1 and needed[0][0] == "F":
        if any(p[0][0] == "B" for p in able if len(p) == 1):
            notes.append("one setup, turned over - face up would reach the "
                         "same bores but hold the piece worse")
        else:
            notes.append("one setup, but with the piece turned over - the "
                         "machining is all on the underside as modelled")
    if grip is None:
        return
    for o in needed:
        shares = grip.zones(o)
        for (name, (u, v)), share in list(zip(GRIP_ZONES, shares))[:GRIP_CHECK]:
            if share < GRIP_WARN:
                notes.append(
                    "%s: the %s (seen from the back; %s in the program) is "
                    "only %d%% solid - check the gripper can hold the piece"
                    % (o[0], name, _where(u, v), int(round(share * 100))))


def brep_to_setups(brep, bands=None, notes=None, mats=None):
    """One Brep -> [(mark, Part), ...]. Every Part carries the same notes.

    `bands` are the banded sides as they face in the world -- see
    band_world. They are drawn on each setup once it is planned, and play
    no part in planning it. `mats` are their materials, facing the same
    way -- see band_materials -- and are turned with them.
    """
    notes = list(notes or [])
    if brep is None or not brep.IsValid:
        raise ValueError("invalid Brep")

    start = list(notes)

    def lay(across):
        notes[:] = start
        corners, holes, planars, inner = read_brep(brep, notes)
        corners, to_world, quarter = place(corners, holes, planars, notes,
                                           inner, across)
        x0, y0, z0, x1, y1, z1 = _bbox(corners, holes)
        lx, ly = x1 - x0, y1 - y0
        lz = (z1 - z0) if THICKNESS is None else THICKNESS
        grooves = find_grooves(planars, lz, notes, lx, ly) if GROOVE else []
        return (corners, holes, planars, inner, to_world, quarter,
                (x0, y0, z0, x1, y1, z1), lx, ly, lz, grooves)

    laid = lay(False)
    across = False
    if GROOVE_TURN and LONG_X and grooves_across(laid[-1]):
        across = True
        laid = lay(True)
        notes.append("short side laid along X - with the long side on X "
                     "the groove%s would run across the saw%s"
                     % ("" if len(laid[-1]) == 1 else "s",
                        "; turned 90 deg, the top and lower edges follow "
                        "the turn" if laid[5] else ""))
    (corners, holes, planars, inner, to_world, quarter,
     (x0, y0, z0, x1, y1, z1), lx, ly, lz, grooves) = laid
    if lx < 1.0 or ly < 1.0 or lz < 0.5:
        raise ValueError("implausible part size %s x %s x %s mm"
                         % (fnum(lx), fnum(ly), fnum(lz)))
    check_flat(lx, ly, lz, notes)
    pockets = find_pockets(planars, inner, lx, ly, lz, notes)
    # Measured on the solid as it is, so the real thickness, not THICKNESS.
    grip = grip_for(brep, to_world, lx, ly, z1 - z0, holes, notes)

    out = []
    planned = plan(holes, grooves, lx, ly, lz, notes, grip, pockets)
    for i, ((mark, turned), work) in enumerate(planned):
        part = Part()
        part.lx, part.ly, part.lz = lx, ly, lz
        part.turned = turned
        part.across = across
        part.notes = notes
        part.bands = band_edges(bands, quarter, mark, turned)
        part.band_mats = band_mat_edges(mats, quarter, mark, turned)
        for feat, dia in work:
            m = macro(feat, dia, lz)
            if m is not None:
                part.macros.append(m)
        part.macros.sort(key=lambda m: (m[0],
                                        float(dict(m[2]).get("XA", 0)),
                                        float(dict(m[2]).get("YA", 0))))
        if i == 0:
            # The outline is cut once, in the first setup. After that the
            # piece is no longer the rectangle the blank started as, so
            # repeating the contour in the second file would cut air.
            pt, vec = setup_maps(mark, lx, ly, lz, turned)
            moved = [(vec(n), [s.moved(pt) for s in segs])
                     for n, segs in planars]
            shape = outline(moved, part)
            if shape and not CONTOUR:
                notes.append("the outline is not a rectangle and is not "
                             "milled (CONTOUR is off) - the piece has to "
                             "arrive already cut to shape")
            elif shape:
                part.contour = shape
                sharp, radii = part.tight
                if sharp or radii:
                    bits = []
                    if sharp:
                        bits.append("%d sharp inside corner%s"
                                    % (sharp, "" if sharp == 1 else "s"))
                    if radii:
                        bits.append("inside radi%s %s"
                                    % ("us" if len(radii) == 1 else "i",
                                       ", ".join("R" + fnum(r)
                                                 for r in sorted(set(
                                                     round(r, 3)
                                                     for r in radii)))))
                    notes.append("the outline has %s - the %s mm router "
                                 "leaves R%s there"
                                 % (" and ".join(bits), fnum(ROUTER_DIA),
                                    fnum(0.5 * ROUTER_DIA)))
            if part.contour and len(planned) > 1:
                notes.append("the outline is cut in the first setup only - "
                             "check the piece is still held well enough for "
                             "the second, or cut the contour last")
        out.append((mark, part))
    return out


# ---------------------------------------------------------------------------
# identical panels
# ---------------------------------------------------------------------------

FACE_KIND = {"cyl": "round", "pln": "flat", "srf": "free-form"}
FACE_VALUE = ("box min X", "box min Y", "box min Z",
              "box max X", "box max Y", "box max Z")


def geometry_key(brep):
    """A shape fingerprint, so the same panel is only converted once.

    Two solids match when they are the same shape in the same orientation,
    wherever they sit in the model: everything is measured from the corner of
    the part's own bounding box, so a nested sheet of copies folds into one
    program. Orientation is deliberately *not* normalised -- a copy turned end
    for end carries its holes at the other end and is a different program.

    Returns (counts, size, verts, faces). Only *counts* -- how many vertices,
    and how many faces of each kind -- is exact, and it only says which
    solids are worth comparing. Everything else is a measurement, and
    shape_mismatch compares those within DUP_TOL. They are deliberately not
    rounded to a DUP_TOL grid: a value that falls on a half step (6.705 on a
    0.01 grid, say -- a 4.5 mm bore's flat bottom reports exactly that) lands
    in one cell or the next on floating point noise alone, and identical
    copies came out as different programs.

    Nothing here calls the converter, so a duplicate costs a bounding box and
    a walk over the vertices instead of a full conversion.
    """
    box = brep.GetBoundingBox(True)
    org = (box.Min.X, box.Min.Y, box.Min.Z)

    def rel(p):
        """A point relative to the bounding box corner."""
        return (p[0] - org[0], p[1] - org[1], p[2] - org[2])

    size = rel((box.Max.X, box.Max.Y, box.Max.Z))

    # Vertex positions alone already separate two different panels; the face
    # list adds the radius and axis of every bore, which vertices do not carry.
    verts = [rel(p3(v.Location)) for v in brep.Vertices]

    # (kind, Rhino's face index, radius and axis of a bore, face box)
    faces = []
    for fi, face in enumerate(brep.Faces):
        ok, cyl = face.UnderlyingSurface().TryGetCylinder(TOL)
        if ok:
            kind = "cyl"
            bore = (cyl.Radius,) + canonical_axis(p3(cyl.Axis))
        else:
            ok, _pl = face.TryGetPlane(TOL)
            kind, bore = ("pln" if ok else "srf"), ()
        fb = face.GetBoundingBox(True)
        faces.append((kind, fi, bore, rel(p3(fb.Min)) + rel(p3(fb.Max))))

    kinds = {}
    for f in faces:
        kinds[f[0]] = kinds.get(f[0], 0) + 1
    counts = (len(verts), tuple(sorted(kinds.items())))
    return (counts, size, verts, faces)


def _gap(a, b):
    """How far apart two runs of measurements are: their largest difference."""
    return max([abs(x - y) for x, y in zip(a, b)] or [0.0])


def _face_gap(a, b):
    """How far apart two faces are, or None when they are not the same kind.

    A bore's axis is only a direction up to its sign, so it is compared both
    ways round.
    """
    if a[0] != b[0]:
        return None
    gap = _gap(a[3], b[3])
    if a[2] and b[2]:
        flipped = tuple(-c for c in b[2][1:])
        gap = max(gap, abs(a[2][0] - b[2][0]),
                  min(_gap(a[2][1:], b[2][1:]), _gap(a[2][1:], flipped)))
    return gap


def _unpaired(items, others, pivot, gap):
    """The first of *items* left without a partner of its own in *others*.

    Every item is paired with the closest unused one within DUP_TOL; None
    when they all pair up. *pivot* is one of the measurements *gap* looks at,
    so the search only has to look at the others whose pivot is within
    DUP_TOL of the item's -- the panel can have hundreds of faces.
    """
    order = sorted(range(len(others)), key=lambda j: pivot(others[j]))
    keys = [pivot(others[j]) for j in order]
    used = set()
    for item in items:
        p = pivot(item)
        k = bisect.bisect_left(keys, p - DUP_TOL)
        best = None
        while k < len(keys) and keys[k] <= p + DUP_TOL:
            j = order[k]
            if j not in used:
                g = gap(item, others[j])
                if g is not None and g <= DUP_TOL and (best is None
                                                       or g < best[0]):
                    best = (g, j)
            k += 1
        if best is None:
            return item
        used.add(best[1])
    return None


def _point_text(p):
    return "(%s)" % ", ".join(fnum(c, 4) for c in p)


def shape_mismatch(a, b):
    """None when fingerprint *b* is the same shape as *a* within DUP_TOL.

    Otherwise the first thing found that differs, in words for INFO, with
    *b* as "here" and *a* as "there".
    """
    (counts_a, size_a, verts_a, faces_a) = a
    (counts_b, size_b, verts_b, faces_b) = b
    if _gap(size_a, size_b) > DUP_TOL:
        return "the bounding box is %s here and %s there" % (
            " x ".join(fnum(c, 4) for c in size_b),
            " x ".join(fnum(c, 4) for c in size_a))
    if counts_a != counts_b:
        def tally(counts):
            return ", ".join("%d %s" % (n, FACE_KIND[k])
                             for k, n in counts[1])
        return ("it has %d vertices and %s faces here, %d and %s there"
                % (counts_b[0], tally(counts_b), counts_a[0], tally(counts_a)))

    v = _unpaired(verts_b, verts_a, lambda p: p[0], _gap)
    if v is not None:
        near = min(verts_a, key=lambda w: _gap(v, w))
        return ("the vertex at %s here is %s mm from the nearest one there, "
                "%s" % (_point_text(v), fnum(_gap(v, near), 4),
                        _point_text(near)))

    f = _unpaired(faces_b, faces_a, lambda g: g[3][0], _face_gap)
    if f is not None:
        near = min((g for g in faces_a if g[0] == f[0]),
                   key=lambda g: _face_gap(f, g))
        # name the one measurement that is furthest out
        rows = [(FACE_VALUE[k], f[3][k], near[3][k]) for k in range(6)]
        if f[2]:
            rows.append(("radius", f[2][0], near[2][0]))
        label, here, there = max(rows, key=lambda r: abs(r[1] - r[2]))
        if abs(here - there) <= DUP_TOL:
            if f[2] and _face_gap(f, near) > DUP_TOL:
                return ("the %s face %d is a bore along %s here, %s there"
                        % (FACE_KIND[f[0]], f[1], _point_text(f[2][1:]),
                           _point_text(near[2][1:])))
            # its nearest match there was already taken by another face
            return ("the %s face %d here has no face of its own there - the "
                    "one it matches is already taken by another face here"
                    % (FACE_KIND[f[0]], f[1]))
        return ("the %s face %d has its %s at %s here, %s there - %s mm "
                "apart" % (FACE_KIND[f[0]], f[1], label, fnum(here, 4),
                           fnum(there, 4), fnum(abs(here - there), 4)))
    return None


# ---------------------------------------------------------------------------
# naming and reporting
# ---------------------------------------------------------------------------

def panel_size(brep):
    """Length and width the way the converter would place the piece.

    Only needed for a solid the converter threw out: the cut list still wants
    a line for it, and the bounding box is all that can be had.
    """
    box = brep.GetBoundingBox(True)
    lx, ly = box.Max.X - box.Min.X, box.Max.Y - box.Min.Y
    if LONG_X and lx < ly:
        lx, ly = ly, lx
    return lx, ly


def grain_size(lx, ly, along_grain):
    """(Lungime, Latime): the placed X and Y sizes, the one along the grain
    first -- swapped for a piece whose grain runs across its first side."""
    return (lx, ly) if along_grain else (ly, lx)


def table_row(material, ident, lx, ly, along_grain, qty, name="",
              edge_mats=None):
    """One cut list line.

    Lungime is the dimension along the grain, so the two sizes swap for a
    piece laid across it -- the same swap as turning the panel 90 deg. The
    name is free text, so a separator or a line break in it is made a space
    rather than split the line; so are the banding materials, which follow
    in L-1, L-2, W-1, W-2 -- see table_edges.
    """
    lungime, latime = grain_size(lx, ly, along_grain)
    name = " ".join(name.replace(TABLE_SEP, " ").split())
    edges = [" ".join(m.replace(TABLE_SEP, " ").split())
             for m in table_edges(edge_mats or {}, along_grain)]
    return TABLE_SEP.join([material, str(ident), fnum(lungime),
                           fnum(latime), str(qty), name] + edges)


def name_rows(members):
    """[(name, qty), ...] for the solids folded into one program.

    The name is part of the identical-panel test, so the copies of one
    program all carry the same name, or none, and this gives one line with
    the program's total. It still adds up per name, so a line per name would
    come out should copies with different names ever be folded together.
    """
    rows = {}
    for entry in members:
        rows[entry[9]] = rows.get(entry[9], 0) + entry[3]
    return list(rows.items())


# The label a file name gives the side facing the operator: face or back
# -- F and B as the setups call them.
FACING_MARK = {"F": "face", "B": "back"}


def file_name(ident, part, mark, qty, along_grain):
    """<ID>_<face|back>_x<quantity>_<Lungime>x<Latime>.mpr

    The sizes are the cut list's, grain-wise first -- see grain_size -- not
    the program's X and Y, so a file and its cut list line read the same.
    """
    lungime, latime = grain_size(part.lx, part.ly, along_grain)
    return "%s_%s_x%s_%sx%s%s" % (ident, FACING_MARK[mark], qty,
                                  fnum(lungime), fnum(latime), EXT)


def copy_label(entry):
    """How a folded-in copy is named in INFO.

    A copy that carried an ID of its own is called by it. One that did not
    has no number any more -- the numbers now count programs, not solids --
    so it is called by where it sat in the input instead.
    """
    return entry[2] if entry[6] else "input %s" % entry[2]


def describe(ident, qty, setups, copies=(), material="", along_grain=True,
             names=()):
    _mark, first = setups[0]
    lines = ["%s   %s x %s x %s mm   x%s   %d file%s"
             % (ident, fnum(first.lx), fnum(first.ly), fnum(first.lz), qty,
                len(setups), "" if len(setups) == 1 else "s")]
    if len(names) == 1 and names[0][0]:
        lines.append("  %s" % names[0][0])
    elif len(names) > 1:
        lines.append("  %d names, a cut list line each: %s"
                     % (len(names), ", ".join("%s x%s" % (nm or "no name", q)
                                              for nm, q in names)))
    if material or not along_grain:
        lines.append("  %s%s"
                     % (material or "no material given",
                        "" if along_grain else
                        " - turned across the grain, so the cut list reads "
                        "%s x %s" % (fnum(first.ly), fnum(first.lx))))
    if copies:
        names = [copy_label(c) for c in copies]
        shown = ", ".join(names[:8]) + (", ..." if len(names) > 8 else "")
        lines.append("  %d identical solid%s folded in (%s) - converted once, "
                     "their quantities are in the x%s above"
                     % (len(copies), "" if len(copies) == 1 else "s",
                        shown, qty))
        given = [c[2] for c in copies if c[6]]
        if any(name != ident for name in given):
            lines.append("  note: the copies did not all carry the same ID - "
                         "the programs are named after %s" % ident)
    width = max(len(ORIENT_NAME[(m, p.turned)]) for m, p in setups)
    for mark, part in setups:
        counts = {}
        for _mid, name, _p in part.macros:
            counts[name] = counts.get(name, 0) + 1
        detail = ", ".join("%d x %s" % (v, k)
                           for k, v in sorted(counts.items()))
        if part.contour:
            detail += (", " if detail else "") + "contour"
        if part.bands:
            detail += ((", " if detail else "") + "banding marked on the "
                       + side_list(EDGE_NAME[e] + (" (%s)" % part.band_mats[e]
                                                   if e in part.band_mats
                                                   else "")
                                   for e in part.bands))
        lines.append("  %s  %-*s %s"
                     % (mark, width, ORIENT_NAME[(mark, part.turned)],
                        detail or "no machining"))
    for note in dict.fromkeys(first.notes):
        lines.append("  note: %s" % note)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Grasshopper plumbing
# ---------------------------------------------------------------------------

def branches_of(tree):
    """Work whether the input access is Tree, List or Item."""
    if tree is None:
        return []
    if hasattr(tree, "Branches") and hasattr(tree, "Paths"):
        return list(zip(list(tree.Paths), [list(b) for b in tree.Branches]))
    if isinstance(tree, (list, tuple)):
        return [(GH_Path(0), list(tree))]
    return [(GH_Path(0), [tree])]


class SideInput(object):
    """ID / QTY looked up by branch first, then by running part number.

    So the inputs can be wired either way: a tree matching B branch for
    branch, or one flat list in the same order as the parts.
    """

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
    """A per-part input flattened to one value per part, in input order.

    PLN and MAT are plain lists running parallel to the parts, so unlike ID
    and QTY there is nothing to match up by branch: whatever comes in is read
    straight through in order.
    """
    out = []
    for _path, items in branches_of(values):
        out.extend(items)
    return out


def at(values, n, default):
    """Item *n* of a per-part list, or the default past its end."""
    if n < len(values) and values[n] is not None:
        return values[n]
    return default


def clean(text):
    """Keep a piece ID usable as a file name."""
    out = []
    for ch in str(text).strip():
        out.append(ch if (ch.isalnum() or ch in "-+.") else "_")
    return "".join(out).strip("_") or "part"


def model_prefix(values):
    """FILE -> (the model suffix or "", a line for INFO or None).

    FILE is OrderNumber-ModelPrefix-fitting, maybe with a folder in front
    and an extension behind: the second part is the suffix. No os.path --
    the name may be a Windows path read anywhere, and the fewer imports the
    easier ShapeDiver's review.
    """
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
                    "- the programs are numbered without a model suffix"
                    % text)
    prefix = clean(parts[1])
    return prefix, ("model suffix %s, from FILE %s - programs %d%s, %d%s "
                    "..." % (prefix, base, FIRST_ID, prefix, FIRST_ID + 1,
                             prefix))


def default_id(path, j, count):
    """No ID wired: where the solid sat in the input, by branch path.

    Only used to point at a solid in INFO -- the programs themselves are
    numbered in order as they are written.
    """
    base = str(path).strip("{}").replace(";", "-").strip()
    return "%s-%d" % (base, j) if count > 1 else base


# Everything but B is optional: the component still runs with only B wired.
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

MPR = DataTree[object]()
NAME = DataTree[object]()
INFO = DataTree[object]()
TABLE = DataTree[object]()
TABLE.Add(TABLE_SEP.join(TABLE_HEADER), GH_Path(0))
MAP = DataTree[object]()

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
taken = {}
n = 0
position = 0                        # index in the flattened B, empty items too

# Read the whole input first: identical solids have to be found before any of
# them is converted, so the shape is only put through the planner once.
# (path, brep, ident, qty, material, along_grain, explicit, bands,
#  band_notes, panel name, band materials, index in the flattened B),
#  in input order
entries = []
for path, items in branches_of(B):
    for j, brep in enumerate(items):
        position += 1
        if brep is None:
            continue
        try:
            given = ids.get(path, j, n)
            explicit = given is not None
            ident = (clean(given) if explicit
                     else default_id(path, j, len(items)))
        except Exception:
            explicit = False
            ident = "part-%d" % n

        try:
            qty = max(1, int(round(float(qtys.get(path, j, n)))))
        except Exception:
            qty = 1

        material = str(at(materials, n, "")).strip()
        panel_name = str(at(panel_names, n, "")).strip()
        # The grain runs along the plane's Y axis. Without a plane to read it
        # on, the piece runs along the grain, as it did with DIR unwired.
        plane = at(planes, n, None)
        try:
            along_grain, grain_why = grain_along(brep, plane)
        except Exception as exc:
            along_grain, grain_why = True, "grain could not be read: %s" % exc

        # Banding: the sides of the part's plane, turned into the ways they
        # face in the world. None when it cannot be read -- that part then
        # gets no marks and a WARNING, never marks on a guessed edge.
        pattern = at(patterns, n, None)
        sides, why = band_pattern(pattern)
        bands = None
        facing = None
        if why is None:
            try:
                facing, why = band_world_sides(sides, plane)
                if facing is not None:
                    bands = frozenset(facing.values())
            except Exception as exc:
                why = "banding could not be read: %s" % exc
        if why is not None:
            band_notes = ["WARNING: %s - no banding marks written" % why]
        elif sides:
            band_notes = ["banding %s: the %s side%s of the plane"
                          % (str(pattern).strip(), side_list(sides),
                             "" if len(sides) == 1 else "s")]
        else:
            band_notes = []

        # Banding materials: BANDTYPE's code for each side BAND bands, named
        # on BAND_MAP and hung on the same world directions as the marks.
        # They add to the marks and the cut list, never move them: without
        # readable banding there is nothing to hang a material on.
        band_mats = {}
        if facing and band_codes:
            codes, why = band_types(at(band_codes, n, None))
            if why is not None:
                band_mats = None
                band_notes.append("WARNING: %s - no banding materials" % why)
            elif codes is None:
                band_mats = None
                band_notes.append("WARNING: banded, but no banding type on "
                                  "BANDTYPE - no banding materials")
            else:
                band_mats, mat_notes = band_materials(facing, codes,
                                                      band_mapping)
                band_notes.extend(mat_notes)

        # PLN unwired altogether gets one line for all parts, below.
        if grain_why is not None and planes:
            band_notes.append("WARNING: %s - taken along the grain, the long "
                              "side first" % grain_why)

        entries.append((path, brep, ident, qty, material, along_grain,
                        explicit, bands, band_notes, panel_name, band_mats,
                        position - 1))
        n += 1

if n and not planes:
    INFO.Add("WARNING: PLN is not wired - every piece is taken along the "
             "grain, the long side first", GH_Path(0))

# MAT, PNAME, BAND, PLN and BANDTYPE run part for part with B. A list of
# another length still works -- the parts past its end are along the grain,
# with no material, no name and no banding -- but it is almost always a
# wiring mistake, so it is said out loud.
for label, values in (("MAT", materials),
                      ("PNAME", panel_names), ("BAND", patterns),
                      ("PLN", planes), ("BANDTYPE", band_codes)):
    if values and len(values) != n:
        INFO.Add("WARNING: %d part%s but %d value%s on %s - %s takes one "
                 "value per part, in the same order"
                 % (n, "" if n == 1 else "s", len(values),
                    "" if len(values) == 1 else "s", label, label),
                 GH_Path(0))

# Group by shape, keeping the order the parts came in. The first solid of a
# group is the one converted; the rest only add to its quantity.
groups = []                         # lists of indices into entries
shapes = []                         # per group: its first solid's fingerprint
apart = {}                          # group -> (earlier group, why not in it)
for i, entry in enumerate(entries):
    sig = None
    if MERGE_IDENTICAL:
        try:
            sig = geometry_key(entry[1])
        except Exception:
            sig = None              # unreadable shape: leave it on its own
    home = None
    if sig is not None:
        for g, other in enumerate(shapes):
            first = entries[groups[g][0]]
            # Name, material, grain and banding are part of what makes two
            # pieces the same: the very same shape under another name (a
            # left and a right side), cut from another board, turned across
            # the grain or banded on other edges, or with another banding
            # material, is a piece of its own however well the solids match.
            if (other is not None and other[0] == sig[0]
                    and first[9] == entry[9]
                    and first[4] == entry[4] and first[5] == entry[5]
                    and same_bands(first[7], entry[7])
                    and same_band_mats(first[10], entry[10])
                    and shape_mismatch(other, sig) is None):
                home = g
                break
    if home is not None:
        groups[home].append(i)
        continue
    # A piece the size of one already seen that still gets a program of its
    # own looks like a copy that failed to fold in, so INFO says what kept
    # them apart -- the first such piece, whether it was the shape, the
    # material, the grain or the banding.
    if sig is not None:
        for g, other in enumerate(shapes):
            if other is None or _gap(other[1], sig[1]) > DUP_TOL:
                continue
            first = entries[groups[g][0]]
            why = shape_mismatch(other, sig)
            if why is None and first[9] != entry[9]:
                why = ("it is named %s here and %s there"
                       % (entry[9] or "nothing", first[9] or "nothing"))
            elif why is None and first[4] != entry[4]:
                why = ("it is cut from %s here and %s there"
                       % (entry[4] or "no material given",
                          first[4] or "no material given"))
            elif why is None and first[5] != entry[5]:
                why = ("it is laid %s the grain here and %s it there"
                       % ("along" if entry[5] else "across",
                          "along" if first[5] else "across"))
            elif why is None and not same_bands(first[7], entry[7]):
                why = ("it is banded %s here and %s there"
                       % (bands_text(entry[7]), bands_text(first[7])))
            elif why is None:
                why = ("it is banded %s here and %s there"
                       % (band_mats_text(entry[10]),
                          band_mats_text(first[10])))
            elif (first[9] != entry[9]
                  or first[4] != entry[4] or first[5] != entry[5]
                  or not same_bands(first[7], entry[7])
                  or not same_band_mats(first[10], entry[10])):
                continue            # another shape and another piece anyway
            apart[len(groups)] = (g, why)
            break
    groups.append([i])
    shapes.append(sig)

# Folding copies in must not eat the numbers of the pieces after them, so the
# programs are numbered by group: one number per program, 1, 2, 3 ... with no
# gaps, followed by FILE's model suffix if it has one. An ID wired on ID is the
# piece's own and is left alone.
idents = []                         # per group, what its programs are named
for g, members in enumerate(groups):
    entry = entries[members[0]]
    path, brep, ident = entry[0], entry[1], entry[2]
    material, along_grain, explicit = entry[4], entry[5], entry[6]
    copies = [entries[i] for i in members[1:]]
    qty = sum(entries[i][3] for i in members)
    rows = name_rows([entries[i] for i in members])
    number = g + FIRST_ID           # which program this is
    if not explicit:
        ident = str(number) + prefix
    idents.append(ident)
    # MAP: this program's branch, the input indices of every solid it covers.
    for i in members:
        MAP.Add(entries[i][11], GH_Path(g))
    try:
        setups = brep_to_setups(brep, entry[7], entry[8], entry[10])
        # along_grain is read against the long side; a piece laid short
        # side on X for its grooves has the grain the other way round on X.
        if setups[0][1].across:
            along_grain = not along_grain
        for mark, part in setups:
            name = file_name(ident, part, mark, qty, along_grain)
            if name in taken:
                taken[name] += 1
                stem = name[:-len(EXT)] if EXT else name
                name = "%s(%d)%s" % (stem, taken[name], EXT)
                INFO.Add("WARNING: two pieces asked for the same file "
                         "name - the second is now %s. Give them "
                         "distinct IDs." % name, path)
            else:
                taken[name] = 1
            MPR.Add(render_mpr(part), path)
            NAME.Add(name, path)
        INFO.Add(describe(ident, qty, setups, copies, material, along_grain,
                          rows), path)
        first = setups[0][1]
        for panel_name, row_qty in rows:
            TABLE.Add(table_row(material, ident, first.lx, first.ly,
                                along_grain, row_qty, panel_name,
                                first.band_mats), GH_Path(0))
    except Exception as exc:
        MPR.Add(None, path)
        NAME.Add(None, path)
        INFO.Add("ERROR: %s" % exc, path)
        # No program, but the piece was still ordered: keep it in the cut
        # list, sized from its bounding box.
        try:
            lx, ly = panel_size(brep)
            # Its banding materials as they would lie face up and long
            # side to X, the way panel_size reads the piece.
            box = brep.GetBoundingBox(True)
            quarter = LONG_X and (box.Max.X - box.Min.X
                                  < box.Max.Y - box.Min.Y - GEO_TOL)
            edge_mats = band_mat_edges(entry[10], quarter, "B", False)
            for panel_name, row_qty in rows:
                TABLE.Add(table_row(material, ident, lx, ly, along_grain,
                                    row_qty, panel_name, edge_mats),
                          GH_Path(0))
        except Exception:
            pass
    if g in apart:
        other, why = apart[g]
        INFO.Add("%s   same size as %s but not folded into it: %s (DUP_TOL "
                 "is %s mm)" % (ident, idents[other], why, fnum(DUP_TOL, 4)),
                 path)
    for copy in copies:
        cpath, cqty = copy[0], copy[3]
        INFO.Add("%s%s   identical to %s - no program of its own, its x%s is "
                 "in that one" % (copy_label(copy),
                                  " (%s)" % copy[9] if copy[9] else "",
                                  ident, cqty), cpath)

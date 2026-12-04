# CAD: the flat parts

The base plates, the top panels and the helper enclosures' tops are laser-cut from clear acrylic, and the jigs and
enclosure bases are printed. Every one of them, and its drawing, is made by [`forge`](../forge/README.md) from data
kept beside the part, so it can be changed and checked without drawing it by hand.

**Each part's data is its own file:**

| Part | Its data | What forge makes from it |
|---|---|---|
| a board's top | `CAD/Tops/<board>/Rev X/<board> Top.json` | `<board> Top.svg` and `.stl`, `<board> Top Mockup.png`, and `CAD/Drawings/<board>/Rev X/<board> Top Drawing.svg` and `.png` |
| an enclosure's top | `CAD/Enclosures/<board>/Rev X/Top.json` | `Top.svg` and `.stl`, `Top Mockup.png`, and `CAD/Drawings/<board>/Rev X/<board> Enclosure Top Drawing.svg` and `.png` |
| a plate | `CAD/Parts/<Plate>/<Plate>.json` (kind `plate`) | `<Plate>.svg` and `.stl` beside it, `CAD/Drawings/<Plate> Mounting Drawing` and `<Plate> Drawing`, each SVG and PNG |
| a keyswitch jig | `CAD/Parts/<Jig>/<Jig>.json` | `<Jig>.svg` and `.stl`, and `CAD/Drawings/<Jig> Drawing.svg` and `.png` |
| an enclosure's base | `CAD/Enclosures/<board>/Base.json` | each revision's `CAD/Drawings/<board>/Rev X/<board> Enclosure Base Drawing.svg` and `.png`, and its `Base.stl` once that drawing is approved |
| an enclosure for several boards: its base | `CAD/Enclosures/<name>/Base.json` (kind `group enclosure base`) | `CAD/Drawings/<name>/<name> Enclosure Base Drawing.svg` and `.png`, and `CAD/Enclosures/<name>/Base.stl` once that drawing is approved |
| an enclosure for several boards: its top | `CAD/Enclosures/<name>/Top.json` | `Top.svg` and `.stl`, `Top Mockup.png`, and `CAD/Drawings/<name>/<name> Enclosure Top Drawing.svg` and `.png` |
| the cart shell | `CAD/Parts/<Shell>/<Shell>.json` (kind `cart shell`) | `CAD/Drawings/<Shell> Drawing.svg` and `.png`, `Cart Label Template.svg` and `.pdf`, and `<Shell> Back.stl` and `<Shell> Front.stl` once that drawing is approved |
| a printed part: the Corner, the Reset Button, the Center Support, the Cable Bridge, the VGA Adapter | `CAD/Parts/<folder>/<Part>.json` (kind `printed part`) | `CAD/Drawings/<Part> Drawing.svg` and `.png`, and `<Part>.stl` beside the data once that drawing is approved |
| a printed part that goes with an enclosure: a button, the D-pad | `CAD/Enclosures/<board>/<Part>.json` (kind `printed part`) | `CAD/Drawings/<board>/<board> <Part> Drawing.svg` and `.png`, and each revision's `Rev X/<Part>.stl` once that drawing is approved |
| the cartridge label's symbols | `CAD/Parts/<Shell>/Symbols/Symbols.json` | an SVG for each symbol in each style, each BIOS release and each joined pair, beside it |
| the keycap sheets | `CAD/Parts/Keycaps/Keycaps.json` | `<Machine> Keycaps.svg` and `.pdf` |

A part's data says when the owner approved its drawing (`"approved"`; for a board's base, a date for each revision); until
then the drawing says it is a draft. A drawing is for people: it shows the part, its dimensions and what each opening
and hole is for, never why the tooling made it so (owner, 2026-12-01).

**A top's data is the top as it is cut:** its size and outline, each opening (a rounded rectangle, or the polygons it
is cut as, or none where it is a notch in the outline) with what it is for, and each hole. It is proposed by the rules
(`tops.py`, below) and written by `forge derive`, reviewed on its drawing and mock-up, and only then built. Its `spec`
is what a person decides and no rule gives, as the rules read it (below); `derived` names the PCB and 3D model its
shape came from, so `forge status` says when one changes and the top should be re-derived, and holds the rules' notes
for agents (`forge explain` shows them).

**To change an opening, edit the data file** (owner, 2026-12-02). When the board hasn't changed and you know what the
opening should be, as when a margin here changes, change that opening's `box` and `cut` (and the outline's points,
where it's a notch) in each top it's in, take out `approved`, change the rule in `standards.json` so the next derive
agrees, and run `forge make` on that top. `forge derive` writes every opening afresh, the ones nothing changed included: it's for a
board that changed, or a new one, after `forge measure`. `forge status` says `derive` for every top when `standards.json` changes; only the
tops the change reaches need anything.

## Where a part's numbers come from

```
 PCB + STEP ── forge measure (one board, when its outline, holes or parts changed) ──▶ CAD/Boards/<Board>/Rev X/Outline.json, Parts.json
 a part's own data file, and the measured data of the boards it names ── forge make ──▶ its cut file, its STL, its drawing
```

A part is made from data files alone. Nothing under `cad/` or `printed/` reads a PCB or a STEP but the mock-ups, which are pictures of the
board, and nothing reads a cut file back in: the STL and the cut file come from the same data.

## What's here

| File | What it does |
|---|---|
| `topdata.py` | A top's data file: `derive` (forge derive) applies the rules to the board's measured data and the spec and writes the shape; `cut` and `stl` (forge make) write the cut file and its STL from the data alone. |
| `tops.py` | The rules a top's shape is derived by, from its board's measured data and its spec: the openings, merged and kept clear of the mounting holes. Run by `forge derive`, never by `forge make`. |
| `mockup.py` | A top's mock-up, from its data: the board rendered top-down by KiCad, to scale and turned as it sits, with the top over it as frosted acrylic, and any part the data says it covers marked, red if it's taller than the standoffs and orange if a builder reaches it. At most 2000 px wide, in 256 colours (owner, 2026-11-29). |
| `dimensioned.py` | The dimensioned drawings: the plate's, each top's, each jig's and each base's, from the same data as the part, with the drawing's status from the part's data. |
| `keycaps.py` | The keycap legend sheets, for each sheet `CAD/Parts/Keycaps/Keycaps.json` lists: one set laid out like the keyboard, every legend its key's true size (12.5 mm for 1u, `u × 19.05 − 6.55` wider), the keyboard's spacing closed up only as far as the page needs, every column kept in line. Each key's legend is its switch's value on the PCB, its width the footprint's; `keycaps.json` beside it holds the printed forms (BACKSPACE as ←) and sizes. A one-character legend is black on white with its shifted character above it, read from the keyboard firmware's shift table; any other is white on black (owner, 2026-11-29). The check fails when a listed revision's keys aren't the drawn one's (within 0.3 mm; an `unlabelled` revision by place only) or a value has no printed form. US Letter landscape, kept inside A4's page too, printed at 100%. |
| `keycaps3d.py` | The keycaps in 3D: a cap for each width and colour and a legend for each printed legend, gzipped STEP (`.stpZ`) in `Models/`, every one the boards on the keycap sheets use; and the editor that stands them on each key switch of a board's PCB, centred on the switch. The legend is drawn by `keycaps.py`'s own code, so a cap and its sheet can't disagree; the cap's shape and colours are `keycaps.json`'s `model`. A key's top window goes round its switch, under the cap (`tops.py`). |
| `jigs.py` | The keyswitch jigs: a printed plate with a square hole for every key switch, that holds the switches square while they are soldered, from `CAD/Parts/<Jig>/<Jig>.json` and the measured data of the boards it names. Each switch hole is on its switch's 4 mm centre hole; the outline is a box or a union of boxes, less any notch for a part the builder may fit first (cut from that part's courtyard); the jig has a hole wherever a listed board has one it names. It fails when a listed revision's keys aren't the first board's (within 0.01 mm, or the tolerance its `near` gives), a named hole isn't there, or a hole or switch hole comes within the web of another or of the edge. |
| `bases.py` | The enclosure bases: the printed tray a helper board screws into, off the plate, under its enclosure top, from `CAD/Enclosures/<board>/Base.json` and the board's measured data. A floor, the board's outline grown by the wall; a rim round the board, which drops into it; and a boss under each mounting hole, sized by the hole's drill, for the board to rest on. A boss that touches a straight edge of the rim joins it by its own width (a D-shaped pad), one on a corner follows the corner's curve, and every boss's foot is rounded into the floor, as Fusion's bases have them. The revisions `Base.json` lists must share their outline and holes, so one base fits them all; each revision's folder gets its own `Base.stl`, made only once the owner approves that revision's drawing, as C8 makes a part from its drawing. It fails when a revision's outline or holes differ, a part is on the board's underside, a hole's drill has no boss, or a boss runs off the base or into the rim. Needs a board that's a rounded rectangle. |
| `groups.py` | An enclosure for several boards together (the KIM's Keypad LCD Helper and Keypad Helper): one base and one top over them all, off the plate. Its `Base.json` holds its own layout (its `gap`, if given, closes the boards up front to back to that many mm), and each board with the revisions it holds. Each board drops into its own pocket, the box round its revisions' outlines, so one base fits every revision. The top is `tops.py`'s rules applied to every revision of every board at once: a part's openings from two revisions overlap and become one, so one top fits every pairing. Each opening's `refs` are `board|reference`. It fails when a board isn't in the layout, its revisions' holes differ, a part is on a board's underside, or a revision's outline lies outside its pocket. |
| `shells.py` | The cart shell: two printed halves round a cart, symmetrical about the card, and the cartridge label's template, from `CAD/Parts/<Shell>/<Shell>.json`, the card edge standard and the carts' measured data. Two screws from the back, through the card's M3 holes, cut their own thread in the front half; two printed pins take its M2 holes; a lip and two snap tabs close the rest; a sleeve goes over the card connector. The label's place is a shallow groove in the front. The drawing's views and sections are cut from the solids themselves. It fails when a listed revision's outline or holes don't fit, a part or a lead is where a post is, the screw doesn't suit its holes or its post, the sleeve doesn't go over the connector or through a top's slot opening, or the label runs off the front. |
| `symbols.py` | The cartridge label's symbols, from `CAD/Parts/<Shell>/Symbols/Symbols.json`: tiles that say what hardware a program on a cartridge expects. Solid is needed, outline is used if fitted, joined is either one (owner, 2026-12-02). The words are Bebas Neue's outlines. The label's template draws the strip they go in from the same data, and fails if they run past its safe area. |
| `plate.py` | A plate from its data: its outline, its holes and what uses each one in each build, and its cut file. |
| `drawing.py` | The mounting drawing: the build, the numbered holes, the boards, the hardware each build needs, counted from each hole's kind, and how a hole goes together. |
| `assembly.py` | Reads each plate's data, places each board as measured, and checks it: every board hole on a plate hole or a listed position, the margin and gaps kept. `-v` lists every plate hole and what uses it. |
| `shared.py` | Checks that a part kept in more than one repository (a file under `CAD/Parts/`, but the Keycaps) is the same bytes in each. |
| `standards.json` | The family's standards, below, as numbers. A plate's data can override one for its own plate, and says why. |
| `parts.py` | forge's make functions for the plates, the jigs, the bases, the cart shell, its label's symbols and the keycap sheets: one function an output. |
| `modules.py` | A module's 3D model, from its data file beside it in `Models/`: a part that plugs into a DIP socket in place of a chip, which KiCad's library has no model for (the pico9918, the ARMSID, the DS1511Y). A board on pin headers, with its parts and its name, or a body on a chip's leads, in KiCad's DIP model's frame, coloured; the name in Bebas Neue, never another project's artwork. `chips.py` seats it in each socket whose Value names it, and a module's top window goes round the socket under it (`tops.py`). |
| `shunts.py` | The jumper shunts in 3D: the shunt's model, a STEP in `Models/` made from its data file beside it (kind `shunt model`): the 2-pin shunt every BOM orders, black, open on top, its size from its maker's drawing; and the editor `forge apply shunts REPO "Board" REV` that seats one on each pair of header pins a builder fits a shunt on, by `shunts.json`: each revision's header jumpers, from `Tools/data/jumpers.json`'s "What to do" and the build guides, each pair with a net one of its pins carries, which the PCB must agree with. A header left empty as built has no pairs, and one no document gives a setting for is null and gets no shunt. Models only, like `chips.py`: running it twice changes nothing, and `--remove` gives the file back. `shunts.py --check` lists every header jumper and fails where the data and `jumpers.json` (the BOM's shunt count) or a PCB disagree. |
| `cards.py` | The memory cards in 3D: a CompactFlash card (Type I) and an SD card, each a STEP in `Models/` made from its data file beside it (kind `card model`): a dark body with a light label let into its top and its name in Bebas Neue, the CompactFlash card's contact holes and keying grooves, the SD card's cut corner, notch, write-protect slider and pads, sized from the card makers' published drawings of the CompactFlash Association's and SD Association's cards; no maker's name or artwork. The editor `forge apply cards REPO "Board" REV` puts the card in each CompactFlash and SD socket, fully inserted, by `cards.json`: one rule a socket footprint, measured from the socket's own 3D model as the footprint places it (the face the card's front stops on, and the line it is centred on: a CompactFlash socket's pins, an SD socket's slot floor), which every footprint must still have. Models only, like `chips.py`: running it twice changes nothing, and `--remove` gives the file back. `cards.py --check` lists every card socket on every board; the forge check `card-fit` (`cards.py --fit`) builds each socket and its card as solids and fails on an overlap, a card not touching its stop or not held every way, or a card lower into the board than `cards.json` allows. |
| `plugs.py` | The pins of the DIP plugs in 3D: a small board that plugs into a DIP socket (the ACE Alliance RAM Patch, the RTC Adapter, the ACE RAM Patch Rev 1.0) does it on two strips of machined round pins, in a `DIP-28 Plug` footprint, which KiCad draws bare, or a plain DIP footprint, which KiCad draws with a chip on it; the ACE RAM Patch Rev 1.1 hangs under the ACE Board on the same strips. The pins' model, a STEP in `Models/` made from its data file beside it (kind `plug model`): each row's black plastic strip under the board, and each gold pin's shoulder, head and tail, sized from the maker's drawing of the strip every BOM orders (Mill-Max's 800 series), drawn in the footprint's own frame (pin 1 at the origin, z 0 the board's top) for one board thickness, its strips below the board (a plug) or above it (a header under another board, mirrored). Four models: `DIP-28 Plug Machined Pins`, its tails standing out of the top as soldered; `DIP-28 Plug Machined Pins Trimmed`, cut flush, for a build that trims them; `DIP-14 Plug Machined Pins`; and `DIP-14 Header Machined Pins`, its heads clipped above the board it is soldered into. The editor `forge apply plugs REPO "Board" REV` puts the model on each plug footprint by `plugs.json`: one rule a footprint, and, by revision and reference, a footprint whose build differs or that isn't a plug footprint, with the model block it `replaces` (KiCad's chip), which `--remove` puts back as it was. It checks every pad against the model's pins and the board's thickness against the model's. Models only, like `chips.py`: running it twice changes nothing, and `--remove` gives the file back. `plugs.py --check` lists every plug and fails on a footprint that looks like a plug with no rule, a pad off its pin, or a board of another thickness. |
| `breadboards.py` | The solderless breadboards in 3D: a breadboard's model, gzipped STEP (`.stpZ`) in `Models/` made from its data file beside it (kind `breadboard model`), one generator for every size: a block on its tape with a hole through its top skin for every tie point over a dark block for the contacts, the centre channel, and, where the data has them, the power rails in groups of five with their red and blue lines, the seams, and the column numbers, row letters and rails' signs in Bebas Neue. The KIM Board's two full-size breadboards (`Breadboard 830 White`, the owner's caliper measurements, the layout read from the owner's photo) and the Prototype Card's minis (`Breadboard 170 Black`, the BOM's breadboard by its maker's page). The editor `forge apply breadboards REPO "Board" REV` stands them by `breadboards.json`: on each footprint drawn for a breadboard (the Breadboard Mini), on its origin; or, where a board has no footprint for them, on a carrier footprint that never moves (the KIM Board's mounting hole H9), offset to the area a plate's data gives them (its feature box split into rows, each row the model's own size), which the board's named rule area must hold. A mounting hole is measured as a hole, so the breadboards stay out of `Parts.json` and no top is cut round them. Models only, like `chips.py`: running it twice changes nothing, and `--remove` gives the file back. `breadboards.py --check` lists every breadboard and fails on a footprint that looks like a breadboard with no rule, an area that isn't the breadboards' size, or a breadboard outside its rule area. |
| `hardware.py` | The hardware in 3D: the nylon standoffs, screws, nuts and washers and the rubber feet, each piece the repository's plates' mounting drawings count, as STEP in `Models/`, black as the made machines' is; their shapes, under the drawings' own names, are `hardware.json`'s, nominal sizes (the standoffs' hex and the foot's height typical, not measured). It places every piece of a plate's builds from the same stacks the mounting drawing counts, so the two can't disagree: heights from the standards and the board's measured thickness, a printed part's screws, nuts and feet where its own cut steps put them (its frame placed by `hardware.json`'s `parts`). `hardware.py REPO` lists each plate's pieces and checks them against the drawing's counts. |
| `adapters.py` | The pico9918's video adapters in 3D (the VGA, HDMI and SCART adapters), each a STEP in `Models/` made from its data file beside it (kind `adapter model`): the board, its socket (the VGA socket blue, as the owner's is) and its flat cable's socket as simple solids, coloured, measured from the pico9918 project's published Gerbers and placement files, or the owner's adapter and printed holders where nothing is published; no text, and none of the pico9918's artwork. It places each adapter in its printed holder on every board that takes one, from `adapters.json`: the holder's frame on the board from the two holes it bolts to, the adapter in the holder from the adapter's own holes, in the board's frame (the PCB file's x and y, z up from the board's top face), and in a plate's frame for a board on a plate. The VGA adapter is every board's default. The check builds the board, the holder and the adapter as solids and fails on an overlap that `adapters.json`'s misfits don't list, an adapter resting on nothing, or holes that don't line up. The flat cable isn't modelled. |
| `cables.py` | The cables inside each computer, from `cables.json`: the survey of every cable of each page build and of the other documented builds (its kind, its two ends by board, revision and reference, its length where a document gives one, its colours, where each fact comes from, and what no document says), and a 3D model of a cable from its two ends' measured places and a few route hints, so a moved connector moves the cable. A ribbon is its wires side by side, each a round-edged strip coloured from wire 1 on pin 1 (rainbow, as the photos show), with an IDC plug in each box header, its key on the notch's side; route `under` folds it back over each plug's top, down past the header's shroud, round the board's edge and along the plate under the boards between. A flat flexible cable is one thin strip with a stiffener at each end; route `ffc` runs it from the pico9918's socket to its video adapter's, level, then down into the adapter's. Each model is gzipped STEP in the cable's frame, a board's or a plate's. `cables.py REPO` lists the repository's cables and each modelled one's route and length; `--fit` builds it as solids with the boards, the parts' measured profiles, the plate, the Corners, the tops, the hardware, the module and the adapter and its holder, and gives every overlap in mm³. A pilot: two cables are modelled (the ACE's flat cable, the DEV's bus ribbon), none is in `Models/` or a mock-up yet. |
| `boards.py` | Reads a board's measured data (`forge measure`, `Tools/measure/`). |
| `flat.py` | A flat part's shape as points, from its data: what its STL is extruded from and its mock-up drawn with. |
| `solid.py` | A flat part's STL from its shape: each plate, top and enclosure top one 3 mm layer, for a builder who prints the part instead of cutting it (a slicer stretches it for a thicker part); a jig at its own thickness. |

```sh
zsh Tools/forge/setup.sh                              # once: the Python that reads the STEP models and writes the STLs
Tools/forge/forge status                              # what's stale here, and why
Tools/forge/forge make                               # make it
Tools/forge/forge derive "top/ACE Board/1.1"          # propose a top's shape afresh, by the rules, for review
python3 Tools/cad/assembly.py -v                      # check each plate's data, and list every plate hole and what uses it
```

## The CAD folder

Each machine's `CAD/` holds:

- **`Parts/<Part>/`**: the parts of the whole computer, a folder each: its plates, the printed `Corner`, `Reset
  Button`, `Center Support`, `Cable Bridge` and `VGA Adapter` (a retainer with the part it holds), the VCS's `Cart
  Shell`, the `Keycaps` legend sheets, and the keyswitch jigs, the ACE's and the COB's `Keyboard Jig` and the KIM's
  `Keypad Jig`. Not versioned: they're the machine's, not a board's. A part kept in more than one repository is the
  same file in each (`shared.py`).
- **`Drawings/`**: the drawings people read: the plate's mounting drawing and the dimensioned drawings.
  A board's drawings go in `Drawings/<Board>/Rev X/`, as in `Models/`.
- **`Tops/`, `Enclosures/`**: a board's parts, in `<Board>/Rev X/`, each revision complete, each part's data file
  beside it. An enclosure's `Base.json`, beside its revisions' folders, is the data its base is made from in each.
  An enclosure for several boards is `Enclosures/<name>/`, not versioned: its `Base.json` and `Top.json` fit every
  revision of its boards, and its drawings are in `Drawings/<name>/`.
- **`Models/`, `Images/`, `Logos/`**: made from the boards' files.

## A plate's data

`CAD/Parts/<Plate>/<Plate>.json`, of kind `plate`, beside the plate it makes. Positions are millimetres, looking down on
the plate as the computer is used: x to the right and y towards the front, from the plate's back-left corner.

**A plate's name says its computer and the kind of build it takes** (owner, 2026-12-02): `<Computer> Single-Board Plate`
or `<Computer> Multi-Board Plate`, and the same name on its folder, its files and its drawings. The ACE's is
`ACE Single-Board Plate`, which also holds the storage adapter in the ACE Board's cut-out. The COB's and the DEV's are
Multi-Board. The KIM and the VCS have one of each. A computer built both ways has both plates even when the two are cut the
same, as the KIM's are.

- **`builds`**: the build that goes on the plate, and its boards.
- **A board**: `board`, `rev`, and `repo` when it comes from another repository (the KIM's four-board build uses the
  COB's Backplane Helper and the VCS's Main Board). `at` is the board's own back-left corner as it sits on the plate.
  `rot` turns the board from its PCB file: 0, 90 (clockwise, looking down), 180 or 270. Most boards are drawn upside
  down in KiCad, so they sit at 180: as the computer is used, the reset button and the 6502 graphic face the user,
  the bus connector is on the left, and the card slot is toward the front.
- **A top's spec**, in its data file, not here: what no rule gives, as the rules (`tops.py`) read it.
  `openings`, each round parts (`refs`), a named rule area (`zone`), a block (`block`, at and size from the board's
  back-left corner in its PCB file), a lever's swing (`lever`, to override the ZIF rule: the part, and any of the
  height its knob stands above, the length and which way it swings) or a D-pad's `cross` (its centre, span, arm width
  and inside corner radius), of a kind from `standards.json`, with its own `margin` if it needs one. An opening round
  parts can give an `outline`, [short side, long side], to go round in place of the part's 3D body, centred on its
  pads and lying along them: the board of a module that plugs into its socket (the ACE's RTC Adapter), or the box
  header a revision should have had. `keep` lists blocks of acrylic the keyboard's window doesn't take (the ACE
  keyboard's strip and tab), each with its corners rounded; `skip_holes`, mounting holes the top has no hole for
  (`at`, from the board's back-left corner in its PCB file: the GPIO Helper's D-pad pivot). An opening can say `revs`,
  the revisions it is for. And round `holes` over a part, centred on the round feature at the top of its 3D model, or,
  with `pads`, one over each of the part's pads drilled that size (the DEV LCD Board's TFT screws). The rules place
  the board as this file does: a top is drawn as its board sits.
- **A board's own keys**: `hide_refs` names its holes by the board alone, where their references mean nothing to a
  builder (`REF**`). `nested` marks a board that sits in another's cut-out (the ACE's storage adapter in the ACE
  Board): their boxes overlap, so the check looks at their outlines instead, which mustn't meet. `stack` is a board
  that goes together its own way (the ACE SD Adapter, two boards stacked): its sentence for the drawing and the
  hardware `below` and `above` each of its holes, in place of the normal stack.
- **`alternatives`**: a board that fits in a placed board's place, on the same holes (`in_place_of`), such as the ACE
  CF Adapter for the ACE SD Adapter. It isn't drawn on the plate; the check makes sure its holes match, and its
  `note` goes in the drawing's notes.
- **`off_plate`**: a board with a top of its own that isn't on the plate, such as the DEV LCD Board, on a bus cable,
  and the COB's helpers in their enclosures: placed here only so their tops are derived as they're drawn in their PCB
  files, turned by `rot`.
- **`gap`, `gap_y`**: a build's own gaps between boards side by side and one behind the other, when it doesn't keep
  the family's 10 mm.
- **`positions`**: a board hole with no plate hole under it, named as the mounting drawing names it (S1, S2): for each
  build that uses it, its kind, `resting` (a standoff stands on the plate), `on_part` (the board screws to the
  printed part `part` names) or `holds_part` (the printed part `part` names bolts to the board, as the ACE's VGA
  Adapter does: nothing goes to the plate, and the top has no hole there). `"count": false` leaves a position's
  hardware out of the drawing's count, for a part not made yet.
- **`printed_parts`**: the printed parts that screw to the plate, with their holes (`"corners"` for the Corners),
  the builds they're in, and a note for the drawing. A part with no holes (the ACE's VGA Adapter) is only outlined.
  `spare` marks holes nothing goes in, such as the ACE's two M2 holes under the keyboard, and `hole` gives a
  diameter other than the plate's Ø3.2. A part held at `positions` can list its own screws as `stack`, as a board can:
  the sentence for the drawing (`{name}`, `{build}` and `{part}` filled in) and the hardware `below` and `above` each
  position, in place of the standard `holds_part` stack. The ACE's VGA Adapter does: a countersunk screw from its top.
- **`supports`**: a standoff under the middle of a board that has no hole there: where it is (`at`), the board that rests
  on it (`what`), and the builds it's in. The plate gets a hole, and the board and the top don't (the VCS Board).
- **`same_holes_as`**: another plate cut the same (`plate`), and the holes only that plate's builds use (`its_own`), so either
  takes either build: the KIM's two plates name each other. The check holds them to it.
- **`plate.added`**: a hole added to the plate after plates were made, with the note the drawing shows for it.
- **`hardware`**, **`notes`**: what the drawing's hardware table and notes need beyond the stacks, which are in
  `standards.json`.
- **`cards`**: a card that stands in a placed board's slot, off the plate, and needs hardware of its own, such as the
  COB's VGA Card and the printed part that holds its video adapter: the card (`board`), the `builds` it's in, its
  `hardware` (counted once in each of those builds), `optional` when a build can leave the card out (its rows then
  read *Optional VGA Card: …*), and a `note` for the drawing.
- **`plate_drawing`**: when the owner approved the plate's dimensioned drawing (`approved`).
- **Drawing hints**, which only place text: `drawing` (subtitle, and `notes` for the drawing's notes), a
  build's `short` (its table column) and `phrase` ("the four-board build"), and a board's `label` (where its name
  goes), `title` (its name on the drawing, where another board can take its place: "Backplane or Backplane Pro")
  and `features` (boxes outlined on the
  drawing, such as the keyboard: `label`, `kind`, `part` or `area`, `box` from the board's back-left corner, and `rows`).

Keys that start with `_` are notes for the reader, such as why a build keeps its own gap.

## The standards

Measured on 2026-11-07 from the 54 files drawn in Fusion (the 5 plates, 34 board tops, 13 enclosure tops and 2 stray
copies since removed), each top placed on its board by the mounting holes and measured against the board's STEP
model, and confirmed by the owner the same day. The owner's rulings on the differences are marked.

### Material and stack

- **Acrylic, 3 mm**: every top is clear; a plate's three layers are opaque white, black and white, from the bottom up
  (owner, 2026-12-03; `plate.material` and `plate.colours`).
- **A plate is three layers**, each cut from the same cut file.
- **Tops sit on 10 mm standoffs** above the board. M3 throughout, M2.5 for an LCD.
- **Every standoff, screw, nut and washer is nylon** (owner, 2026-12-02), and the drawings' hardware lists say so. The
  cart shell's two self-tapping screws aren't part of this: they cut their own thread in the print.
- **A normal mounting hole**, from the bottom up: an M3 × 12 nylon pan head through the back of the plate, a female-male
  nylon standoff, the board, a female-female nylon standoff, the top, and an M3 × 6 nylon pan head. The plate is never
  countersunk.
- **A board's corner hole, under a Corner** (owner, 2026-12-03): 16 mm from the plate's corner (`corner_board_hole`), on the
  Corner's rubber foot. An M3 × 16 nylon countersunk comes up through the countersink in the Corner's floor, under the foot,
  and the plate, into the female-male standoff; the rest of the stack is the normal one (`stacks.under_corner`). The plate
  check faults a board hole under a Corner's floor (`corner_floor`, 24 mm) that isn't on its foot. A plate whose board's
  corner holes don't land there takes another margin: the ACE's is 11, its board's holes being 5 mm in where others' are 6.

### Plates

- **The boards' area with a 10 mm margin** on every side, measured on all five plates.
- **10 mm between neighbouring boards** (COB, DEV and VCS). The COB's Keyboard Encoder Helper, 10.07 mm from its
  neighbour, is corrected to 10 and its plate fixed (owner). The KIM's four-board build keeps its own gaps, 15 mm and
  5 mm, because its plate is already made (owner).
- **Corner radius 5 mm.**
- **Every M3 hole Ø3.2**, the standard clearance for M3: one under each board hole, and the printed parts' holes. The
  KIM's Cable Bridge holes were Ø3.4, a loose clearance chosen by accident in Fusion, and become Ø3.2 (owner).
- **A printed Corner at each corner**, its hole 5 mm in from both edges.
- **A Center Support**, where a plate needs one: four holes on a 15 mm square, centred on the plate (COB, VCS).
- **Rubber feet**, Ø10, in the recess under each Corner and Center Support.
- A machine's own holes are in its plate's data: the KIM's Cable Bridge, the ACE's two spare M2 holes
  (Ø2.2) under the keyboard.

### Board tops

- **The top's outline is the board's outline**, corner radius and all, exactly. Four older tops are off by 0.26–0.51
  mm; generated tops are exact (owner).
- **An M3 hole, Ø3.2, at every mounting hole under the top.** The ACE's VGA Adapter holes have none: the adapter
  bolts there.
- **Drawn seen from above**, never mirrored.

### Openings in a top

A top needs an opening wherever a part **reaches into the top's sheet**, higher than the 10 mm standoffs and inside
the top's outline, and wherever the builder **needs to reach a short part**.

- **Tall parts.** Today's tops have an opening for every part that reaches into the sheet. The opening goes round
  the part as it is at the top's height, so a tab or pin at board level doesn't pull it off centre, and grows only if
  something of the part above the top (a ZIF socket's lever, standing up) wouldn't pass through. Most connectors at
  the edges (DB9, DB25, PS/2, the power jack, RJ45) stand taller than 10 mm only past the board's edge, so the
  outline clears them. Two that reach in without an opening, the Backplane Pro 1.1 and 1.2's power jack and the DB9
  under the Joystick Helper's enclosure top, get openings (owner). The RCA jacks stand about 13 mm high inside the
  edge too, flush with the top's face, and get notches (owner, 2026-11-29).
- **Short parts to reach**, on every top: every upright pin header and JST XH header, so every jumper
  (`Tools/data/jumpers.json`) and off-board header (`Tools/data/offboard.json`); every box header for a ribbon
  cable, bus or GPIO, whose plug comes up through the top (owner, 2026-11-07: the Fusion tops of the Keypad Helper
  and Keypad LCD Helper had none, and needed them); and the reset button.
- **Short parts never reached:** plain IC sockets, the oscillator can, the power switch at the board's edge.
- **The owner's own choices**, named in the top's spec because no rule gives them: the sockets of chips a builder
  swaps, LCDs and keyboards. A socket that carries a module (the pico9918, the SID or ARMSID, the RTC Adapter) is a
  `module` opening, with 2.0 mm round it for breathing room (owner, 2026-11-29); where the module's board is larger
  than its socket, the opening goes round the board's `outline`.
- **The keyboard keeps its tab** (owner, 2026-11-29): on the ACE and the COB Keyboard Helper the keyboard window
  leaves acrylic where no key is, beside the right-hand keys, so no gap shows between the keycaps. The tab is in the
  top's spec as `keep` blocks, taken from Fusion's tops.
- **A right-angle pin header stays covered** (owner, 2026-11-29): it plugs in from the side, so nothing reaches it
  from above (the ACE CF Adapter's header into the ACE Board).
- **A Rev 1.0 drawn with a pin header where a box header goes** (the COB Backplane Pro and the VCS Main Board) gets
  the box header's opening, so the ribbon cable fits (owner, 2026-11-29).

**Margins are nominal, and round outward (owner).** A little extra room round a part is a good thing, and measuring
too precisely causes problems. Each margin below is the least clearance round the part's 3D body. The opening's sides
then move outward to whole 0.5 mm, centred on the part, so a margin comes out at the figure or a little more and
every opening has round-number sizes.

| Kind of opening | Margin round the 3D body | Corner radius | Measured |
|---|---|---|---|
| Pin headers, JST XH headers, LCD headers | 1.0 mm | 0.5 mm | 46 openings, each 1.00 on all four sides |
| A card slot | 2.0 mm | 1.0 mm | owner, 2026-12-02: 1.5 mm was a tight fit for the cart shell's sleeve, which goes down through the top round the connector |
| DIP switches, ZIF and swapped-chip sockets, box headers for ribbon cables | 1.5 mm | 1.0 mm | 29 openings with the card slots, each 1.50 on all four sides |
| A socket that carries a module | 2.0 mm | 1.0 mm | owner, 2026-11-29: breathing room |
| An HC-49 crystal | 0.5 mm, as a slot with round ends | half the slot's width | 0.35–0.48 on 8 tops; 0.5 was meant (owner) |
| An LCD window | 1.0 mm | 1.0 mm | KIM Keypad LCD Helper |
| A keyboard window, round all its keys | 1.9 mm across, 1.6 mm front to back | 1.0 mm | ACE, COB Keyboard Helper (owner: to be tried on the KIM Board) |

**Openings close together become one** (owner): where two openings would leave less than 3 mm of acrylic between
them, that acrylic is cut away; each keeps its own shape elsewhere. Keys that sit together become one rectangular
window.

**Mounting holes keep their acrylic:** no opening comes within 3.5 mm of a mounting hole's centre, so the screw head
and the standoff have something to bear on. Where that costs an opening less than a quarter of itself, its side is
pulled straight back; otherwise a round bite is cut from it.

**A lever needs room to swing:** every ZIF socket's lever gets a window along its swing, from the centre of its knob
20 mm on past the socket's end (`lever` in `standards.json`), with 2 mm round it so it can be worked with
fingers, pliers or tweezers (owner; a rule for every ZIF socket since 2026-11-29, when the VCS's had none).

**A part at the board's edge** that reaches into the top gets a notch in the outline, as the ACE's DB9s and power jack
have.

**An opening close to the edge runs out through it** (owner, 2026-11-09): where an opening would leave less than 3 mm
of acrylic between it and the board's edge (`merge_below`, the same web as between two openings), it becomes a notch
at its full width, as Fusion's Keypad Helper top had at its box header. The strip stays only where the notch would cut
into a mounting hole's keep-out, or where the strip is what holds the top together (the Keypad LCD Helper 1.1's frame,
along its front edge); the top's notes say which.

**Where a notch meets the edge, the acrylic's corner is rounded 1 mm** (`notch_corner`, owner, 2026-11-09), as on
Fusion's Keypad LCD Helper 1.0 top. Rounding the opening's own corner there instead would leave a sharp point of
acrylic at the edge.

**Round holes:**

| Hole | Over |
|---|---|
| Ø3.3 | a reset button, or any other push button, under the ACE's printed Reset Button: the family's one button standard (owner; the DEV Board's four buttons too, 2026-11-29). The COB's printed Button, over a Ø2.5 hole, had a stem too thin. The two exceptions are below |
| Ø5.5 | an LCD's contrast trimmer |
| Ø8 | the COB Clock Helper's 5.8 mm push switches, which stand through the top |
| Ø11 | the COB GPIO Helper's 6 mm push switches, under printed Buttons; its other four sit under the printed D-pad, in a cross-shaped opening round its pivot, the board's centre hole |
| Ø3.0 | the DEV LCD Board's TFT mounting screws |

### Enclosure tops

The COB's helper enclosures: **the board's outline grown by 2 mm on every side, corner radius 7 mm** (5 + 2), with
the same holes and openings as the board's own top.

### Enclosure bases

Measured from Fusion's bases on 2026-11-30, and kept in each base's `Base.json`: **a 2 mm floor,
the board's outline grown by 2 mm, corner radius 7 mm**, as the enclosure top; **a 2 mm rim round the board, 5 mm
tall in all**, its inside the board's outline; **a boss under each mounting hole, Ø10 for an M3 hole (Ø3.2) and Ø6
for an M2 (Ø2.2), 1.5 mm high**, so the board rests 3.5 mm above the base's underside, with **a 1 mm round at each
boss's foot**. A boss that touches the rim joins it by its own width; one on a corner follows the corner. Every
mounting hole goes through, at the board's drill.

### The generated files

- **Drawn as the computer is used, seen from above**, front edge at the bottom.
- **Plate holes to 0.01 mm.** A board's edge can sit a few micrometres off its holes (the COB Backplane Helper's
  does), and that shouldn't reach the plate.
- **Every STL** (`Plate.stl`, a top's) is one 3 mm layer lying flat, as a slicer expects: z up from 0 to 3, x to
  the right and y towards the back, seen from above as the SVG is, with the origin at the part's front-left corner.
  A path in the cut file that doubles back on itself (a notch's rounded corner, then a line back to its sharp one)
  is read as the area the laser leaves.
- **Nothing stamped in them**: no digest, no date, no note of the tooling that made them; the same
  data makes the same bytes, and git is the record of what changed (`forge`).
- **In millimetres**, at 1:1, in the Shaper export's style (a black outline, white holes), so LightBurn imports them
  as it does today.
- **On a white page.** Every file sets a white background on its `<svg>` element, as a style and not a shape. A
  notch, an opening that runs out through the edge, is cut out of the black outline, so without it the page would
  show through a notch while every opening inside the outline is drawn white. A white shape over the notch would add
  a cut line across its mouth, and holes drawn into the outline would leave the Shaper style; the style adds nothing
  LightBurn reads. Browsers paint it; `rsvg-convert` doesn't, so render with `-b white`.
- **LightBurn files aren't kept** (owner, 2026-11-29): they are made from the SVGs on the computer that does the
  cutting, so nothing here tracks which needs remaking. `.lbrn2`, with the slicer's `.3mf` and `.bgcode`, are in
  `.gitignore`.

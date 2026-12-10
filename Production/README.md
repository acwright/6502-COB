# Making the COB's boards

Everything JLCPCB needs to make each board, one folder per board and revision: `Production/<Board>/Rev X/`.

| File | What it's for |
|---|---|
| The `.zip` | The Gerber and drill files. Upload it to JLCPCB to order the bare board. |
| `bom.csv` | The parts JLCPCB fits, for its assembly service. Only the surface-mount parts with an LCSC number are in it. |
| `positions.csv` | Where each of those parts sits, and which way round (JLCPCB calls it the CPL file). |
| `designators.csv`, `netlist.ipc` | The board's reference designators and netlist, which JLCPCB checks the board against. |

**Order the revision the [front README](../README.md#which-revision-to-make) recommends.** For a board that has been
made, the zip is the one it was made from, byte for byte. [REVISIONS.md](../REVISIONS.md) gives each revision's
JLCPCB order and the commit it was made from.

The through-hole parts aren't fitted by JLCPCB: they're in [BOM.md](../BOM.md), with supplier numbers, for you to
order and solder. The schematics are in [Schematics/](../Schematics/), as PDFs.

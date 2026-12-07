---
title: PCB
description: A circuit board written in tscircuit (TypeScript), with every part on the back and assembled by JLCPCB, 20 independent checks, and the few things a human must confirm before ordering.
eyebrow: Hardware
weight: 30
---

{{< model src="models/pcb-left.glb" variants="Left|models/pcb-left.glb,Right|models/pcb-right.glb" orbit="0deg 50deg 70%" alt="3D model of the nexus42 PCB, component side up" >}}
**Component side up** (it faces down inside the keyboard). 21 hot-swap sockets (purple is tscircuit's placeholder colour), 21 diodes, the XIAO, the battery connector and the power switch. Exported by tscircuit straight from the verified `circuit.json`.
{{< /model >}}

## Specs

| Item | Details |
|---|---|
| Board | 2-layer FR-4, 1.6 mm, about 145 × 108 mm per half |
| Controller | Seeed XIAO nRF52840, SMD version (LCSC C17209540): Bluetooth, USB-C and LiPo charging on the module |
| Keys | 21 Kailh MX hot-swap sockets (C41430893) + 21 1N4148W diodes (C81598) per half |
| Power | JST-PH 2.0 battery connector (C295747) → MSK12C02 slide switch (C431540) → the XIAO's BAT+ pad |
| Placement | **Everything on the back**, one-sided JLCPCB assembly; you only plug in switches |

## Key matrix

6 columns × 4 rows per half, using exactly 10 of the XIAO's GPIOs:

| | Pins |
|---|---|
| Columns COL0–COL5 (outer pinky → inner index) | D0–D5 |
| Rows ROW0–ROW3 (top, home, bottom, thumb) | D7–D10 |

Diode pin 1 (cathode) connects to the row line. The right half mirrors the left; the firmware uses a column offset of 6 to join them into 12 columns.

## From layout to circuit

```
ergogen/config.yaml          position and rotation of every key (single source of truth)
  → pcb/gen_layout.py        PCB outline and positions of XIAO / switch / battery connector / post holes
  → pcb/index.circuit.tsx    left-half circuit (right.circuit.tsx for the right), routed by tscircuit
  → pcb/verify.py            20 independent checks
  → pcb/make_fab.py          JLCPCB production files + cross-checks
```

The XIAO's antenna is at the end away from USB, and no traces run under it.

## 20 independent checks

`verify.py` recomputes everything from the copper geometry, independent of tscircuit's own checks:

- no shorts, no opens;
- trace width ≥ 0.2 mm, vias 0.3 / 0.6 mm, copper clearance ≥ 0.2 mm, ≥ 0.3 mm from the board edge, ≥ 0.2 mm from non-plated holes;
- the 5 MX holes match the standard footprint;
- diode polarity: cathode to the row line, silkscreen bar on the cathode side;
- the XIAO's 22 pads compared one by one with **Seeed's official KiCad footprint** (deviation ≤ 0.018 mm), and D0–D10 against **Zephyr's official board definition**;
- battery polarity agrees across Seeed's footprint, schematic symbol and datasheet; battery+ → switch → VBAT, with + / − silkscreen matching the wiring;
- placement: LCSC footprints placed per the placement file land within 0.0001 mm of the design;
- Gerbers read back with a different library (gerbonara): outline, hole count, via count and stencil openings all match;
- USB sticks out 0.57 mm past the edge and the switch lever 0.83 mm (from measured 3D model dimensions).

{{< fig src="img/pcb-left.webp" bg="dark" alt="Top view of the left PCB" >}}Routing of the left PCB (tscircuit render). Blue and red are the two copper layers.{{< /fig >}}

## Ordering settings (JLCPCB)

- PCB: 2 layers, FR-4, 1.6 mm, quantity 5, tented vias;
- SMT: Economic, **assembly side "Bottom"**, 2 boards assembled;
- the two halves are two separate orders; files are in `pcb/fab/left/` and `pcb/fab/right/` (`gerbers.zip`, `bom.csv`, `cpl.csv`).

## What a human must confirm before ordering

{{< note warn >}}
**JLCPCB does not publish its bottom-side rotation convention.** `cpl.csv` mirrors bottom-side angles the way common KiCad-ecosystem exporters do; `cpl_alt_unmirrored.csv` is the fallback.

After uploading, open the placement preview (free): if parts line up with their pads, it's right; if **every part is about 20° off**, upload the fallback file instead.
{{< /note >}}

Then check, one by one:

1. **Diodes D1–D21**: the cathode band is on the same side as the silkscreen bar. **Most important**: reversed diodes mean a dead keyboard.
2. **Hot-swap sockets SK1–SK21**: the two round holes line up with the two 3 mm holes in the PCB.
3. **XIAO (U1)**: USB faces outward, toward the board edge.
4. **Battery connector J1**: its opening faces away from the XIAO.
5. **Switch SW1**: the lever faces outward, toward the board edge.

## Only the real thing can tell

- **Battery polarity**: JST-PH has no standard pin order. Check the cell against the + / − silkscreen first; reversed, it destroys the XIAO.
- **Bluetooth range**: the XIAO is mounted upside down on the back with a keep-out under the antenna, but range must be measured.
- **Switch direction**: which side is ON, to be tried after assembly.

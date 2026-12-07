---
title: Case
description: A Python-generated, 3D-printed top shell and bottom plate, plus optional tenting stands. Dimensions come from the parts' real 3D models.
eyebrow: Hardware
weight: 40
---

{{< model src="models/kb-left.glb" variants="Assembled|models/kb-left.glb,Exploded|models/kb-left-exploded.glb" orbit="-20deg 60deg 75%" alt="3D model of the left half, switchable between assembled and exploded" >}}
The left half. Bottom to top: bottom plate, PCB, top shell (plate and walls in one piece), switches, keycaps. The case and PCB come from the real design files; switches and keycaps are stand-in models.
{{< /model >}}

## Structure

Two printed parts per half, plus an optional tenting stand:

| Part | Notes |
|---|---|
| Top shell | Plate and surrounding walls printed as one piece; switches clip into 14 mm holes from above; posts reach down through holes in the PCB |
| Bottom plate | 4 mm thick, with pockets under the XIAO, battery connector and battery; 5 M2×8 self-tapping screws go up into the posts |
| Tenting stand | 6° or 10°, raised on the inner (thumb) side; the keyboard simply sits in it, no screws |

Openings: USB-C passes through the wall at the XIAO end, and the power switch lever has a slot. A window in the bottom plate under the XIAO shows the charge LED and lets you press reset with a toothpick to flash firmware.

## Where the dimensions come from

The hard part is the space under the PCB: every component is on the back, each with a different height. All heights were measured from the parts' 3D models:

| Part | Height |
|---|---|
| XIAO nRF52840 | 4.46 mm (Seeed's official STEP model); USB-C sticks out another 1.52 mm past the board edge |
| Battery connector | 5.50 mm, the tallest on the back |
| Hot-swap socket | 1.85 mm |
| Switch | 1.50 mm |
| Diode | 1.10 mm |

The PCB gets a uniform 3 mm underneath; anything taller gets a pocket in the bottom plate. The battery's position (3 × 12 × 30 mm) was found by a code search, tucked under a low component. Layer stack: 4 mm bottom plate → 3 mm gap → 1.6 mm PCB → 13.6 mm to the top of the plate.

{{< fig src="img/case-under.webp" alt="Top shell seen from below" >}}Top shell from below: posts, USB opening and switch slot.{{< /fig >}}

## Automated checks

`case/nexus_case.py` checks on every build:

- at least 0.3 mm clearance under every component;
- no post touches a component;
- clearance above the battery;
- the USB opening and switch slot cut all the way through the wall;
- the meshes are closed and printable.

The 3D models on this site have their own checks: the case and PCB outlines overlap with an IoU of 0.98 (leaving exactly a 2.7 mm wall all round), and all 21 switch holes match the keycap positions and angles with zero deviation.

## Printing

1. **Print the switch-fit test strip first** (`case/output/corne/switch_fit_test.stl`, about 10 minutes). Its holes are 13.9, 14.0 and 14.1 mm; pick the best fit, set `SWITCH_HOLE` in `case/nexus_case.py` and regenerate.
2. **Top shell**: plate side down on the bed, no supports.
3. **Bottom plate**: flat on the bed.
4. **Tenting stand** (optional): large flat face down, 10–15% infill is plenty.

Files are in `case/output/nexus/`: `top_*`, `bottom_*`, `tent6_*`, `tent10_*`.

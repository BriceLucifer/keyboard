---
title: Trade-offs
description: For every key decision, what was chosen, what was given up, why, and what it costs.
eyebrow: Design decisions
weight: 20
---

Almost every step of building a keyboard has several viable paths. These are the main decisions behind this one. Each lists **what you get** and **what you pay**, because no choice comes free.

## At a glance

| Decision | Chosen | Not chosen |
|---|---|---|
| Form factor | Flat split, 42 keys | Curved bowl (Dactyl), more keys |
| Switches | MX hot-swap, clicky blue | Low-profile (Choc), soldered switches |
| PCB | Custom design | Off-the-shelf Corne |
| Connection | Wireless + USB-C | Wired TRRS |
| Controller | XIAO nRF52840 module | Bare nRF52840 module, nice!nano |
| Design tool | tscircuit (code) | KiCad (GUI) |
| Assembly | All parts on the back, one-sided | Parts on both sides |
| Ordering | Halves ordered separately | One panelized board |
| Firmware | ZMK | QMK |
| Thumb keys | Dual-role, tuned per key | More keys, home row mods |
| Backspace | Plain key, top right | Dual-role thumb key |
| Repository | PCB, case, firmware and website in one repository | A separate zmk-config repository for the firmware |
| Quality | Code checks + human checklist | Order a board and see |

## Flat split, 42 keys

| You get | You pay |
|---|---|
| Simple to print and assemble, a real PCB is possible, and 42 keys cover the letters so fingers barely leave the home row | Numbers and symbols need thumb layers; a curved keyboard fits the hand better, and this one can't |

We discussed whether a few more keys would solve misfires. They wouldn't: misfires come from dual-role thumb keys, and each thumb comfortably reaches only about 3 keys. Keys placed further out are more tiring, not less.

## MX hot-swap, clicky blue switches

| You get | You pay |
|---|---|
| The widest and cheapest choice of switches and keycaps; hot-swap means changing switches needs no soldering | Taller than low-profile; blue switches click and are loud |

## Custom PCB instead of the Corne

We really did go down the Corne v4 path first, and the case was already done. Reading its PCB file revealed that plugging the TRRS link cable in while powered can kill the controller, and the official repo had an open USB-disconnect issue.

| You get | You pay |
|---|---|
| A layout fitted to the hand (stagger, 10° splay, fanned thumbs); wireless with no TRRS risk; JLCPCB places every part, so no soldering | A first revision might need a re-spin; costs more than buying one (the quote tool estimated about $67 per half for PCB plus assembly, about $135 for both, and domestic JLCPCB orders are usually cheaper) |

## Wireless + USB-C

| You get | You pay |
|---|---|
| No cable between the halves; 5 remembered Bluetooth devices; USB-C works wired too | Needs charging; a few ms more latency (unnoticeable when typing); the right half always connects wirelessly through the left |

Open-source firmware can't do a vendor's proprietary 2.4 GHz. If "2.4G" is wanted later, a third XIAO can act as a receiver dongle; underneath it is still Bluetooth.

## A finished XIAO nRF52840 instead of a bare module

| You get | You pay |
|---|---|
| Antenna, charger and USB-C are on the module, so no RF or power design; stocked by LCSC and placeable by JLCPCB; a 2-layer board is enough | Pins are exactly enough: the 6 × 4 matrix uses 10 GPIOs, none left for LEDs or an encoder; mounted upside down on the back, so the charge LED is only visible through a window in the bottom |

## tscircuit instead of KiCad

| You get | You pay |
|---|---|
| The circuit is TypeScript code you can generate, test and version; no 5–8 GB install (an estimate); live 3D in the browser | A young tool: beta autorouter and incomplete design-rule checks, hence 20 independent checks of our own; a known issue with bottom-side rotations means a human must confirm them in the placement preview |

## Every part on the back, one-sided assembly

| You get | You pay |
|---|---|
| One assembly fee and one stencil; a clean top side showing only switch holes | JLCPCB doesn't publish its bottom-side rotation convention, so there are two placement files; room is needed under the PCB for the 4.46 mm XIAO and the 5.5 mm battery connector |

## Ordering the halves separately

Panelizing both halves would save about $22 (one setup fee and stencil fewer). But JLCPCB charges extra for multiple designs on one board, its free allowance is stated inconsistently, the combined board would be about 300 × 110 mm and might exceed economy assembly limits, and you would have to snap the halves apart yourself. The savings could easily disappear, so the plan is to order separately and quote both options at checkout.

## Small battery + series power switch

| You get | You pay |
|---|---|
| A 301230 cell (3 × 12 × 30 mm, about 110 mAh) fits under the PCB; switching off disconnects the battery entirely, which is best for storage | Battery life is unknown until measured; with the switch off it won't charge even when plugged in; JST-PH connectors have no standard polarity, so check before plugging in |

## 3D-printed case

| You get | You pay |
|---|---|
| A shape made exactly for this PCB; the plate and top shell are one print; tenting stands are separate prints with interchangeable angles | Printed hole sizes vary, hence a 13.9 / 14.0 / 14.1 mm switch-fit test strip first; cases usually take two or three iterations |

## ZMK instead of QMK

Wireless means ZMK. It handles several Bluetooth hosts and wireless split halves, and once flashed, keys can be remapped live in the browser with ZMK Studio. The cost: firmware is built in GitHub Actions, not locally.

## Dual-role thumb keys, tuned per key

To fit everything into 42 keys, thumb keys do double duty: tap for a key, hold for a layer. The risk is misfires when typing fast. Instead of one global setting, each key got its own rule based on how the owner actually types:

| Key | Rule | Why |
|---|---|---|
| Space / Navigation | Counts as held only after 200 ms; right after typing a letter it is always Space | Typing never triggers the layer; Space is the Neovim Leader key |
| Enter / Symbols | Held as soon as another key is tapped during the hold, no waiting | Typing `foo(` needs the layer the instant a word ends |
| Tab / Ctrl | Same; right after typing a letter it is always Tab | Tab right after Enter to indent never turns into Ctrl |
| Right thumb middle | A pure Numbers-layer key, no longer Backspace | Picking a Rime candidate with a digit right after pinyin, zero delay |

**Removed**: home row mods (letters doubling as modifiers) cause the most misfires and the owner didn't need them; a Hyper key wasn't used by any installed app. Both are gone, so the keyboard follows one consistent logic.

## Backspace at the top right

| You get | You pay |
|---|---|
| The same position as on a MacBook, hold to repeat; the middle thumb key becomes a zero-delay Numbers key | Backspace means a pinky reach to the upper right, less relaxed than a thumb |

This was the owner's idea, and it is simpler than my original "thumb Backspace, tap then hold to repeat".

## One repository for everything, instead of a separate firmware repository

ZMK's official template assumes a repository that holds only the firmware config. Here, PCB, case, firmware and website share one repository.

| You get | You pay |
|---|---|
| One commit can change the PCB and the firmware together, so checks such as the end-to-end PCB → firmware trace always see the same version of the design; one link shows everything | ZMK's one-line official workflow can't be used as-is, so this project has its own copy of the official steps (only the paths differ); when ZMK updates its workflow, that has to be followed by hand |

Details on [GitHub automation]({{< relref "github" >}}).

## Code checks + human checklist, instead of "order one and see"

| You get | You pay |
|---|---|
| Most mistakes are caught before ordering (see the list in the [build log]({{< relref "story" >}})); checks re-run on every design change | Writing checks takes time; some things code can never check: placement rotation, battery polarity, Bluetooth range, feel. Those are left to checklists and the real thing |

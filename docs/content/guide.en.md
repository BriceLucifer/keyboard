---
title: User guide
description: How the thumb keys work, what's on each layer, and how to do common things. Every diagram is generated straight from the firmware files.
eyebrow: Using it
weight: 60
wide: true
---

Type as you would on any keyboard. The tricks are all in the **thumbs**: a **tap** gives the key shown, a **hold** switches to another layer, and **letting go brings you straight back**.

{{< keymap "BASE" >}}

## The six thumb keys

{{< thumbs >}}

- **Two layers at once**: hold Space + the right thumb middle key → System layer (screenshots, lock, window tiling); hold Space, then hold Enter → Settings layer (Bluetooth devices, USB / Bluetooth, flashing).
- **Tap together**: <kbd>J</kbd> + <kbd>K</kbd> = Esc; both innermost thumbs together = Caps Word.
- **Key repeat**: normal keys, just hold. Space, Enter and Tab on the thumbs: tap once, then immediately hold.

## Navigation: hold Space

{{< keymap "NAV" >}}

The right hand moves the cursor Vim-style; the left hand edits. While holding Space, also hold F (Shift) with the left middle finger and movement becomes selection.

| To do this | Press |
|---|---|
| Cursor ← ↓ ↑ → | <kbd>H</kbd> <kbd>J</kbd> <kbd>K</kbd> <kbd>L</kbd> |
| Jump by word | <kbd>Y</kbd> / <kbd>O</kbd> |
| Line start / end | <kbd>U</kbd> / <kbd>I</kbd> |
| Undo, cut, copy, paste | <kbd>Z</kbd> <kbd>X</kbd> <kbd>C</kbd> <kbd>V</kbd> |
| Delete a word | <kbd>'</kbd> |
| Close / new tab | <kbd>Q</kbd> / <kbd>R</kbd> |
| Switch macOS input source (Ctrl+Space) | top-left |

## Symbols: hold Enter

{{< keymap "SYM" >}}

Every coding symbol lives here, with brackets in pairs: `( )` on <kbd>O</kbd> <kbd>P</kbd>, `{ }` on <kbd>H</kbd> <kbd>J</kbd>, `[ ]` on <kbd>D</kbd> <kbd>F</kbd>, `- =` on <kbd>A</kbd> <kbd>S</kbd>, `_ + |` on <kbd>X</kbd> <kbd>C</kbd> <kbd>V</kbd>, and `! @ # $ %` on the left top row.

## Numbers: hold the right thumb middle key

{{< keymap "NUM" >}}

Digits on the top row, F-keys on the home row, media on the bottom row. To pick Rime candidate 2–5, hold the right thumb middle key and press <kbd>W</kbd> <kbd>E</kbd> <kbd>R</kbd> <kbd>T</kbd>.

## System: hold Space + right thumb middle

{{< keymap "SYS" >}}

The left hand has macOS functions: screenshot full / area / panel (<kbd>A</kbd> <kbd>S</kbd> <kbd>D</kbd>), Spotlight / emoji / lock (<kbd>Q</kbd> <kbd>W</kbd> <kbd>E</kbd>), Mission Control / app windows (<kbd>F</kbd> <kbd>G</kbd>), previous / next desktop (<kbd>Z</kbd> <kbd>X</kbd>).

The right hand tiles windows in Vim directions (<kbd>H</kbd> <kbd>J</kbd> <kbd>K</kbd> <kbd>L</kbd> for left / bottom / top / right half, <kbd>I</kbd> <kbd>O</kbd> for maximize / center). **This needs the free Rectangle app**; without it these keys do nothing.

## Settings: hold Space, then hold Enter

{{< keymap "ADJ" >}}

Remembers up to 5 devices, switched with <kbd>Q</kbd>–<kbd>T</kbd>; top-left clears the current pairing; <kbd>Y</kbd> toggles USB / Bluetooth; <kbd>P</kbd> unlocks web remapping; top-right enters flash mode. Press the two thumbs one after the other; pressing both at the same instant turns on Caps Word instead.

## How do I…

| To do this | Do this |
|---|---|
| Copy / paste | Left thumb middle (Cmd) + C / V, like any keyboard |
| Switch Chinese ↔ English (Rime) | Tap Caps Lock, or tap Left Shift on its own, same as on the MacBook |
| Pick Rime candidate 2–5 | Hold the right thumb middle key + W E R T (= digits 2 3 4 5); works instantly |
| Rime: next page / pick one character | Hold Enter + A S (`-` `=`) / D F (`[` `]`) |
| Backspace / delete repeatedly | Top-right Backspace, hold to repeat; delete a word: hold Space + `'` |
| One capital letter | Shift + letter; Caps Lock behaves exactly like the MacBook's |
| Type MAX_VALUE-style constants | Tap both innermost thumb keys together; it switches off at the next space |
| Leave Vim insert mode | Top-left Esc, or tap J + K together |
| Switch apps (Cmd+Tab) | Hold Cmd with the left thumb, tap the right outermost key (Tab) repeatedly |
| Ctrl+C in a terminal | Hold the left outermost thumb key (Tab; Ctrl when held) + C |
| Spotlight (Cmd+Space) | Press Cmd and Space together with a flat left thumb; or hold Space + right thumb middle, then Q |
| Screenshot an area | Hold Space + hold right thumb middle, then press S |
| Switch to typing on an iPad | Hold Space, then hold Enter, press W |

## First steps

1. **Power on**: slide the small switch on the inner edge of each half to ON. The left half is the main one.
2. **Pair**: on the Mac, System Settings → Bluetooth → connect nexus42.
3. **Learn two layers first**: in week one, use only Navigation (hold Space) and Symbols (hold Enter).
4. **Remap keys**: connect the left half by USB, open zmk.studio in a browser, unlock with P on the Settings layer, then drag keys around.

## Charging

- Plug USB-C into each half; both at once or one at a time;
- **the power switch must be ON to charge**: it sits between the battery and the XIAO, and when off the battery is fully disconnected;
- charging current is about 50 mA, so a 110 mAh cell takes roughly 2.5 hours from empty;
- the red LED in the window under the XIAO: on = charging, off = full (or the switch is off);
- wired use: USB into the left half; the right half still runs on battery and connects to the left over Bluetooth.

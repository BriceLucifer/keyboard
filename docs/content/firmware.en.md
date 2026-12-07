---
title: Firmware
description: ZMK v0.3 with 6 layers. How the thumb keys decide between tap and hold, why they're tuned this way, and the checks that run on every build.
eyebrow: Software
weight: 50
---

## Overview

| Item | Details |
|---|---|
| Firmware | ZMK v0.3, board `seeeduino_xiao_ble`, shield `nexus42` |
| Split | The left half is central and talks to the computer; the right half connects to the left over Bluetooth |
| Connection | Bluetooth (5 remembered devices) or USB-C; wired is preferred when USB is plugged in |
| Remapping | The left half includes ZMK Studio: once flashed, remap live in the browser without rebuilding |
| Source | `firmware/gen_zmk.py` generates `firmware/zmk-config/`, laid out like the official template |

## 6 layers

| Layer | How to reach it | Contents |
|---|---|---|
| Base | — | QWERTY; Esc, Caps Lock, Shift and Backspace are plain keys |
| Navigation | Hold Space | Right hand: HJKL arrows, word and line jumps; left hand: modifiers and clipboard |
| Symbols | Hold Enter | Coding symbols, brackets in pairs |
| Numbers | Hold right thumb middle | Digits, F1–F12, media, volume, brightness |
| System | Navigation + Numbers | Screenshots, lock, Mission Control, desktops, window tiling |
| Settings | Navigation + Symbols | Bluetooth devices, USB / Bluetooth, Studio unlock, flashing |

Full diagrams are in the [user guide]({{< relref "guide" >}}).

## How thumb keys decide between tap and hold

The owner's Mac repeats keys very fast: repeat starts after 150 ms and then fires every 15 ms. So **key repeat is left entirely to the Mac**, and the firmware only decides tap or hold. Each dual-role key has its own rule, based on how it is actually used:

| Key | Rule | Why |
|---|---|---|
| Space / Navigation | Counts as held only after 200 ms; **if a letter was pressed in the last 150 ms it is always Space**; a long solo press still types Space on release | Typing never triggers the layer by accident; Space is the Leader key in Neovim and Zed, so fast Leader sequences are safe too |
| Enter / Symbols | Held as soon as another key is pressed *and released* during the hold, no 200 ms wait; a roll where the thumb lifts first still counts as a tap | Typing `foo(` needs the layer the instant a word ends |
| Tab / Ctrl | Same, plus **a letter in the last 125 ms makes it always Tab** | Tab right after Enter to indent never becomes Ctrl |
| Tab / Option | Same as Enter | During Cmd+Tab, Cmd is a modifier and doesn't affect the decision |
| Right thumb middle | Not dual-role: pressing it is the Numbers layer | Picking a Rime candidate right after pinyin, zero delay |
| Space, Enter, both Tabs | **Tap, then hold again within 175 ms = the key stays down** and the Mac repeats it | Thumb keys can repeat too |

The generated definition of the Space key:

```c
lt_spc: lt_spc {
    compatible = "zmk,behavior-hold-tap";
    #binding-cells = <2>;
    flavor = "tap-preferred";
    tapping-term-ms = <200>;
    quick-tap-ms = <175>;
    require-prior-idle-ms = <150>;
    retro-tap;
    bindings = <&mo>, <&kp>;
};
```

All these rules were checked against the ZMK v0.3 source. For example, "a letter was just pressed" only counts normal keys, not Cmd or Shift, so Cmd+Tab is unaffected.

## Fitted to this Mac

- **The Rime input method switches Chinese/English on Caps Lock, and a solo tap of Left Shift does too** → both must be plain keys that send exactly what a MacBook keyboard sends;
- **No app like Raycast uses a Hyper key** → the top-left Esc is a plain key with zero delay in Vim;
- **Rime pages with `-` `=` and picks one character of a word with `[` `]`** → all on the left home row of the Symbols layer: hold Enter with the right thumb, press with the left hand;
- **Combos**: J + K together = Esc (no restriction, works right after typing); both innermost thumbs together = Caps Word (won't trigger if the thumbs happen to meet mid-typing).

## Checks on every build

`firmware/gen_zmk.py` runs 21 checks right after generating, including:

- 6 layers × 42 keys, all 252 bindings with valid behaviors and parameters, and every keycode defined in ZMK v0.3;
- **end-to-end from PCB to firmware**: following the actual PCB wiring (XIAO pin → row/column net → key), all 42 keymap positions map to the right physical key;
- Caps Lock, Left Shift and Esc are plain keys, and every dual-role key's parameters match the table above;
- all 95 printable ASCII characters can be typed;
- every dual-role key and combo property name and value exists in ZMK v0.3's official definition files, and deliberately misspelling one makes the check fail (tested);
- both halves' device trees parse with Zephyr's official dtlib.

{{< note ok >}}
**Compiled for real**: dtlib only checks syntax and references, and can't catch Kconfig or driver problems that only show up at build time. After pushing to GitHub on 2026-12-07, ZMK v0.3 compiled it for the first time: left, right and settings_reset, **3 / 3 succeeded** in 3 min 58 s. See [GitHub automation]({{< relref "github" >}}) for how.
{{< /note >}}

## Building and flashing

1. whenever `firmware/zmk-config/` changes and is pushed to GitHub, Actions builds three `.uf2` files: `nexus42_left` (with ZMK Studio), `nexus42_right` and `settings_reset`. Open [Actions](https://github.com/BriceLucifer/keyboard/actions) → **Firmware (ZMK)** → the latest successful run → download `firmware` under Artifacts at the bottom;
2. connect one half by USB and **double-tap the XIAO's reset button** (through the window in the bottom plate, with a toothpick); a USB drive appears;
3. drag the matching `.uf2` onto it, and it reboots by itself;
4. once both halves are flashed, pair **nexus42** in the Mac's Bluetooth settings.

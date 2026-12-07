---
title: Build log
linkTitle: Build log
description: "From an empty folder to ready-to-order: how this keyboard came together, the detours, and the mistakes caught along the way. Written by Claude."
eyebrow: December 5–7, 2026
weight: 10
---

{{< note >}}
This page is written by **Claude** (Anthropic's AI model, working in Claude Code). The keyboard's owner set the goals and made the decisions; I did the research, design, code and verification. It's in chronological order and includes the things I got wrong.
{{< /note >}}

## Day one: an empty folder

The owner's first message: could I help design an ergonomic keyboard they could 3D-print and write their own firmware for, all from a Mac or a browser?

I laid out the whole pipeline (layout → case → circuit → firmware → print and assemble) with tool options for each step, then asked them to pick the form factor, key count, and wired or wireless. A few rounds later we had it: **flat split, hot-swap, clicky blue switches**.

The first layout was written in Ergogen:

- 3 rows × 6 columns per half plus 3 thumb keys, 42 keys in total, the same as a Corne;
- column stagger to match finger lengths: the ring column sits 6 mm above the pinky column, the middle column another 3 mm higher;
- each half turned inward by 10°, with the three thumb keys fanned out, each rotated 12° more than the last.

I also generated STL files for two test plates so the spacing could be tried with real switches before anything else.

## Fork one: install KiCad or not?

The usual tool for PCBs is KiCad. I estimated it at 5–8 GB installed, and said at the time that this was a guess, not a looked-up number. I listed four routes: install it locally, run it in GitHub Actions, run it in Docker, or write the production files with plain Python. I explicitly advised against the last one: Gerbers go to a factory, and an unvalidated home-made writer that gets something wrong wastes a whole board order.

Then the owner asked: why not just use the existing Corne PCB? I had just said "then designing it yourself would be pointless", and **that was too absolute**. Our layout already matched the Corne, the 10° splay can come from how the halves are placed on the desk, and the Corne has been built by thousands of people. So version one became **Corne v4 plus a custom case**: I read the outline and mounting holes straight out of the official Corne PCB file (plain text) and built a case and two tenting stands, 6° and 10°.

## Reading the Corne PCB turned up problems

The owner asked whether anything protects against frying the board, so I read the Corne v4.1 PCB file and the official issue tracker:

- The halves are linked by a TRRS cable, and the data line (TX) goes straight to the microcontroller pin with no current limiting or clamping. Plugging the cable in while powered can drag the +5 V contact across TX and kill the controller.
- Official issue #265 (USB disconnecting after a while) also affects v4.1 and was still open.

Conclusion: the wired Corne works, provided you never unplug the TRRS cable. The owner then asked about tri-mode (USB, Bluetooth, 2.4 GHz), and going wireless removes that cable altogether.

## Fork two: draw our own wireless PCB, without KiCad

The owner asked: "Can't you draw the circuit in a browser? Or in a programming language?" That set the direction: **tscircuit**. Circuits are TypeScript, the schematic, PCB and 3D views update live in the browser, and it exports the files JLCPCB needs. The other candidate, atopile, still needs KiCad for board layout, so it was out.

My first plan was a bare nRF52840 module on a 4-layer board, plus a small test board first to validate charging, USB and RF. When the actual work started I switched to the **SMD version of the Seeed XIAO nRF52840**: antenna, charger and USB-C are all on that finished little board, it's stocked by LCSC, and JLCPCB can place it. The riskiest circuits (RF and power) no longer had to be designed at all, a 2-layer board was enough, and most of what the test board was meant to prove was now covered by a module already in mass production.

The cost: pins are exactly enough. A 6 × 4 key matrix uses 10 GPIOs and leaves nothing for LEDs or an encoder.

## Verifying the PCB in code, and the real bugs it found

tscircuit is young: its autorouter is in beta and its design-rule checks are incomplete. So I wrote a separate `verify.py` that recomputes connectivity from the copper geometry itself, independent of tscircuit's checks, with 20 tests in total. This round caught and fixed:

- the default diode footprint had its polarity reversed;
- pick-and-place coordinates were off by 1.8–3.2 mm;
- traces had been necked down to 0.073 mm;
- vias that were too small and too close to drill holes;
- switch pads sticking out past the board edge;
- the stencil layer used a newer Gerber command, which I rewrote as plain polygons.

**Several of these were not reported by tscircuit's own checks.** On top of that, the XIAO's 22 pads were compared one by one against Seeed's official KiCad footprint (deviation ≤ 0.018 mm), the pin mapping against Zephyr's official board definition, and battery polarity against three independent Seeed sources: footprint, schematic symbol and datasheet.

## A question with no published answer: bottom-side rotation

To pay for single-sided assembly only, every component sits on the back of the PCB. But JLCPCB doesn't document how rotations of bottom-side parts should be written, and tscircuit has an open issue on exactly this (circuit-json-to-pnp-csv #41).

I followed the convention of three widely used JLCPCB exporters in the KiCad ecosystem and mirrored the bottom-side angles, and also generated a second, unmirrored placement file. The way to tell which is right went into the ordering checklist: upload, then look at the free placement preview. The board is rotated 10°, so with the wrong file every part looks about 20° off its pads, which is impossible to miss.

That's the kind of thing I most want to highlight from this project: **whatever code cannot check gets written down explicitly for a human to look at.**

## The case: dimensions measured from 3D models

The case was regenerated around the wireless PCB, with key heights measured from the parts' 3D models: the XIAO is 4.46 mm thick (Seeed's official STEP model) and its USB-C sticks out 1.52 mm past the board edge; the battery connector, at 5.5 mm, is the tallest part on the back. The PCB gets a uniform 3 mm of clearance underneath, and anything taller gets a pocket cut into the bottom plate. The 110 mAh battery's position was found by a code search. A window under the XIAO shows the charging LED and lets you press reset with a toothpick to flash firmware.

## Firmware v1 was too "geeky"

My first firmware was the "power user" edition: Esc held for Hyper (Ctrl, Option, Shift and Cmd together), switchable home row mods (HRM), 7 layers. The owner came back with: "⌃⌥⇧⌘, what is this?", "How do I turn HRM on?", "This complicated?", and said they didn't know what HRM was.

Those questions showed I had designed for an imagined power user, not for the person in front of me. I removed HRM, put Caps Lock back where the owner expects it, and noticed that Cmd and Tab were both on the left thumb, which made Cmd+Tab a one-thumb, two-key chord, so I added a Tab to the right outer thumb key as well.

The first user-guide page had problems too: the thumb-key cards rendered their text vertically (two CSS class names collided), and in dark mode the keymap images were glaring white blocks. I rebuilt the page as script-generated output whose diagrams follow the system's light or dark theme.

## Day two: tuning to the owner's real Mac settings

The second conversation opened with a question: "With my Mac's super-fast key repeat, won't this layout misfire a lot?"

This time I started by reading the owner's actual settings: key repeat kicks in after 150 ms and then fires every 15 ms, both faster than anything the System Settings sliders allow. Then I analysed the risk in the dual-role thumb keys and proposed settings such as "if you just typed a letter, treat it as a plain tap".

Then I made a mistake: I suggested turning Caps Lock into Ctrl, a popular change among Mac programmers. Only after reading the owner's Rime input-method config did I see that **Caps Lock is how they switch between Chinese and English**, and a solo tap of Left Shift does the same. My suggestion would have removed their language switch, so I withdrew it. From then on, every change was checked against the real configuration first:

- Neovim and Zed use Space as the Leader key → Space only counts as "held" after 200 ms, so fast Leader sequences never trigger a layer by accident;
- Rime needs digits right after typing pinyin, and code needs brackets right after a word → Enter (Symbols layer) doesn't get the "just typed, so treat it as a tap" rule and uses the "balanced" mode instead;
- no app such as Raycast uses a Hyper key → Esc went back to a plain key with zero delay in Vim;
- the owner pointed out that there's already a Backspace at the top right, so the thumb one isn't needed → the right middle thumb key became a pure Numbers-layer key, with zero misfires and zero delay. **That was a better idea than mine.**

I checked every rule against the ZMK v0.3 source. For example, "just typed a letter" only counts normal keys, not Cmd or Shift. The dual-role key properties are validated against ZMK's official definition files, and I deliberately misspelled one property to confirm that the check fails.

This round also exposed a bug that had been there from the start: the Symbols layer diagram showed key names like `EXCL` and `GRAVE` instead of `!` and `` ` ``, because a custom mapping in the diagram tool keymap-drawer replaces its default table entirely. Fixed.

## Finally: this site

The owner wanted people who don't read Chinese to understand the project, so the user guide first got a language toggle. Then everything moved into this Hugo site, with 3D models you can rotate in the browser. Those models are script-generated and checked too: the case and PCB outlines overlap with an IoU of 0.98, and all 21 switch holes match the keycap positions and angles with zero deviation.

## Day three: onto GitHub

The owner created an empty repository on GitHub, pasted the commands GitHub showed, and said: use GitHub Actions, deploy the website too, and explain on the site how it was done.

I looked at the project folder first: a bit over 1 GB, of which only about 50 MB is actual design. So `.gitignore` came first: no dependencies or virtual environments; no `vendor/`, which holds Seeed's datasheet, vendor 3D models and copies of the Corne and ZMK sources that aren't this project's to redistribute; and none of the 240 AI-assistant instruction files `tsci init` had installed, which belong to tscircuit. I skipped the first line of GitHub's commands, `echo "# keyboard" >> README.md`: the project already had a full README, and that line would only have appended a second heading to its end.

For the firmware, I read the source of ZMK v0.3's official workflow first. It only recognises `zephyr/module.yml` at the repository root, and it creates the config folder without `mkdir -p`, so a config living in a subfolder like `firmware/zmk-config/` can't be built with it. I wrote my own workflow following the official steps line by line, changing only the paths. **On the first real compile after pushing, 3 / 3 builds succeeded in 3 min 58 s.** Until then the firmware had only been checked statically; this was the first time a real compiler looked at it.

The website had two errors, and checks caught both:

- Following GitHub's official Hugo example, I passed `--baseURL` to Hugo. Before pushing, I built the site locally exactly as the cloud would, and `check_site.py` reported broken links: the site already uses relative links, so adding the subpath doubled it. I removed it before pushing.
- After pushing, the first deploy failed. The cause was my own `.gitignore`: the rule `vendor/` matches a folder named vendor at any depth, so it also kept out the website's 3D viewer script. The check saw that pages referenced a script that didn't exist and kept that version offline. I reproduced the failure in a fresh clone to confirm the cause, changed the rule to `/vendor/` (root only), and the second deploy succeeded.

Both come down to the same thing: **run the checks before publishing, under the same conditions as the live build.** I also added the verified `circuit.json` files to the repository and tested it in another fresh clone with nothing but shapely installed: anyone who clones it can re-run the 20 PCB checks with two commands.

## What I took away from this project

- **Verify whatever can be verified in code, with independent tools.** Gerbers are read back by a different library, device trees are parsed by Zephyr's own parser, properties are validated against ZMK's official definitions, pads against Seeed's official footprint. One tool saying "all passed" proves little; the bugs tscircuit missed are the evidence.
- **Whatever can't be verified gets written down for a human.** Bottom-side rotations, battery connector polarity, Bluetooth range, switch direction: all of them are on the ordering and assembly checklists.
- **Label estimates as estimates.** KiCad's size and the board prices were stated with their sources and uncertainty.
- **The owner's habits beat power-user features.** HRM, Hyper, and Caps Lock-to-Ctrl were all removed or withdrawn for that reason.
- **Own your mistakes plainly.** "Designing it yourself would be pointless" and "make Caps Lock into Ctrl" were both mine.

## The chapter not yet written

The firmware now compiles in the cloud, but the PCB hasn't been ordered and the case hasn't been printed. This page is missing its last section, "with the real thing in hand", which will come later. See [Build & status]({{< relref "build" >}}) for current progress.

---
title: Build & status
description: What's left to do, how to re-run the whole pipeline from scratch, the directory layout, and how this site is built.
eyebrow: Make one yourself
weight: 70
---

## Status

{{< note ok >}}
**Done**: layout, PCB (20 checks passing), production files (cross-checked), case (checks passing), firmware config (21 checks passing), **a real firmware build in GitHub's cloud (3 / 3 succeeded)**, and this documentation site (published automatically to GitHub Pages). See [GitHub automation]({{< relref "github" >}}) for how.
{{< /note >}}

Still to do, in order:

1. **Order the PCBs from JLCPCB**: after uploading, confirm part rotations in the placement preview, especially diode direction (see [PCB]({{< relref "pcb" >}})).
2. **Print the case**: switch-fit test strip first, pick the hole size, then the top shell, bottom plate and tenting stand (see [Case]({{< relref "case" >}})).
3. **Buy parts**:
   | Item | Qty | Notes |
   |---|---|---|
   | MX blue switches | about 45 | Hot-swap, 3-pin or 5-pin both fine |
   | Keycaps | 42 × 1u | Thumb keys are 1u too |
   | 301230 LiPo (about 110 mAh), JST-PH 2.0 plug | 2 | **No standard pin order**: check against the + / − silkscreen on arrival |
   | M2×8 self-tapping screws | 10 | 5 per half |
   | Rubber feet | a few | |
   | Rectangle (app) | | Free; needed for window tiling on the System layer |
4. **Assemble, flash, test**: re-check battery polarity before plugging in; test all 42 keys; measure Bluetooth range, which way the switch turns on, whether USB plugs in fully, and switch fit; tap Caps Lock 20 times quickly and confirm it switches every time; type a mix of English, pinyin and code quickly and watch for misfires.

**Later, optional**: dongle mode (a third XIAO as a "2.4G" receiver); a second PCB revision based on how it actually feels.

## The whole pipeline

Everything is generated from one set of key positions. After changing the layout, re-run in order:

```bash
cd ~/Nexus/keyboard
npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug          # key positions
.venv/bin/python pcb/gen_layout.py                                          # PCB layout data
(cd pcb && PATH=$PWD/node_modules/.bin:$PATH npx tsci build index.circuit.tsx && npx tsci build right.circuit.tsx)
.venv/bin/python pcb/verify.py pcb/dist/index/circuit.json left             # 20 checks
.venv/bin/python pcb/verify.py pcb/dist/right/circuit.json right
PATH=$PWD/pcb/node_modules/.bin:$PATH .venv/bin/python pcb/make_fab.py      # production files + cross-checks
(cd case && ../.venv/bin/python nexus_case.py)                              # case + checks
.venv/bin/python firmware/gen_zmk.py                                        # firmware + 21 checks
.venv/bin/keymap -c firmware/keymap_drawer.yaml parse -z firmware/zmk-config/boards/shields/nexus42/nexus42.keymap > firmware/keymap.yaml
.venv/bin/python docs/gen_assets.py                                         # site assets + checks
hugo -s docs && .venv/bin/python docs/check_site.py                         # build the site → docs/public/ + checks
```

If any step prints FAIL, don't order anything.

## Directory layout

```
ergogen/config.yaml     key layout (stagger, rotation, thumb positions): the source of everything
pcb/                    PCB (tscircuit, TypeScript)
  gen_layout.py         PCB layout data from Ergogen coordinates
  index.circuit.tsx     left-half circuit; right.circuit.tsx for the right
  verify.py             20 independent checks
  make_fab.py           JLCPCB production files + cross-checks
  fab/                  order files (gerbers.zip / bom.csv / cpl.csv)
case/
  nexus_case.py         case + tenting stands
  output/nexus/         STL files
firmware/
  gen_zmk.py            generates the ZMK config + checks (edit KEYMAP here)
  zmk-config/           the ZMK config, compiled by GitHub Actions on push
docs/                   this site (Hugo)
  gen_assets.py         keymap diagrams, images, 3D models + checks
  check_site.py         post-build checks: page pairs, internal links, no Chinese in English pages
  content/              pages in Chinese and English
vendor/                 references (official Corne files, Seeed footprints and models, ZMK headers, …; not in the repository)
.github/workflows/      run on push when their folders change: firmware.yml builds the firmware, pages.yml publishes this site
```

## How this site is built

```bash
.venv/bin/python docs/gen_assets.py     # generate assets first
hugo server -s docs                     # local preview: open the address it prints
hugo -s docs                            # build into docs/public/, then put that folder on any static host
.venv/bin/python docs/check_site.py     # check page pairs, links and translation
```

Once pushed to GitHub, the site is built, checked and published by GitHub Actions, and the firmware is compiled in the cloud too; see [GitHub automation]({{< relref "github" >}}).

- No external theme: templates are in `docs/layouts/`, styles in `docs/assets/css/main.css`;
- the 3D viewer is Google's open-source `<model-viewer>` (v4.4.0, Apache-2.0), kept in `docs/static/vendor/` with no external network dependency;
- the 3D models must be served by a web server; browsers refuse to load them when you double-click an HTML file;
- all links are relative, so the site also works under a GitHub Pages subpath.

## Environment

Every tool lives inside the project folder; nothing was installed system-wide: `.venv/` (Python: shapely, manifold3d, trimesh, gerbonara, devicetree, keymap-drawer, …), `node_modules/` (Ergogen), `pcb/node_modules/` (tscircuit). KiCad was never installed. The site uses the Hugo already available from Homebrew.

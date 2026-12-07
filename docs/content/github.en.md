---
title: GitHub automation
linkTitle: GitHub
description: How the repository was set up, what is and isn't uploaded, how the firmware compiles in the cloud, and how this website publishes itself. What each step does, why, and what went wrong along the way.
eyebrow: Going live
weight: 80
---

{{< note ok >}}
- **Repository**: [github.com/BriceLucifer/keyboard](https://github.com/BriceLucifer/keyboard)
- **Website**: [bricelucifer.github.io/keyboard](https://bricelucifer.github.io/keyboard/en/) (the one you're reading)
- **Firmware**: [Actions](https://github.com/BriceLucifer/keyboard/actions) → Firmware (ZMK) → latest successful run → `firmware` under Artifacts at the bottom of the page
{{< /note >}}

## Overview

Once the project is pushed to GitHub, two things happen automatically:

<div class="flow">
<div class="fbox"><small>Local machine</small><b>Edit the design</b><span>Re-run the generators and every check; confirm all PASS</span></div>
<div class="farrow">git push<br>→</div>
<div class="fcol">
<div class="fbox"><small>GitHub · firmware.yml</small><b>Firmware (ZMK)</b><span>Compile in ZMK's official Docker image → <code>firmware.zip</code> (left, right and settings_reset .uf2)</span></div>
<div class="fbox"><small>GitHub · pages.yml</small><b>Website (GitHub Pages)</b><span>Hugo build → <code>check_site.py</code> → published to bricelucifer.github.io/keyboard only if it passes</span></div>
</div>
</div>

| What changed | Workflow triggered | What it does | Where the result is |
|---|---|---|---|
| `firmware/zmk-config/` | `.github/workflows/firmware.yml` | Compiles 3 firmware images | Artifacts of that run on the Actions page |
| `docs/` | `.github/workflows/pages.yml` | Builds, checks and publishes the site | The website updates itself |
| PCB, case and other files | none | Generated and checked locally by scripts, then committed | The files in the repository |

Each workflow runs only when its own folder changes, so editing the PCB doesn't trigger a pointless firmware build. Either one can also be started by hand: select it on the Actions page and click **Run workflow**.

## Step 1: create the repository and push

Create an **empty repository** called `keyboard` on GitHub, and it shows a block of commands. What this project actually ran:

```bash
cd ~/Nexus/keyboard
git init
git add -A                     # about 180 files after .gitignore filtering
git commit -m "first commit"
git branch -M main             # name the default branch main
git remote add origin git@github.com:BriceLucifer/keyboard.git
git push -u origin main        # -u: plain "git push" works from now on
```

Two differences from GitHub's template:

- **`echo "# keyboard" >> README.md` was skipped**: the template assumes an empty project, but this one already had a full README, and that line would have appended a second `# keyboard` heading to its end;
- **`git add -A` instead of `git add README.md`**: the whole project goes up, which only works once `.gitignore` is in place (next step).

The remote uses SSH (`git@github.com:...`); this machine already has an SSH key set up, so pushing needs no password.

## Step 2: decide what stays out

The project folder is a bit over 1 GB, but only about 50 MB of it is actual design. `.gitignore` keeps the rest out:

| Not uploaded | Size | Why | How to get it back |
|---|---|---|---|
| `node_modules/`, `pcb/node_modules/` | about 850 MB | npm dependencies (Ergogen, tscircuit) | `npm install` |
| `.venv/` | about 200 MB | Python virtual environment | create a new one, `pip install` |
| `vendor/` | about 87 MB | Third-party reference material: Seeed's datasheet PDF, vendor 3D models, copies of the Corne and ZMK sources. Not this project's to redistribute | download again from each official repository or website |
| `pcb/.claude/`, `pcb/.agents/` | about 240 files | AI-assistant instruction files installed by `tsci init`; they belong to tscircuit | `tsci init` |
| `pcb/debug/`, `docs/public/` | | Debug scratch; the website build output (rebuilt in the cloud) | `hugo -s docs` |

Three more checks before pushing:

- the files to be uploaded were scanned: no keys, no tokens, no absolute paths from this machine;
- the largest single file is 7.2 MB (the EasyEDA project archive), far below GitHub's 100 MB per-file limit;
- the two verified `pcb/dist/*/circuit.json` files were added on purpose (tscircuit doesn't commit build output by default). That way anyone can clone the repository, install only shapely, and re-run the [20 PCB checks]({{< relref "ai-pcb" >}}) without installing tscircuit first.

{{< note warn >}}
**One mistake happened here.** The first `.gitignore` said `vendor/`. That rule matches a folder named vendor **at any depth**, so `docs/static/vendor/` (the website's 3D viewer script) wasn't uploaded either. The website check found that the 3D pages referenced a script that didn't exist, failed, and that version was never published. After changing the rule to `/vendor/` (repository root only), the second deploy succeeded.
{{< /note >}}

## Step 3: automatic firmware builds

### Why not just use ZMK's official template

ZMK's standard setup is a repository whose root *is* the zmk-config (`config/west.yml`, `build.yaml` and `zephyr/module.yml` at the top), with a one-line workflow that calls ZMK's `build-user-config.yml`.

This repository keeps PCB, case, firmware and website together, so the firmware config lives in `firmware/zmk-config/`. Reading the source of ZMK v0.3's `build-user-config.yml` showed that it can't handle that layout:

- it only looks for `zephyr/module.yml` at the **repository root**, and only then loads the repository as a Zephyr module. That is how this keyboard's definition (`boards/shields/nexus42/`) gets found;
- it creates the config folder with `mkdir "${base_dir}/${config_path}"`, without `-p`, so `config_path` can't be a nested path like `firmware/zmk-config/config`.

So this project has its own `.github/workflows/firmware.yml`: **the same steps as the official one, with only the paths changed**.

| Official step | Here | Notes |
|---|---|---|
| Read `build.yaml` with yq to build the matrix | reads `firmware/zmk-config/build.yaml` | 3 combinations: left (with ZMK Studio), right, settings_reset |
| Build inside the `zmkfirmware/zmk-build-arm:stable` container | same | ZMK's official Docker image, with the compiler and west included |
| Copy `config/` into an isolated temporary workspace | copies `firmware/zmk-config/config/` to `/tmp/zmk-ws/config` | keeps the west workspace separate from the repository |
| Cache Zephyr, ZMK and other modules | same; cache key from the hash of `west.yml` | the first run downloads them, later runs reuse the cache |
| `west init -l` → `west update` → `west zephyr-export` | same | fetches ZMK v0.3 and Zephyr as pinned in `west.yml` |
| `west build ... -DZMK_EXTRA_MODULES=<repository root>` | `-DZMK_EXTRA_MODULES=…/firmware/zmk-config` | **the only real change**: load the zmk-config folder as a Zephyr module |
| Upload each image, then merge them into one `firmware` download | same | |

The heart of the build step:

```yaml
- name: West build (${{ matrix.shield }})
  working-directory: /tmp/zmk-ws
  run: |
    west build -s zmk/app -d "$BUILD_DIR" -b "${{ matrix.board }}" \
      ${{ matrix.snippet && format('-S {0}', matrix.snippet) || '' }} \
      -- -DZMK_CONFIG="$WS/config" -DSHIELD="${{ matrix.shield }}" \
         -DZMK_EXTRA_MODULES="$GITHUB_WORKSPACE/$ZMK_CONFIG_DIR" ${{ matrix.cmake-args }}
```

`firmware/zmk-config/.github/workflows/build.yml` is the official one-line template. GitHub only reads `.github/workflows/` at the repository root, so it never runs; it's kept so that zmk-config can be split into its own repository later and work as-is.

### Results of the first build

Before this, the firmware had only been checked statically (Zephyr's dtlib checks device-tree syntax and references, but can't catch Kconfig or driver problems that only show up at build time). The first real compile after pushing:

{{< stats >}}
3 / 3|builds succeeded, first time
3 min 58 s|for the whole run; the three images build in parallel
179 KB|left half (zipped), larger because it includes ZMK Studio
131 KB|right half (zipped)
{{< /stats >}}

| Build | Time | Output |
|---|---|---|
| `nexus42_left` (central, with ZMK Studio) | 3 min 31 s | `nexus42_left-seeeduino_xiao_ble-zmk.uf2` |
| `nexus42_right` | 3 min 37 s | `nexus42_right-seeeduino_xiao_ble-zmk.uf2` |
| `settings_reset` (clears pairings) | 2 min 59 s | `settings_reset-seeeduino_xiao_ble-zmk.uf2` |

### Downloading and flashing

1. Open [Actions](https://github.com/BriceLucifer/keyboard/actions), pick **Firmware (ZMK)** on the left, and click the latest run with a green check mark;
2. scroll to **Artifacts** at the bottom and download `firmware` (you need to be signed in to GitHub); unzip it to get the three `.uf2` files;
3. connect one half by USB and **double-tap the XIAO's reset button** (through the window in the bottom plate, with a toothpick); a USB drive appears;
4. drag the matching `.uf2` onto it, and it reboots by itself. Do this once for each half;
5. if pairing gets into a bad state: flash `settings_reset` to both halves, flash their normal firmware back, then remove the old pairing on the Mac and pair again.

Artifacts are kept for 90 days by default. If they've expired, click **Run workflow** on the Actions page to build again.

## Step 4: automatic website publishing

`.github/workflows/pages.yml` has two jobs:

**build**

1. check out the repository;
2. install **Hugo 0.171.1**, exactly the version Homebrew has on the local machine, so "works locally, broken online" can't come from a version difference;
3. `actions/configure-pages`: read the repository's Pages settings;
4. `hugo -s docs`: build into `docs/public/`;
5. **`python3 docs/check_site.py`**: every Chinese page has an English twin, every internal link and asset exists, English pages contain no Chinese text, and the 3D models are referenced. **If anything fails, the workflow stops here and nothing is published; the live site stays at the previous version**;
6. `actions/upload-pages-artifact`: package `docs/public/`.

**deploy**

7. `actions/deploy-pages`: publish the package to GitHub Pages.

Permissions are limited to what's needed: `contents: read` (read the code), `pages: write` (write to Pages) and `id-token: write` (deploy-pages uses it to prove its identity to GitHub). `concurrency: pages` makes sure two pushes never publish at the same time.

### Why the keymap diagrams and 3D models aren't generated in the cloud

The keymap diagrams, images and 3D models are produced by `docs/gen_assets.py` from the design files, which needs the whole pipeline's tools (tscircuit, manifold3d, trimesh and more). Reinstalling all of that in the cloud would be slow and fragile, so instead they're generated and checked locally after a design change, and the results (about 24 MB of 3D models) are committed. The cloud only turns Markdown into web pages.

### A trap that only shows up when publishing

GitHub's official Hugo example passes `--baseURL https://<user>.github.io/<repo>/` to Hugo. After doing the same, the site was first built locally exactly as the cloud would build it, and `check_site.py` immediately reported broken links (the script's output, translated):

```text
FAIL internal links and assets: 292 checked, missing [('index.html', './keyboard/'), ('index.html', './keyboard/en/'), …]
```

The cause: this site turns on `relativeURLs` in `hugo.toml`, so every link is already relative. Adding a baseURL with a subpath makes Hugo prepend `/keyboard/` once more, producing `./keyboard/...`. With `--baseURL` removed, all 293 links are fine. This was caught **before pushing** and never went live.

### One-time setting

GitHub Pages has to be switched to **GitHub Actions** under the repository's **Settings → Pages → Build and deployment → Source**. A workflow's built-in permissions can't turn Pages on, so this is done once on the website. This repository already has it set.

## Day-to-day use

```bash
# 1. Edit the design, then re-run the pipeline locally (full commands on "Build & status") and confirm everything passes
.venv/bin/python firmware/gen_zmk.py          # e.g. after a keymap change
.venv/bin/python docs/gen_assets.py           # regenerate keymap diagrams and 3D models
hugo -s docs && .venv/bin/python docs/check_site.py

# 2. Commit and push
git add -A
git commit -m "what changed"
git push

# 3. Wait a few minutes: download firmware from Actions; the website updates itself
```

## When something goes wrong

| Symptom | Cause | What to do |
|---|---|---|
| Website workflow fails at configure-pages | Pages isn't enabled, or its source isn't GitHub Actions | Turn it on as in "One-time setting", then click **Re-run** in Actions |
| Website workflow fails at Check site | A broken link, a missing translation, or a Chinese page without its English twin | Reproduce locally with `hugo -s docs && python3 docs/check_site.py`; the log says what's missing |
| Firmware workflow fails | A problem in the keymap, device tree or Kconfig | Open the failed job and read the **West build** step's log; the **Kconfig actually used** step prints every setting that took effect |
| Firmware build is unusually slow | First run, or `west.yml` changed so the cache missed | Normal; later runs use the cache |

## Security and privacy

- The repository is public: anyone can see every file in it. Before pushing, it was confirmed to contain no keys and no local paths;
- the workflows use only GitHub's official `actions/*` and ZMK's official Docker image, no third-party actions;
- permission to write to Pages exists only in the website workflow; the firmware workflow only reads the code.

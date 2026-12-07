"""生成嘉立创下单文件，并用代码验算。

输出 pcb/fab/<side>/：
  gerbers.zip      Gerber + 钻孔（上传到嘉立创 PCB 下单页）
  bom.csv          BOM（嘉立创 SMT 格式：Comment, Designator, Footprint, LCSC Part #）
  cpl.csv          贴片坐标（Designator, Mid X, Mid Y, Layer, Rotation），坐标 = 立创封装原点
  check.txt        验算结果

验算：
  1. 把立创封装（EasyEDA 原始坐标）按 CPL 放回去（背面先镜像 x 再旋转），焊盘必须与设计重合（< 0.01mm）
  2. 用 gerbonara（独立的 Gerber 解析库）读回 Gerber：外形尺寸、非金属化孔数、过孔数、背面焊盘数与设计一致
用法（项目根目录）：.venv/bin/python pcb/make_fab.py
"""
import csv
import io
import json
import math
import re
import shutil
import subprocess
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

PCB = Path(__file__).resolve().parent
LAYOUT = json.loads((PCB / "layout.generated.json").read_text())
SIDES = {"left": "index", "right": "right"}

# 各元件封装的焊盘（EasyEDA 原始坐标，未镜像）：来自 imports/ 下的封装文件
FOOTPRINT_FILES = {
    "SK": PCB / "imports/MxHotswap.tsx",
    "D": PCB / "imports/exact/imports/A_1N4148W.tsx",
    "U": PCB / "imports/XiaoNrf52840.tsx",
    "J": PCB / "imports/exact/imports/S2B_PH_SM4_TB_LF__SN_.tsx",
    "SW": PCB / "imports/exact/imports/MSK12C02.tsx",
}


def footprint_pads(path):
    s = path.read_text()
    pads = []
    for m in re.finditer(r'<smtpad portHints=\{\[([^\]]*)\]\} pcbX="([-\d.]+)mm" pcbY="([-\d.]+)mm"', s):
        hints = [h.strip().strip('"') for h in m.group(1).split(",")]
        pads.append((hints, float(m.group(2)), float(m.group(3))))
    assert pads, path
    return pads


def rot(x, y, deg):
    a = math.radians(deg)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def paste_lr_to_regions(text):
    """把钢网层里 “矩形光圈 + %LRθ% 旋转” 的开口改写成等效多边形区域（G36/G37）。

    LR（光圈旋转）是 Gerber 2016 才加入的指令，部分 CAM 软件不认，会把开口当成没旋转。
    坐标格式按文件头 %FSLAX46Y46%（mm，6 位小数）。
    """
    assert "%FSLAX46Y46*%" in text and "%MOMM*%" in text
    apertures = {m.group(1): (float(m.group(2)), float(m.group(3)))
                 for m in re.finditer(r"%ADD(\d+)R,([\d.]+)X([\d.]+)\*%", text)}
    out, cur, lr, converted = [], None, 0.0, 0
    for line in text.splitlines():
        m_sel = re.fullmatch(r"D(\d+)\*", line)
        m_lr = re.fullmatch(r"%LR([-\d.]+)\*%", line)
        m_fl = re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line)
        if m_sel and int(m_sel.group(1)) >= 10:
            cur = m_sel.group(1)
            out.append(line)
        elif m_lr:
            lr = float(m_lr.group(1))           # 不输出 LR 指令本身
        elif m_fl and lr % 360 and cur in apertures:
            x, y = int(m_fl.group(1)) / 1e6, int(m_fl.group(2)) / 1e6
            w, h = apertures[cur]
            pts = [rot(dx, dy, lr) for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
            fmt = lambda v: f"{round(v * 1e6):d}"  # noqa: E731
            out.append("G36*")
            for i, (dx, dy) in enumerate(pts + pts[:1]):
                out.append(f"X{fmt(x + dx)}Y{fmt(y + dy)}D0{2 if i == 0 else 1}*")
            out.append("G37*")
            converted += 1
        else:
            assert not (m_fl and lr % 360), f"rotated non-rect flash: {line}"
            out.append(line)
    return "\n".join(out) + "\n", converted


def placements(side):
    """与 index.circuit.tsx 完全相同的放置规则（原点、角度）。"""
    L = LAYOUT[side]
    so, do = LAYOUT["socketOffset"], LAYOUT["diodeOffset"]
    out = {}
    for i, k in enumerate(L["keys"], 1):
        ox, oy = rot(so["x"], so["y"], k["r"])
        out[f"SK{i}"] = (k["x"] + ox, k["y"] + oy, k["r"])
        ox, oy = rot(do["x"], do["y"], k["r"])
        out[f"D{i}"] = (k["x"] + ox, k["y"] + oy, k["r"])
    out["U1"] = (L["xiao"]["x"], L["xiao"]["y"], L["xiao"]["r"])
    out["J1"] = (L["battery"]["x"], L["battery"]["y"], L["battery"]["r"])
    out["SW1"] = (L["power_switch"]["x"], L["power_switch"]["y"], L["power_switch"]["r"])
    return out


def main():
    all_ok = True
    for side, entry in SIDES.items():
        out = PCB / "fab" / side
        if out.exists():
            shutil.rmtree(out)
        out.mkdir(parents=True)
        log = []

        def note(ok, msg):
            nonlocal all_ok
            all_ok &= ok
            line = ("PASS " if ok else "FAIL ") + msg
            log.append(line)
            print(f"[{side}] {line}")

        circuit = json.loads((PCB / f"dist/{entry}/circuit.json").read_text())
        src = {e["source_component_id"]: e for e in circuit if e["type"] == "source_component"}
        pcomp = {e["pcb_component_id"]: e for e in circuit if e["type"] == "pcb_component"}

        # ---- Gerber：用 tsci 导出，去掉其中 tscircuit 自带的 bom/pnp（坐标约定不对，见 cpl.csv）----
        raw = out / "_raw.zip"
        subprocess.run(["npx", "tsci", "export", f"{entry}.circuit.tsx", "-f", "gerbers", "-o", str(raw)],
                       cwd=PCB, check=True, capture_output=True)
        n_conv = 0
        with zipfile.ZipFile(raw) as zin, zipfile.ZipFile(out / "gerbers.zip", "w", zipfile.ZIP_DEFLATED) as zout:
            for n in zin.namelist():
                if n.endswith(".csv"):
                    continue
                data = zin.read(n)
                if n == "B_Paste.gbr":
                    text, n_conv = paste_lr_to_regions(data.decode())
                    data = text.encode()
                assert b"%LR" not in data, f"{n} still uses %LR"
                zout.writestr(n, data)
        raw.unlink()
        note(True, f"钢网层：{n_conv} 个旋转开口改写为多边形区域，所有 Gerber 不再含 %LR 指令")

        # ---- BOM / CPL ----
        parts = {}
        for pc in pcomp.values():
            sc = src[pc["source_component_id"]]
            lcsc = (sc.get("supplier_part_numbers") or {}).get("jlcpcb") or []
            parts[sc["name"]] = dict(lcsc=lcsc[0] if lcsc else None, mpn=sc.get("manufacturer_part_number"),
                                     layer=pc["layer"])
        missing = [n for n, p in parts.items() if not p["lcsc"]]
        note(not missing, f"每个元件都有立创料号（{len(parts)} 个）" + (f"，缺 {missing}" if missing else ""))

        groups = defaultdict(list)
        for n, p in parts.items():
            groups[(p["mpn"], p["lcsc"])].append(n)
        natural = lambda n: (re.sub(r"\d+", "", n), int(re.sub(r"\D", "", n) or 0))  # noqa: E731
        with open(out / "bom.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
            for (mpn, lcsc), names in sorted(groups.items(), key=lambda kv: natural(kv[1][0])):
                w.writerow([mpn, ",".join(sorted(names, key=natural)), lcsc, lcsc])

        # 背面元件的角度：嘉立创没有公开规则。KiCad 生态三个常用 JLC 导出工具（Bouni/kicad-jlcpcb-tools、
        # Fabrication-Toolkit、KiBot）都对背面角度做镜像，换算到 tscircuit 的角度 r 即 (-r) mod 360
        # （见 tscircuit/circuit-json-to-pnp-csv#41）。cpl.csv 用镜像规则；cpl_alt_unmirrored.csv 是不镜像的备用。
        # 板子整体转了 10°，用错规则时元件会相对焊盘歪 20°，在嘉立创贴片预览里一眼可见。
        place = placements(side)
        for fname, mirrored in (("cpl.csv", True), ("cpl_alt_unmirrored.csv", False)):
            with open(out / fname, "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
                for n in sorted(place, key=natural):
                    x, y, r = place[n]
                    bottom = parts[n]["layer"] == "bottom"
                    jr = (-r if (bottom and mirrored) else r) % 360
                    w.writerow([n, f"{x:.4f}mm", f"{y:.4f}mm", parts[n]["layer"].capitalize(), f"{jr:.2f}"])
        note(set(place) == set(parts), f"CPL 与 BOM 元件一致（{len(place)} 个）")

        # ---- 验算 1：按 CPL 摆放立创封装，焊盘与设计重合 ----
        design_pads = defaultdict(list)
        for e in circuit:
            if e["type"] == "pcb_smtpad":
                name = src[pcomp[e["pcb_component_id"]]["source_component_id"]]["name"]
                design_pads[name].append((set(e.get("port_hints") or []), e["x"], e["y"]))
        worst = (0.0, None)
        for row in csv.DictReader(open(out / "cpl.csv")):
            n = row["Designator"]
            x, y, r = float(row["Mid X"][:-2]), float(row["Mid Y"][:-2]), float(row["Rotation"])
            kind = re.sub(r"\d+", "", n)
            for hints, lx, ly in footprint_pads(FOOTPRINT_FILES[kind]):
                # 嘉立创模型（镜像规则）：背面元件 = 先按 CPL 角度逆时针旋转，再左右镜像翻到背面
                ox, oy = rot(lx, ly, r)
                if row["Layer"] == "Bottom":
                    ox = -ox
                px, py = x + ox, y + oy
                cands = [(dx, dy) for h, dx, dy in design_pads[n] if h & set(hints)]
                d = min(math.hypot(px - dx, py - dy) for dx, dy in cands) if cands else 99
                if d > worst[0]:
                    worst = (d, (n, hints))
        note(worst[0] < 0.01, f"按 cpl.csv（先旋转再镜像）摆放立创封装，焊盘与设计最大偏差 {worst[0]:.4f}mm" +
             (f"（{worst[1]}）" if worst[0] >= 0.01 else ""))

        # ---- 验算 2：gerbonara 读回 Gerber ----
        import warnings
        from gerbonara import ExcellonFile, GerberFile
        from gerbonara.graphic_objects import Region
        from shapely.geometry import Polygon as SPoly
        from shapely.ops import unary_union
        gdir = out / "_g"
        with zipfile.ZipFile(out / "gerbers.zip") as z:
            z.extractall(gdir)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            layers = {p.name: (ExcellonFile.open(p) if p.suffix == ".drl" else GerberFile.open(p))
                      for p in gdir.iterdir()}
        unknown = [str(w.message) for w in caught if "Unknown statement" in str(w.message)]
        note(not unknown, "gerbonara 解析全部 Gerber，无未知指令" + (f"：{unknown[:2]}" if unknown else ""))

        board = next(e for e in circuit if e["type"] == "pcb_board")
        (x0, y0), (x1, y1) = layers["Edge_Cuts.gbr"].bounding_box()
        line_w = 0.05  # 外形线宽（Edge_Cuts 的 D10 光圈）
        size_err = max(abs((x1 - x0 - line_w) - board["width"]), abs((y1 - y0 - line_w) - board["height"]))
        note(size_err < 0.01, f"Gerber 外形 {x1 - x0 - line_w:.2f} x {y1 - y0 - line_w:.2f}mm（设计 {board['width']:.2f} x {board['height']:.2f}）")

        n_npth_design = sum(1 for e in circuit if e["type"] == "pcb_hole")
        n_via_design = sum(1 for e in circuit if e["type"] == "pcb_via")
        npth = len(list(layers["drill_npth.drl"].drills()))
        pth = len(list(layers["drill-L1-L2.drl"].drills()))
        note(npth == n_npth_design, f"非金属化孔 {npth} 个（设计 {n_npth_design}）")
        note(pth == n_via_design, f"过孔 {pth} 个（设计 {n_via_design}）")

        def regions(gf):
            out_ = []
            for o in gf.objects:
                if isinstance(o, Region):
                    pts = [(x, y) for x, y in o.outline]
                    out_.append(SPoly(pts).buffer(0))
            return out_

        n_pad_design = sum(1 for e in circuit if e["type"] == "pcb_smtpad")
        cu = regions(layers["B_Cu.gbr"])
        paste = regions(layers["B_Paste.gbr"])
        flashes = [o for o in layers["B_Paste.gbr"].objects if not isinstance(o, Region)]
        note(len(paste) + len(flashes) == n_pad_design, f"背面钢网开口 {len(paste) + len(flashes)} 个（设计焊盘 {n_pad_design}）")
        cu_union = unary_union(cu)
        outside = [p for p in paste if p.difference(cu_union.buffer(0.001)).area > 1e-4]
        note(not outside, f"每个旋转钢网开口都完整落在铜焊盘内（{len(paste)} 个）" + (f"，{len(outside)} 个越界" if outside else ""))
        note(len(list(layers["F_Paste.gbr"].objects)) == 0, "正面无钢网开口（单面贴片）")
        shutil.rmtree(gdir)

        (out / "check.txt").write_text("\n".join(log) + "\n")
    print("\n全部通过" if all_ok else "\n存在失败项，不能下单")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()

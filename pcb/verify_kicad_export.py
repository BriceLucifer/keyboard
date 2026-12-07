"""验证导出的 KiCad PCB（给立创 EDA 导入用）与设计 circuit.json 一致。

用法：.venv/bin/python pcb/verify_kicad_export.py <kicad.zip> <circuit.json>
"""
import json, math, sys, zipfile
from collections import Counter
sys.path.insert(0, "tools")
from kicad_sexp import parse, find, first

zpath, cpath = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(zpath) as z:
    name = next(n for n in z.namelist() if n.endswith(".kicad_pcb"))
    pcb = parse(z.read(name).decode())
c = json.load(open(cpath))
ok_all = True
def check(ok, msg):
    global ok_all
    ok_all &= ok
    print(("PASS " if ok else "FAIL ") + msg)

ver = first(pcb, "version")[1]
fps = find(pcb, "footprint")
segs = find(pcb, "segment")
vias = find(pcb, "via")
nets = {n[1]: n[2] for n in find(pcb, "net")}
print(f"KiCad 文件版本 {ver}，{len(fps)} 个封装，{len(segs)} 段走线，{len(vias)} 个过孔，{len(nets)} 个网络")

n_comp = sum(1 for e in c if e["type"] == "pcb_component")
is_hole_fp = lambda f: all(p[2] == "np_thru_hole" for p in find(f, "pad"))  # noqa: E731  立柱孔包成的“封装”
parts = [f for f in fps if not is_hole_fp(f)]
hole_fps = [f for f in fps if is_hole_fp(f)]
check(len(parts) == n_comp, f"元件封装 {len(parts)} 个（设计 {n_comp}），另有 {len(hole_fps)} 个立柱孔")
layers = Counter(first(f, "layer")[1] for f in parts)
check(set(layers) == {"B.Cu"}, f"所有元件在背面：{dict(layers)}")
n_via = sum(1 for e in c if e["type"] == "pcb_via")
check(len(vias) == n_via, f"过孔 {len(vias)}（设计 {n_via}）")

# 焊盘绝对坐标（KiCad: y 朝下；焊盘局部坐标随封装角度旋转）
kpads, knpth, kpaste = [], [], []
for f in fps:
    at = first(f, "at"); fx, fy = float(at[1]), float(at[2]); fr = float(at[3]) if len(at) > 3 else 0.0
    for p in find(f, "pad"):
        pa = first(p, "at"); px, py = float(pa[1]), float(pa[2])
        a = math.radians(-fr)  # KiCad 角度在 y 朝下坐标里，等价于数学坐标的 -fr
        ax = fx + px * math.cos(a) - py * math.sin(a)
        ay = fy + px * math.sin(a) + py * math.cos(a)
        net = first(p, "net")
        lyr = first(p, "layers")[1:]
        if p[2] != "np_thru_hole" and not any(l.endswith(".Cu") for l in lyr):
            kpaste.append(lyr)          # 钢网开口（只在 Paste 层的焊盘）
            continue
        (knpth if p[2] == "np_thru_hole" else kpads).append((ax, -ay, net[2] if net and len(net) > 2 else (nets.get(net[1]) if net else None)))
n_pad = sum(1 for e in c if e["type"] == "pcb_smtpad")
n_hole = sum(1 for e in c if e["type"] == "pcb_hole")
check(len(kpads) == n_pad, f"铜焊盘 {len(kpads)}（设计 {n_pad}）")
check(len(kpaste) == n_pad and all(l == ["B.Paste"] for l in kpaste), f"钢网开口 {len(kpaste)} 个，全部在背面")
check(len(knpth) == n_hole, f"非金属化孔 {len(knpth)}（设计 {n_hole}）")

# 位置对齐：用焊盘重心求平移，然后逐个最近邻比对
dpads = [(e["x"], e["y"]) for e in c if e["type"] == "pcb_smtpad"]
cx = sum(p[0] for p in kpads) / len(kpads) - sum(p[0] for p in dpads) / len(dpads)
cy = sum(p[1] for p in kpads) / len(kpads) - sum(p[1] for p in dpads) / len(dpads)
worst = max(min(math.hypot(kx - cx - dx, ky - cy - dy) for dx, dy in dpads) for kx, ky, _ in kpads)
check(worst < 0.01, f"焊盘位置与设计一致：最大偏差 {worst:.4f}mm（整体平移 {cx:.2f},{cy:.2f}）")
dholes = [(e["x"], e["y"], e["hole_diameter"]) for e in c if e["type"] == "pcb_hole"]
worst_h = max(min(math.hypot(kx - cx - dx, ky - cy - dy) for dx, dy, _ in dholes) for kx, ky, _ in knpth)
check(worst_h < 0.01, f"孔位置与设计一致：最大偏差 {worst_h:.4f}mm")

# 网络：焊盘上带网络名，关键网络都在
pad_nets = Counter(n for _, _, n in kpads if n)
for want in ["GND", "ROW0", "ROW3", "COL0", "COL5"]:
    check(any(want == n or n.endswith("/" + want) or want in n for n in pad_nets), f"网络 {want} 存在于焊盘上")
unnamed = sum(1 for _, _, n in kpads if not n)
print(f"（没有网络的铜焊盘 {unnamed} 个：XIAO 未用引脚、开关和电池座固定脚）")

# 外形
edge = [g for g in pcb if isinstance(g, list) and g[0].startswith("gr_") and first(g, "layer") and first(g, "layer")[1] == "Edge.Cuts"]
xs, ys = [], []
for g in edge:
    for k in ("start", "end", "mid"):
        n = first(g, k)
        if n: xs.append(float(n[1])); ys.append(float(n[2]))
    pts = first(g, "pts")
    if pts:
        for p in pts[1:]: xs.append(float(p[1])); ys.append(float(p[2]))
board = next(e for e in c if e["type"] == "pcb_board")
w, h = max(xs) - min(xs), max(ys) - min(ys)
check(abs(w - board["width"]) < 0.01 and abs(h - board["height"]) < 0.01, f"板框 {w:.2f} x {h:.2f}mm（设计 {board['width']:.2f} x {board['height']:.2f}）")
print("\n全部通过" if ok_all else "\n有失败项")
sys.exit(0 if ok_all else 1)

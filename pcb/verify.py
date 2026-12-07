"""独立验证：不依赖 tscircuit 自带检查，直接从 circuit.json 的铜皮几何重新计算。

用法：.venv/bin/python pcb/verify.py [pcb/dist/index/circuit.json] [left|right]
任何一项 FAIL 都不能下单。
"""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent
CIRCUIT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist/index/circuit.json"
SIDE = sys.argv[2] if len(sys.argv) > 2 else "left"
LAYOUT = json.loads((ROOT / "layout.generated.json").read_text())

# 嘉立创 2 层板常规工艺（https://jlcpcb.com/capabilities）取保守值
JLC = dict(min_trace=0.127, min_clearance=0.127, min_via_hole=0.3, min_via_dia=0.5,
           copper_to_edge=0.3, copper_to_npth=0.2)

# MX 轴标准孔位（轴中心为原点，y 朝上，引脚朝上）——与 Ergogen mx.js 一致
MX_HOLES = [((0.0, 0.0), 4.0), ((-5.08, 0.0), 1.75), ((5.08, 0.0), 1.75),
            ((-3.81, 2.54), 3.0), ((2.54, 5.08), 3.0)]
# XIAO D 引脚 → nRF52840 GPIO（Zephyr boards/seeed/xiao_ble/seeed_xiao_connector.dtsi）
ZEPHYR_XIAO = {"D0": "P0_02", "D1": "P0_03", "D2": "P0_28", "D3": "P0_29", "D4": "P0_04", "D5": "P0_05",
               "D6": "P1_11", "D7": "P1_12", "D8": "P1_13", "D9": "P1_14", "D10": "P1_15"}
COL_PINS = ["D0", "D1", "D2", "D3", "D4", "D5"]
ROW_PINS = ["D7", "D8", "D9", "D10"]

results = []


def check(name, ok, detail=""):
    results.append((ok, name, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  — {detail}" if detail else ""))


def rot(v, deg):
    a = math.radians(deg)
    return (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))


def rect_poly(x, y, w, h, deg=0.0):
    return Polygon([(x + p[0], y + p[1]) for p in (rot(q, deg) for q in
                    ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)))])


def pad_poly(e):
    if e["shape"] in ("rect", "rotated_rect"):
        return rect_poly(e["x"], e["y"], e["width"], e["height"], e.get("ccw_rotation", 0))
    if e["shape"] == "polygon":
        return Polygon([(p["x"], p["y"]) for p in e["points"]])
    if e["shape"] == "circle":
        return Point(e["x"], e["y"]).buffer(e["radius"])
    raise ValueError(e["shape"])


c = json.loads(CIRCUIT.read_text())
by_type = defaultdict(list)
for e in c:
    by_type[e["type"]].append(e)

comp_name = {e["source_component_id"]: e["name"] for e in by_type["source_component"]}
pcb_comp = {e["pcb_component_id"]: e for e in by_type["pcb_component"]}
pcb_comp_name = {k: comp_name[v["source_component_id"]] for k, v in pcb_comp.items()}
sport = {e["source_port_id"]: e for e in by_type["source_port"]}
pport = {e["pcb_port_id"]: e for e in by_type["pcb_port"]}
net_name = {e["source_net_id"]: e["name"] for e in by_type["source_net"]}
board = by_type["pcb_board"][0]
outline = Polygon([(p["x"], p["y"]) for p in board["outline"]])

# ---------- 设计意图里的网络（source_trace 连接关系）----------
parent = {}


def find(a):
    parent.setdefault(a, a)
    while parent[a] != a:
        parent[a] = parent[parent[a]]
        a = parent[a]
    return a


def union(a, b):
    parent[find(a)] = find(b)


for t in by_type["source_trace"]:
    ids = [("p", x) for x in t.get("connected_source_port_ids", [])] + \
          [("n", x) for x in t.get("connected_source_net_ids", [])]
    for a, b in zip(ids, ids[1:]):
        union(a, b)
intended = defaultdict(set)      # root -> set of source_port_ids
root_names = defaultdict(set)
for key in list(parent):
    r = find(key)
    if key[0] == "p":
        intended[r].add(key[1])
    else:
        root_names[r].add(net_name[key[1]])


def label(spid):
    p = sport[spid]
    return f"{comp_name[p['source_component_id']]}.{p['name']}"


port_net = {}
for r, ports in intended.items():
    nm = "/".join(sorted(root_names[r])) or "+".join(sorted(label(p) for p in ports))
    for p in ports:
        port_net[p] = nm

# ---------- 铜皮几何 ----------
copper = {"top": [], "bottom": []}   # (geom, kind, ref)
pad_info = []
for e in by_type["pcb_smtpad"]:
    g = pad_poly(e)
    spid = pport[e["pcb_port_id"]]["source_port_id"] if e.get("pcb_port_id") else None
    copper[e["layer"]].append((g, "pad", spid))
    pad_info.append((e, g, spid))
for t in by_type["pcb_trace"]:
    r = t["route"]
    for a, b in zip(r, r[1:]):
        if a.get("route_type") == "wire" and b.get("route_type") == "wire" and a["layer"] == b["layer"]:
            g = LineString([(a["x"], a["y"]), (b["x"], b["y"])]).buffer(a["width"] / 2, quad_segs=8)
            copper[a["layer"]].append((g, "trace", t["pcb_trace_id"]))
for v in by_type["pcb_via"]:
    g = Point(v["x"], v["y"]).buffer(v["outer_diameter"] / 2, quad_segs=12)
    for layer in ("top", "bottom"):
        copper[layer].append((g, "via", v["pcb_via_id"]))

# 连通分析：同层几何相交即相连；过孔连接两层
cid = {}
for layer, items in copper.items():
    tree = STRtree([g for g, _, _ in items])
    for i, (g, kind, ref) in enumerate(items):
        key = (layer, i)
        find(("c", key))
        for j in tree.query(g, predicate="intersects"):
            if j != i:
                union(("c", key), ("c", (layer, int(j))))
        if kind == "via":
            union(("c", key), ("v", ref))
groups = defaultdict(set)    # copper group -> intended net names
group_of_port = {}
for layer, items in copper.items():
    for i, (g, kind, ref) in enumerate(items):
        if kind == "pad" and ref:
            r = find(("c", (layer, i)))
            groups[r].add(port_net.get(ref, f"(unconnected {label(ref)})"))
            group_of_port.setdefault(ref, set()).add(r)

# 1. 短路：一个铜皮连通块只能属于一个网络（未连接的焊盘各自独立）
shorts = [sorted(n) for n in groups.values() if len([x for x in n if not x.startswith("(unconnected")]) > 1]
check("无短路（铜皮连通块与网络一一对应）", not shorts, f"{shorts[:3]}" if shorts else "")

# 2. 断路：每个设计网络的所有焊盘都在同一个铜皮连通块里
opens = []
for r, ports in intended.items():
    if len(ports) < 2:
        continue
    roots = set().union(*(group_of_port.get(p, {None}) for p in ports))
    if len(roots) != 1:
        opens.append(port_net[next(iter(ports))])
check("无断路（每个网络都已完整布通）", not opens, f"{sorted(set(opens))}" if opens else
      f"{sum(1 for p in intended.values() if len(p) > 1)} 个网络全部连通")

# 3. 线宽 / 过孔
min_w = min(p["width"] for t in by_type["pcb_trace"] for p in t["route"] if p.get("route_type") == "wire")
check(f"最小线宽 ≥ {JLC['min_trace']}mm", min_w >= JLC["min_trace"], f"实际 {min_w:.3f}mm")
vh = min(v["hole_diameter"] for v in by_type["pcb_via"]) if by_type["pcb_via"] else 9
vd = min(v["outer_diameter"] for v in by_type["pcb_via"]) if by_type["pcb_via"] else 9
check(f"过孔孔径 ≥ {JLC['min_via_hole']} / 外径 ≥ {JLC['min_via_dia']}", vh >= JLC["min_via_hole"] and vd >= JLC["min_via_dia"],
      f"实际 {vh}/{vd}mm，共 {len(by_type['pcb_via'])} 个")

# 4. 不同网络铜皮间距
worst = (9.0, None)
for layer, items in copper.items():
    geoms = [g for g, _, _ in items]
    owner = [find(("c", (layer, i))) for i in range(len(items))]
    tree = STRtree(geoms)
    for i, g in enumerate(geoms):
        for j in tree.query(g.buffer(0.5)):
            j = int(j)
            if j <= i or owner[i] == owner[j]:
                continue
            d = g.distance(geoms[j])
            if d < worst[0]:
                worst = (d, (layer, items[i][1], items[j][1], g.centroid.coords[0]))
check(f"不同网络铜皮间距 ≥ {JLC['min_clearance']}mm", worst[0] >= JLC["min_clearance"],
      f"最小 {worst[0]:.3f}mm @ {worst[1][0]} {worst[1][1]}-{worst[1][2]} ({worst[1][3][0]:.1f},{worst[1][3][1]:.1f})"
      if worst[1] else "")

# 5. 铜皮在板内并离板边足够远
edge = outline.exterior
bad_edge = []
for layer, items in copper.items():
    for g, kind, ref in items:
        d = g.distance(edge) if outline.contains(g) else -g.difference(outline).area
        if d < JLC["copper_to_edge"]:
            bad_edge.append((round(d, 3), kind, label(ref) if kind == "pad" and ref else ref))
check(f"铜皮离板边 ≥ {JLC['copper_to_edge']}mm", not bad_edge, f"{sorted(bad_edge)[:5]}" if bad_edge else "")

# 6. 铜皮离非金属化孔
holes = [(Point(h["x"], h["y"]).buffer(h["hole_diameter"] / 2, quad_segs=16), h) for h in by_type["pcb_hole"]]
bad_hole = []
for layer, items in copper.items():
    tree = STRtree([g for g, _, _ in items])
    for hg, h in holes:
        for j in tree.query(hg.buffer(JLC["copper_to_npth"] + 0.01)):
            g, kind, ref = items[int(j)]
            d = g.distance(hg)
            if d < JLC["copper_to_npth"]:
                bad_hole.append((round(d, 3), kind, label(ref) if kind == "pad" and ref else ref, h["hole_diameter"]))
check(f"铜皮离非金属化孔 ≥ {JLC['copper_to_npth']}mm", not bad_hole, f"{sorted(bad_hole)[:5]}" if bad_hole else "")

# 7. MX 轴孔位（每个键都要有 5 个标准孔，位置误差 < 0.01mm）
keys = LAYOUT[SIDE]["keys"]
miss = []
for k in keys:
    for (dx, dy), dia in MX_HOLES:
        ox, oy = rot((dx, dy), k["r"])
        x, y = k["x"] + ox, k["y"] + oy
        if not any(abs(h["x"] - x) < 0.01 and abs(h["y"] - y) < 0.01 and abs(h["hole_diameter"] - dia) < 0.05
                   for h in by_type["pcb_hole"]):
            miss.append((k["name"], dx, dy, dia))
check("MX 轴孔位与标准一致（21 键 × 5 孔）", not miss, f"缺失 {miss[:4]}" if miss else f"{len(keys) * 5} 个孔全部对上")

# 8. 热插拔座：每个座子的两个焊盘分别挨着 MX 两个引脚孔（同一侧），且在背面
bad_sock = []
for i, k in enumerate(keys, 1):
    pads = [(e, g) for e, g, sp in pad_info if sp and comp_name[sport[sp]["source_component_id"]] == f"SK{i}"]
    if len(pads) != 2 or any(e["layer"] != "bottom" for e, _ in pads):
        bad_sock.append((f"SK{i}", "pads/layer"))
        continue
    for (hx, hy) in ((-3.81, 2.54), (2.54, 5.08)):
        ox, oy = rot((hx, hy), k["r"])
        hp = Point(k["x"] + ox, k["y"] + oy)
        dmin = min(g.distance(hp) for _, g in pads)
        if dmin > 2.5:
            bad_sock.append((f"SK{i}", (hx, hy), round(dmin, 2)))
check("热插拔座在背面，焊盘紧挨对应的 MX 引脚孔", not bad_sock, f"{bad_sock[:4]}" if bad_sock else "")

# 9. 二极管极性：负极（1 脚，C81598 定义）接行线，正极接本键座子
bad_d = []
for i, k in enumerate(keys, 1):
    d_ports = {sport[p]["name"]: p for p in sport if comp_name[sport[p]["source_component_id"]] == f"D{i}"}
    cath, anode = d_ports.get("cathode"), d_ports.get("anode")
    if sport[cath]["pin_number"] != 1:
        bad_d.append((f"D{i}", "cathode is not pin1"))
    if port_net.get(cath) != f"ROW{k['row']}":
        bad_d.append((f"D{i}", "cathode net", port_net.get(cath)))
    sk2 = next(p for p in sport if comp_name[sport[p]["source_component_id"]] == f"SK{i}" and sport[p]["name"] == "pin2")
    if port_net.get(anode) != port_net.get(sk2):
        bad_d.append((f"D{i}", "anode not to SK pin2"))
check("二极管极性：1 脚负极→行线，正极→本键（COL2ROW）", not bad_d, f"{bad_d[:4]}" if bad_d else "21 个全部正确")

# 10. 矩阵：每个 (行, 列) 唯一；列/行接到预期的 XIAO 引脚，且与 Zephyr 引脚定义一致
pairs = [(k["row"], k["col"]) for k in keys]
check("矩阵位置唯一（无重复行列）", len(set(pairs)) == len(pairs), f"{len(pairs)} 键")
u1 = {sport[p]["name"]: p for p in sport if comp_name[sport[p]["source_component_id"]] == "U1"}
u1_hints = {sport[p]["name"]: sport[p].get("port_hints", []) for p in sport if comp_name[sport[p]["source_component_id"]] == "U1"}
bad_pin = []
for nets, pins in (("COL", COL_PINS), ("ROW", ROW_PINS)):
    for idx, d in enumerate(pins):
        gpio = ZEPHYR_XIAO[d]
        name = next((n for n, hints in u1_hints.items() if d in hints or n == d), None)
        port = u1.get(name)
        if not port or port_net.get(port) != f"{nets}{idx}":
            bad_pin.append((d, name, port_net.get(port)))
        if gpio not in (u1_hints.get(name, []) + [name]):
            bad_pin.append((d, "gpio mismatch", gpio, u1_hints.get(name)))
check("XIAO 引脚分配与 Zephyr 官方定义一致", not bad_pin, f"{bad_pin[:4]}" if bad_pin else
      "列 D0–D5 = P0.02/03/28/29/04/05，行 D7–D10 = P1.12–P1.15")

# 11. 电源通路
def net_of(comp, pin):
    p = next(p for p in sport if comp_name[sport[p]["source_component_id"]] == comp and sport[p]["name"] == pin)
    return port_net.get(p)


power_ok = (net_of("J1", "pin1") == net_of("SW1", "pin2") and net_of("SW1", "pin1") == net_of("U1", "BAT_POS")
            and net_of("J1", "pin2") == "GND" and net_of("U1", "GND2") == "GND" and net_of("U1", "GND1") == "GND"
            and net_of("J1", "pin1") != net_of("U1", "BAT_POS"))
check("电源：电池+ → 开关 → XIAO VBAT；电池− → GND", power_ok)

# 12. 所有贴片元件都在背面（单面贴片）
top_parts = [pcb_comp_name[k] for k, v in pcb_comp.items() if v["layer"] != "bottom"]
check("所有元件在背面（嘉立创单面贴片）", not top_parts, f"正面有 {top_parts}" if top_parts else "")

# 13. 所有禁布区（XIAO 天线、非金属化孔周围）内没有走线/过孔
bad_ko = []
for ko in by_type["pcb_keepout"]:
    if ko["shape"] == "circle":
        kp = Point(ko["center"]["x"], ko["center"]["y"]).buffer(ko["radius"], quad_segs=16)
    else:
        kp = rect_poly(ko["center"]["x"], ko["center"]["y"], ko["width"], ko["height"])
    for layer in ko["layers"]:
        for g, kind, ref in copper[layer]:
            if kind in ("trace", "via") and g.intersects(kp):
                bad_ko.append((layer, kind))
check("禁布区（天线、孔周围）内无走线/过孔", not bad_ko, f"{bad_ko[:4]}" if bad_ko else f"{len(by_type['pcb_keepout'])} 个禁布区")

# 14. XIAO 焊盘全部在板内（USB 一端允许伸出板边）
xiao_pads = [g for e, g, sp in pad_info if sp and comp_name[sport[sp]["source_component_id"]] == "U1"]
check("XIAO 22 个焊盘全部在板内", len(xiao_pads) == 22 and all(outline.contains(g) for g in xiao_pads),
      f"{len(xiao_pads)} 个")

def comp_pads(comp):
    return [e for e, g, sp in pad_info if sp and comp_name[sport[sp]["source_component_id"]] == comp]


def pad_center(comp, hint):
    e = next(e for e in comp_pads(comp) if hint in (e.get("port_hints") or []) or f"pin{hint}" in (e.get("port_hints") or []))
    return (e["x"], e["y"])


def signed_out(pt):
    """点在板外为正（到板边的距离），板内为负。"""
    p = Point(pt)
    return (-1 if outline.contains(p) else 1) * p.distance(outline.exterior)


# 15. XIAO 的 USB 口朝向板边，并伸出板边 0.1–1.0mm（插头才插得到底）
mid = lambda a, b: ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)  # noqa: E731
usb_end = mid(pad_center("U1", "pin1"), pad_center("U1", "pin14"))
far_end = mid(pad_center("U1", "pin7"), pad_center("U1", "pin8"))
ux, uy = usb_end[0] - far_end[0], usb_end[1] - far_end[1]
ln = math.hypot(ux, uy)
# Seeed 官方封装 F.Fab：USB 端面在 1/14 脚中心线外 11.08 - 8.15 = 2.93mm
usb_face = (usb_end[0] + ux / ln * 2.93, usb_end[1] + uy / ln * 2.93)
over = signed_out(usb_face)
check("XIAO USB 口在板边且伸出 0.1–1.0mm", 0.1 <= over <= 1.0, f"伸出 {over:.2f}mm")

# 16. 电源开关拨杆伸出板边（由 3D 模型实测：信号脚中线 → 拨杆尖 5.05mm，→ 本体前沿 4.0mm）
sig = mid(pad_center("SW1", "1"), pad_center("SW1", "3"))
# 前沿两个固定焊盘（立创封装里四个固定焊盘都叫 pin4）：取离信号脚中线最远的两个
mounts = sorted((e for e in comp_pads("SW1") if not ({"1", "2", "3", "pin1", "pin2", "pin3"} & set(e.get("port_hints") or []))),
                key=lambda e: -math.hypot(e["x"] - sig[0], e["y"] - sig[1]))[:2]
front = mid((mounts[0]["x"], mounts[0]["y"]), (mounts[1]["x"], mounts[1]["y"]))
fx, fy = front[0] - sig[0], front[1] - sig[1]
fl = math.hypot(fx, fy)
tip = (sig[0] + fx / fl * 5.046, sig[1] + fy / fl * 5.046)
check("电源开关拨杆伸出板边 ≥ 0.5mm", signed_out(tip) >= 0.5, f"伸出 {signed_out(tip):.2f}mm")

# 17. 二极管丝印负极竖线紧挨负极焊盘（下单时对照嘉立创预览图里元件的负极色带）
silk_by_comp = defaultdict(list)
for e in by_type["pcb_silkscreen_path"]:
    silk_by_comp[e.get("pcb_component_id")].append(e)
bad_mark = []
for i in range(1, len(keys) + 1):
    pc_id = next(k for k, v in pcb_comp_name.items() if v == f"D{i}")
    cath = pad_center(f"D{i}", "cathode")
    anode = pad_center(f"D{i}", "anode")
    bars = []
    for e in silk_by_comp[pc_id]:
        r = e["route"]
        for a, b in zip(r, r[1:]):
            L_ = math.hypot(b["x"] - a["x"], b["y"] - a["y"])
            if 1.6 < L_ < 1.9:   # 负极竖线长 1.75mm（两条长边 2.75mm，短勾 0.19mm）
                bars.append(((a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2))
    if len(bars) != 1 or math.dist(bars[0], cath) >= math.dist(bars[0], anode):
        bad_mark.append((f"D{i}", len(bars)))
check("二极管丝印负极标记在负极焊盘一侧", not bad_mark, f"{bad_mark[:4]}" if bad_mark else "21 个")

# 18. 电池座丝印 + 挨着电池正极焊盘（J1.1 → 开关），− 挨着 GND
txt = {e["text"]: (e["anchor_position"]["x"], e["anchor_position"]["y"]) for e in by_type["pcb_silkscreen_text"]
       if e["text"] in ("+", "-")}
j1p, j1n = pad_center("J1", "1"), pad_center("J1", "2")
ok_bat = ("+" in txt and "-" in txt and math.dist(txt["+"], j1p) < math.dist(txt["+"], j1n)
          and math.dist(txt["-"], j1n) < math.dist(txt["-"], j1p) and net_of("J1", "pin2") == "GND")
check("电池座丝印 +/− 与实际接线一致", ok_bat)

n_fail = sum(1 for ok, _, _ in results if not ok)
print(f"\n{len(results) - n_fail}/{len(results)} 项通过" + ("" if not n_fail else f"，{n_fail} 项失败"))
sys.exit(1 if n_fail else 0)

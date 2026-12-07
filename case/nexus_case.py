"""nexus42 无线版外壳：上壳（定位板 + 围边一体）+ 底板（带元件凹槽）+ 侧翻底座。

数据来源：
  pcb/layout.generated.json    外形、按键、立柱孔、XIAO/开关/电池座位置（与 PCB 同源）
  pcb/dist/<side>/circuit.json 背面元件的实际焊盘（求占位范围）
元件高度（PCB 背面往下，mm）全部来自 3D 模型实测：
  热插拔座 1.85（立创 C41430893 模型）  二极管 1.10（C81598）  开关 1.50（C431540）
  电池座 5.50（C295747）                XIAO 4.46（Seeed 官方 STEP，含 USB-C）
用法：.venv/bin/python case/nexus_case.py
"""
import json
import math
from pathlib import Path

import numpy as np
from shapely import affinity
from shapely.geometry import MultiPoint, Point, Polygon, box, shape
from shapely.ops import unary_union

import corne_case as cc
from corne_case import cylinder, prism, rect, save_stl

ROOT = Path(__file__).resolve().parent.parent
LAYOUT = json.loads((ROOT / "pcb/layout.generated.json").read_text())
OUT = ROOT / "case/output/nexus"
CIRCUIT = {"left": ROOT / "pcb/dist/index/circuit.json", "right": ROOT / "pcb/dist/right/circuit.json"}

# ---------- 叠层（z=0 为底板底面）----------
BOTTOM_T = 4.0          # 底板厚（凹槽处剩 FLOOR）
FLOOR = 0.8
GAP = 3.0               # PCB 背面到底板顶面（热插拔座 1.85 + 余量）
PCB_T = 1.6
PCB_BOT = BOTTOM_T + GAP
PCB_TOP = PCB_BOT + PCB_T
PLATE_TOP = PCB_TOP + 5.0
PLATE_T, LIP_T = 3.0, 1.5
PLATE_BOT = PLATE_TOP - PLATE_T
POCKET_DEPTH = BOTTOM_T - FLOOR

HEIGHT = {"SK": 1.85, "D": 1.10, "SW": 1.50, "J": 5.50, "U": 4.46}
CLEARANCE_Z = 0.3       # 元件底面到底板（或凹槽底）至少留的空隙
PCB_CLEAR, WALL = 0.5, 2.2
SWITCH_HOLE = 14.0
CLIP_POCKET = (14.4, 16.0)
POST_D, PILOT_D, SCREW_D, HEAD_D, HEAD_DEPTH = 4.4, 1.8, 2.4, 4.2, 2.0

# 电池：301230（3.0 x 12 x 30mm，约 110mAh）——XIAO 键盘常用尺寸；凹槽留 0.5mm 余量
BATTERY = (12.0, 30.0, 3.0)
BATTERY_MARGIN = 0.5

# XIAO（Seeed 官方 STEP 实测）：PCB 端面在 1/14 脚中心线外 2.93mm，USB-C 再伸出 1.52mm；
# USB-C 座中心在 PCB 背面以下 2.36mm
XIAO_USB_BEYOND_PCB = 1.52
USB_CENTER_BELOW = 2.36
USB_OPEN_W, USB_OPEN_H = 13.0, 9.0     # 插头外壳一般 ≤ 12 x 7mm


def rot(v, deg):
    a = math.radians(deg)
    return (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))


def at(p, dx, dy):
    o = rot((dx, dy), p["r"])
    return (p["x"] + o[0], p["y"] + o[1])


def component_footprints(side):
    """每个背面元件的占位多边形（焊盘 + 孔的凸包外扩 0.5mm），以及高度。"""
    c = json.loads(CIRCUIT[side].read_text())
    src = {e["source_component_id"]: e["name"] for e in c if e["type"] == "source_component"}
    name_of = {e["pcb_component_id"]: src[e["source_component_id"]] for e in c if e["type"] == "pcb_component"}
    pts = {}
    for e in c:
        if e["type"] in ("pcb_smtpad", "pcb_hole") and e.get("pcb_component_id"):
            n = name_of[e["pcb_component_id"]]
            if e["type"] == "pcb_smtpad" and e["shape"] == "polygon":
                pts.setdefault(n, []).extend((p["x"], p["y"]) for p in e["points"])
            else:
                w = e.get("width", e.get("hole_diameter", 0)) / 2
                h = e.get("height", e.get("hole_diameter", 0)) / 2
                pts.setdefault(n, []).extend([(e["x"] - w, e["y"] - h), (e["x"] + w, e["y"] + h),
                                              (e["x"] - w, e["y"] + h), (e["x"] + w, e["y"] - h)])
    out = {}
    for n, p in pts.items():
        kind = "".join(ch for ch in n if ch.isalpha())
        out[n] = (MultiPoint(p).convex_hull.buffer(0.5), HEIGHT[kind])
    return out


def xiao_body(L):
    """XIAO 本体 + 伸出的 USB-C（在主板坐标里，背面元件 x 已镜像）。"""
    x = L["xiao"]
    # 焊盘坐标系：本体 y -9.87..11.08，x ±8.9；USB 再伸出 1.52
    body = box(-8.9, -9.87, 8.9, 11.08 + XIAO_USB_BEYOND_PCB)
    body = affinity.scale(body, xfact=-1, origin=(0, 0))          # 背面镜像
    body = affinity.rotate(body, x["r"], origin=(0, 0))
    return affinity.translate(body, x["x"], x["y"])


def find_battery_spot(L, obstacles, inner, near):
    """在不碰元件/立柱的地方找电池位置（多个角度、1mm 网格），取离电池座最近的。"""
    bw, bl, _ = BATTERY
    w, l = bw + 2 * BATTERY_MARGIN, bl + 2 * BATTERY_MARGIN
    blocked = unary_union(obstacles)
    best = None
    minx, miny, maxx, maxy = inner.bounds
    base_r = L["xiao"]["r"]
    for ang in sorted({(base_r + a) % 180 for a in range(0, 180, 15)}):
        cand = rect(0, 0, w, l, ang)
        for xx in np.arange(minx, maxx, 1.0):
            for yy in np.arange(miny, maxy, 1.0):
                g = affinity.translate(cand, xx, yy)
                if inner.contains(g) and not g.intersects(blocked):
                    d = Point(xx, yy).distance(Point(near))
                    if best is None or d < best[0]:
                        best = (d, g, (xx, yy, ang))
    return best


def build(side):
    L = LAYOUT[side]
    outline = Polygon([(p["x"], p["y"]) for p in L["outline"]])
    comps = component_footprints(side)
    xiao = xiao_body(L)
    comps["U1"] = (xiao.buffer(0.5), HEIGHT["U"])

    cavity = unary_union([outline.buffer(PCB_CLEAR, quad_segs=8), xiao.buffer(PCB_CLEAR)])
    outer = cavity.buffer(WALL, quad_segs=8)
    keys = L["keys"]
    posts = [Point(h["x"], h["y"]) for h in L["holes"]]

    # 需要凹槽的元件：高度 + 余量 > GAP
    pockets = [g for n, (g, hgt) in comps.items() if hgt + CLEARANCE_Z > GAP]
    # 电池放在凹槽底上（顶面 z = FLOOR + 厚度），可以叠在矮元件（座子/二极管/开关）下面；
    # 只需避开电池顶面以下还会伸下来的高元件和立柱
    bat_top = FLOOR + BATTERY[2]
    tall = [g for n, (g, h) in comps.items() if PCB_BOT - h - bat_top < CLEARANCE_Z]
    obstacles = tall + [p.buffer(POST_D / 2 + 0.6) for p in posts]
    j1 = (L["battery"]["x"], L["battery"]["y"])
    spot = find_battery_spot(L, obstacles, outline.buffer(-1.0), j1)
    assert spot, "找不到放电池的位置"
    battery_pocket = spot[1]
    pockets.append(battery_pocket)
    pocket_union = unary_union(pockets)

    # 开口：USB（XIAO 一端，穿过围边和底板边缘）、电源开关拨杆槽
    x = L["xiao"]
    usb_mid = at(x, 0, 0)  # 仅用于方向
    # USB 端面中心（焊盘坐标 y = 11.08 + 1.52，背面镜像不影响 y）
    ux, uy = rot((0, 1), x["r"])
    face = at(x, 0, 11.08 + XIAO_USB_BEYOND_PCB)
    usb_cut = affinity.translate(affinity.rotate(box(-USB_OPEN_W / 2, -3.0, USB_OPEN_W / 2, 25.0), x["r"], origin=(0, 0)),
                                 face[0], face[1])
    usb_z = (PCB_BOT - USB_CENTER_BELOW - USB_OPEN_H / 2, PCB_BOT - USB_CENTER_BELOW + USB_OPEN_H / 2)

    sw = L["power_switch"]
    # 拨杆方向 = 开关局部 -y（背面镜像不改 y）；槽中心取在本体前沿附近
    front = at(sw, 0, -2.5)
    dx, dy = rot((0, -1), sw["r"])
    sw_cut = affinity.translate(affinity.rotate(box(-5.0, -1.0, 5.0, 20.0), sw["r"] + 180, origin=(0, 0)),
                                front[0], front[1])
    sw_z = (PCB_BOT - 2.4, PCB_BOT + 0.01)

    # ---------- 上壳 ----------
    shell = prism(outer.difference(cavity), BOTTOM_T, PLATE_TOP)
    shell += prism(outline.buffer(PCB_CLEAR, quad_segs=8), PLATE_BOT, PLATE_TOP)
    for p in posts:
        shell += cylinder(p.x, p.y, POST_D, BOTTOM_T, PLATE_BOT + 0.01)
    holes = unary_union([rect(k["x"], k["y"], SWITCH_HOLE, SWITCH_HOLE, k["r"]) for k in keys])
    clip = unary_union([rect(k["x"], k["y"], *CLIP_POCKET, k["r"]) for k in keys])
    shell -= prism(holes, PLATE_BOT - 1, PLATE_TOP + 1)
    shell -= prism(clip, PLATE_BOT - 1, PLATE_TOP - LIP_T)
    for p in posts:
        shell -= cylinder(p.x, p.y, PILOT_D, BOTTOM_T - 1, PLATE_TOP - 1.2)
    shell -= prism(usb_cut, usb_z[0], usb_z[1])
    shell -= prism(sw_cut, sw_z[0], sw_z[1])

    # ---------- 底板 ----------
    bottom = prism(outer, 0, BOTTOM_T)
    bottom -= prism(pocket_union, FLOOR, BOTTOM_T + 1)
    # XIAO 下方开窗：看充电灯、按复位键（复位键在 XIAO 元件面，朝下）
    xiao_window = affinity.scale(xiao, 0.6, 0.6)
    bottom -= prism(xiao_window, -1, BOTTOM_T + 1)
    for p in posts:
        bottom -= cylinder(p.x, p.y, SCREW_D, -1, BOTTOM_T + 1)
        bottom -= cylinder(p.x, p.y, HEAD_D, -1, HEAD_DEPTH)
    bottom -= prism(usb_cut.intersection(outer.difference(outline.buffer(-2))), usb_z[0], BOTTOM_T + 1)

    plan = dict(outline=outline, cavity=cavity, outer=outer, keys=keys, posts=posts, comps=comps,
                pockets=pocket_union, battery=battery_pocket, battery_spot=spot[2], usb_cut=usb_cut,
                sw_cut=sw_cut, usb_z=usb_z, sw_z=sw_z, xiao=xiao, holes=holes, clip=clip,
                trrs_cut=sw_cut)  # trrs_cut：供 corne_case.tent_base 让开开关槽
    return shell, bottom, plan


def verify(side, plan):
    """用代码检查外壳和 PCB/元件不冲突。"""
    res = []

    def chk(ok, msg):
        res.append(ok)
        print(f"[{side}] {'PASS' if ok else 'FAIL'} {msg}")

    # 1. 每个背面元件下方的空间够（凹槽内 GAP + 凹槽深度，否则 GAP）
    worst = 99
    for n, (g, h) in plan["comps"].items():
        inside_pocket = plan["pockets"].buffer(1e-6).contains(g)
        avail = GAP + (POCKET_DEPTH if inside_pocket else 0)
        worst = min(worst, avail - h)
        if avail - h < CLEARANCE_Z - 1e-6:
            chk(False, f"{n} 高 {h}mm，可用 {avail}mm")
    chk(worst >= CLEARANCE_Z - 1e-6, f"所有背面元件下方留空 ≥ {CLEARANCE_Z}mm（最紧 {worst:.2f}mm）")
    # 1b. 电池顶面到它上方每个元件的底面至少留空 CLEARANCE_Z
    bat_top = FLOOR + BATTERY[2]
    gaps = [(PCB_BOT - h) - bat_top for n, (g, h) in plan["comps"].items() if g.intersects(plan["battery"])]
    chk(all(gp >= CLEARANCE_Z for gp in gaps), f"电池上方元件不压电池（最小间隙 {min(gaps, default=99):.2f}mm，{len(gaps)} 个元件在电池上方）")
    # 2. 电池凹槽够深
    bat_space = GAP + POCKET_DEPTH - BATTERY[2]
    chk(bat_space >= 0.5, f"电池 {BATTERY[0]}x{BATTERY[1]}x{BATTERY[2]} 放得下（厚度方向余 {bat_space:.1f}mm），位置 {tuple(round(v, 1) for v in plan['battery_spot'])}")
    # 3. 立柱不碰元件，并且在 PCB 孔里居中（同一份坐标）
    clash = [i for i, p in enumerate(plan["posts"]) for n, (g, _) in plan["comps"].items()
             if p.buffer(POST_D / 2).intersects(g)]
    chk(not clash, f"{len(plan['posts'])} 根立柱不碰任何背面元件")
    # 4. 定位板轴孔 = PCB 上的轴位（同一份 layout）
    chk(len(plan["keys"]) == 21, "定位板 21 个轴孔与 PCB 按键坐标同源")
    # 5. USB 开口覆盖 USB-C 座 + 插头；开关槽覆盖拨杆
    usb_face_ok = plan["usb_cut"].buffer(-1).intersects(plan["outer"].exterior)
    chk(usb_face_ok, "USB 开口穿透围边")
    chk(plan["sw_cut"].intersects(plan["outer"].exterior), "开关拨杆槽穿透围边")
    # 6. 底板凹槽不和立柱螺丝孔重叠
    over = [p for p in plan["posts"] if plan["pockets"].intersects(p.buffer(HEAD_D / 2 + 0.5))]
    chk(not over, "凹槽避开螺丝沉孔")
    return all(res)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ok_all = True
    for side in ("left", "right"):
        shell, bottom, plan = build(side)
        ok_all &= verify(side, plan)
        parts = [("top", shell), ("bottom", bottom)]
        parts += [(f"tent{d}", cc.tent_base(plan, d)) for d in cc.TENT_ANGLES]
        for name, m in parts:
            tm = save_stl(m, OUT / f"{name}_{side}.stl")
            ext = tm.extents
            print(f"  {name}_{side}: {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm, "
                  f"watertight={tm.is_watertight}, {tm.volume / 1000:.1f} cm³")
            ok_all &= tm.is_watertight
        (OUT / f"plan_{side}.json").write_text(json.dumps(dict(battery_spot=plan["battery_spot"],
                                                               stack=dict(bottom=BOTTOM_T, gap=GAP, pcb_bot=PCB_BOT,
                                                                          plate_top=PLATE_TOP)), indent=1))
    print("\n外壳检查全部通过" if ok_all else "\n外壳检查有失败项")


if __name__ == "__main__":
    main()

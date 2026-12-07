"""Corne v4 (cherry hotswap) 的 3D 打印外壳：上壳（定位板 + 围边一体）+ 底板。

免焊组装：轴插进上壳定位板 → PCB 从下面压到轴脚上（热插拔座）→ 盖底板 → M2 自攻螺丝拧进上壳的立柱。
立柱穿过 PCB 上官方铜柱用的 5mm 孔，所以 PCB 位置是被立柱定死的。

用法：
    .venv/bin/python tools/corne_geometry.py    # 从官方文件提取几何（只需一次）
    .venv/bin/python case/corne_case.py
"""
import json
import math
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import Point, box, shape
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
GEOM = ROOT / "case/corne_left.json"
OUT = ROOT / "case/output/corne"

# ---------------- 参数（mm） ----------------
INCLUDE_OPTIONAL_KEYS = False   # True = 46 键（内侧多 2 个键位），False = 42 键

# 叠层高度，z=0 为底板底面
BOTTOM_T = 2.0                  # 底板厚
GAP_UNDER_PCB = 2.5             # PCB 背面热插拔座/元件的空间（与官方一致）
PCB_T = 1.6
PCB_BOT = BOTTOM_T + GAP_UNDER_PCB
PCB_TOP = PCB_BOT + PCB_T
PLATE_TOP = PCB_TOP + 5.0       # MX 标准：定位板顶面到 PCB 顶面 5mm
LIP_T = 1.5                     # 卡扣边厚度
PLATE_T = 3.0                   # 定位板总厚（轴位周围挖到 1.5mm）
PLATE_BOT = PLATE_TOP - PLATE_T

PCB_CLEAR = 0.5                 # PCB 四周间隙
WALL = 2.2                      # 围边厚度
SWITCH_HOLE = 14.0              # 轴孔，按试孔结果调整（PLA 常用 14.0–14.1）
CLIP_POCKET = (14.4, 16.0)      # 卡扣让位槽（轴的局部 x, y），卡扣在 y 方向

POST_D = 4.4                    # 立柱外径（PCB 孔 5.0）
PILOT_D = 1.8                   # M2 自攻螺丝底孔
SCREW_D = 2.4                   # 底板通孔
HEAD_D, HEAD_DEPTH = 4.2, 1.2   # 螺丝头沉孔

USB_OPEN = dict(w=13.0, z0=-1.0, z1=PCB_BOT + 4.0)     # USB-C 线头开口
TRRS_OPEN = dict(w=8.5, z0=-1.0, z1=PCB_BOT + 4.0)     # TRRS 线头开口
BUTTON_HOLE_D = 3.0             # 底板上的 BOOT/RESET 按钮孔（用牙签按）

# 侧翻底座（tenting）：内侧垫高，前臂不用平转
TENT_ANGLES = [6, 10]           # 生成哪几个角度
TENT_BASE_T = 2.0               # 外侧最薄处
TENT_MARGIN = 2.0               # 底座比键盘外沿大一圈
TENT_RECESS = 0.8               # 顶面凹槽深度，键盘放进去不会滑
TENT_FIT = 0.3                  # 凹槽间隙


# ---------------- 几何工具 ----------------
def rect(cx, cy, w, h, rot=0.0):
    r = box(-w / 2, -h / 2, w / 2, h / 2)
    r = affinity.rotate(r, rot, origin=(0, 0))
    return affinity.translate(r, cx, cy)


def to_cs(geom):
    rings = []
    for poly in getattr(geom, "geoms", [geom]):
        rings.append(np.array(poly.exterior.coords[:-1]))
        rings += [np.array(i.coords[:-1]) for i in poly.interiors]
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def prism(geom, z0, z1):
    return to_cs(geom).extrude(z1 - z0).translate((0, 0, z0))


def cylinder(x, y, d, z0, z1):
    return prism(Point(x, y).buffer(d / 2, quad_segs=16), z0, z1)


def save_stl(man, path):
    mesh = man.to_mesh()
    # process=False：原样导出 manifold 的网格，不让 trimesh 合并顶点（合并会把细小特征弄坏）
    tm = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts, process=False)
    tm.export(path)
    return tm


# ---------------- 外壳 ----------------
def build(g):
    outline = shape(g["outline"])
    cavity = outline.buffer(PCB_CLEAR, quad_segs=8)
    outer = outline.buffer(PCB_CLEAR + WALL, quad_segs=8)
    keys = [s for s in g["switches"] if INCLUDE_OPTIONAL_KEYS or not s["optional"]]
    usb = g["parts"]["TYPE"][0]
    trrs = g["parts"]["PJ-398A-5A"][0]
    buttons = g["parts"]["TS-1088R-02026"]
    big = 40.0

    # 线材开口：USB 朝 +y（远离你），TRRS 朝 +x（内侧，左右两半相对）
    usb_cut = box(usb["x"] - USB_OPEN["w"] / 2, usb["y"] + 2.0, usb["x"] + USB_OPEN["w"] / 2, usb["y"] + big)
    trrs_cut = box(trrs["x"] - 1.5, trrs["y"] - TRRS_OPEN["w"] / 2, trrs["x"] + big, trrs["y"] + TRRS_OPEN["w"] / 2)

    # --- 上壳 ---
    shell = prism(outer.difference(cavity), BOTTOM_T, PLATE_TOP)
    shell += prism(cavity, PLATE_BOT, PLATE_TOP)
    for s in g["spacers"]:
        shell += cylinder(s["x"], s["y"], POST_D, BOTTOM_T, PLATE_BOT + 0.01)

    holes = unary_union([rect(k["x"], k["y"], SWITCH_HOLE, SWITCH_HOLE, k["rot"]) for k in keys])
    pockets = unary_union([rect(k["x"], k["y"], *CLIP_POCKET, k["rot"]) for k in keys])
    shell -= prism(holes, PLATE_BOT - 1, PLATE_TOP + 1)
    shell -= prism(pockets, PLATE_BOT - 1, PLATE_TOP - LIP_T)
    for s in g["spacers"]:
        shell -= cylinder(s["x"], s["y"], PILOT_D, BOTTOM_T - 1, PLATE_TOP - 1.2)
    shell -= prism(usb_cut, USB_OPEN["z0"], USB_OPEN["z1"])
    shell -= prism(trrs_cut, TRRS_OPEN["z0"], TRRS_OPEN["z1"])

    # --- 底板 ---
    bottom = prism(outer, 0, BOTTOM_T)
    for s in g["spacers"]:
        bottom -= cylinder(s["x"], s["y"], SCREW_D, -1, BOTTOM_T + 1)
        bottom -= cylinder(s["x"], s["y"], HEAD_D, -1, HEAD_DEPTH)
    for b in buttons:
        bottom -= cylinder(b["x"], b["y"], BUTTON_HOLE_D, -1, BOTTOM_T + 1)
    bottom -= prism(usb_cut.intersection(outer.difference(outline.buffer(-1))), -1, BOTTOM_T + 1)
    bottom -= prism(trrs_cut.intersection(outer.difference(outline.buffer(-1))), -1, BOTTOM_T + 1)

    # 自检：立柱不能撞到轴孔/让位槽
    for s in g["spacers"]:
        post = Point(s["x"], s["y"]).buffer(POST_D / 2)
        clash = post.intersection(pockets.union(holes)).area
        assert clash < 1e-6, f"post at {s} clashes with switch pocket ({clash:.3f} mm²)"

    plan = dict(outline=outline, cavity=cavity, outer=outer, holes=holes, pockets=pockets,
                usb_cut=usb_cut.intersection(outer.buffer(2)), trrs_cut=trrs_cut.intersection(outer.buffer(2)),
                spacers=g["spacers"], buttons=buttons, keys=keys)
    return shell, bottom, plan


def tent_axis_x(plan):
    """侧翻转轴：外侧边（左半为最左边），内侧（拇指、USB、TRRS 一侧）被垫高。"""
    return plan["outer"].bounds[0] - TENT_MARGIN


def tent_base(plan, deg):
    """侧翻底座：楔形，内侧高。键盘（底板）放进顶面 0.8mm 深的凹槽里，不用螺丝。"""
    x0 = tent_axis_x(plan)
    k = math.tan(math.radians(deg))
    foot = plan["outer"].buffer(TENT_MARGIN, quad_segs=8)

    def lift(dz):  # z → z + 坡面高度
        return lambda v: (v[0], v[1], v[2] + TENT_BASE_T + (v[0] - x0) * k + dz)

    wedge = prism(foot, 0, 1).warp(lambda v: (v[0], v[1], v[2] * (TENT_BASE_T + (v[0] - x0) * k)))
    recess = plan["outer"].buffer(TENT_FIT, quad_segs=8)
    wedge -= prism(recess, 0, 20).warp(lift(-TENT_RECESS))
    # 线材开口处不要挡住插头
    for cut in (plan["usb_cut"], plan["trrs_cut"]):
        wedge -= prism(cut.buffer(1), 0, 20).warp(lift(-TENT_RECESS))
    return wedge


def fit_test():
    """轴孔松紧测试条：13.9 / 14.0 / 14.1 三个孔，左边小右边大，旁边刻 1/2/3 个点。"""
    sizes = [13.9, 14.0, 14.1]
    bar = prism(box(0, 0, 22 * len(sizes) + 2, 26), 0, PLATE_T)
    for i, sz in enumerate(sizes):
        cx = 12 + 22 * i
        bar -= prism(rect(cx, 13, sz, sz), -1, PLATE_T + 1)
        bar -= prism(rect(cx, 13, CLIP_POCKET[0] + (sz - 14), CLIP_POCKET[1]), -1, PLATE_T - LIP_T)
        for j in range(i + 1):
            bar -= cylinder(cx - 3 + 3 * j, 23.5, 1.2, PLATE_T - 0.6, PLATE_T + 1)
    return bar


# ---------------- 预览 ----------------
def svg_d(geom):
    out = []
    for poly in getattr(geom, "geoms", [geom]):
        for ring in [poly.exterior, *poly.interiors]:
            out.append("M" + " L".join(f"{x:.2f},{-y:.2f}" for x, y in ring.coords) + " Z")
    return " ".join(out)


def write_plan_svg(p, path):
    minx, miny, maxx, maxy = p["outer"].bounds
    pad = 14
    w, h = maxx - minx + 2 * pad, maxy - miny + 2 * pad + 24
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{minx - pad:.1f} {-maxy - pad:.1f} {w:.1f} {h:.1f}" '
         f'width="{w * 6:.0f}" height="{h * 6:.0f}" font-family="-apple-system, Helvetica, sans-serif">',
         f'<rect x="{minx - pad}" y="{-maxy - pad}" width="{w}" height="{h}" fill="#fafaf8"/>',
         f'<path d="{svg_d(p["outer"].difference(p["cavity"]))}" fill="#8aa4c8" fill-rule="evenodd"/>',
         f'<path d="{svg_d(p["cavity"])}" fill="#dde6f2"/>',
         f'<path d="{svg_d(p["outline"])}" fill="none" stroke="#2e7d32" stroke-width="0.35" stroke-dasharray="1.5,1"/>',
         f'<path d="{svg_d(p["pockets"])}" fill="#c3d0e3"/>',
         f'<path d="{svg_d(p["holes"])}" fill="#ffffff" stroke="#555" stroke-width="0.25"/>',
         f'<path d="{svg_d(p["usb_cut"])}" fill="#e57373" opacity="0.75"/>',
         f'<path d="{svg_d(p["trrs_cut"])}" fill="#e57373" opacity="0.75"/>']
    for sp in p["spacers"]:
        s.append(f'<circle cx="{sp["x"]}" cy="{-sp["y"]}" r="{POST_D / 2}" fill="#37474f"/>'
                 f'<circle cx="{sp["x"]}" cy="{-sp["y"]}" r="{PILOT_D / 2}" fill="#fff"/>')
    for b in p["buttons"]:
        s.append(f'<circle cx="{b["x"]}" cy="{-b["y"]}" r="{BUTTON_HOLE_D / 2}" fill="none" stroke="#f57c00" stroke-width="0.5"/>')
    ub, tb = p["usb_cut"].bounds, p["trrs_cut"].bounds
    s.append(f'<text x="{(ub[0] + ub[2]) / 2:.1f}" y="{-ub[3] - 2:.1f}" font-size="3.5" text-anchor="middle" fill="#c62828">USB-C</text>')
    s.append(f'<text x="{tb[2] + 1:.1f}" y="{-(tb[1] + tb[3]) / 2 + 1.2:.1f}" font-size="3.5" fill="#c62828">TRRS</text>')
    legend = [("#8aa4c8", f"围边 {WALL}mm"), ("#c3d0e3", "卡扣让位槽"), ("#37474f", "M2 立柱（穿过 PCB 孔）"),
              ("#f57c00", "底板按钮孔 BOOT/RESET"), ("#e57373", "线材开口")]
    ly = -miny + pad + 2
    for i, (c, t) in enumerate(legend):
        lx = minx + (i % 3) * 48
        ly_i = ly + (i // 3) * 6
        s.append(f'<rect x="{lx:.1f}" y="{ly_i:.1f}" width="4" height="4" fill="{c}"/>'
                 f'<text x="{lx + 5.5:.1f}" y="{ly_i + 3.4:.1f}" font-size="3.2" fill="#333">{t}</text>')
    s.append(f'<text x="{minx:.1f}" y="{ly + 16:.1f}" font-size="3.4" fill="#333">'
             f'左半俯视 · 外形 {maxx - minx:.0f}×{maxy - miny:.0f} mm · 总高 {PLATE_TOP:.1f} mm（不含轴和键帽）· 绿色虚线 = PCB 外形</text>')
    s.append("</svg>")
    path.write_text("\n".join(s))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    g = json.loads(GEOM.read_text())
    shell, bottom, plan = build(g)
    write_plan_svg(plan, OUT / "plan_left.svg")

    parts = [("top", shell), ("bottom", bottom)]
    parts += [(f"tent{deg}", tent_base(plan, deg)) for deg in TENT_ANGLES]

    results = {}
    for side, flip in (("left", False), ("right", True)):
        for name, part in parts:
            m = part.mirror((1, 0, 0)) if flip else part
            tm = save_stl(m, OUT / f"{name}_{side}.stl")
            results[f"{name}_{side}"] = tm
    save_stl(fit_test(), OUT / "switch_fit_test.stl")

    for k, tm in results.items():
        ext = tm.extents
        print(f"{k:13s} {ext[0]:6.1f} x {ext[1]:5.1f} x {ext[2]:4.1f} mm  watertight={tm.is_watertight}  "
              f"{tm.volume / 1000:5.1f} cm³ ≈ {tm.volume / 1000 * 1.24:4.0f} g PLA(100%)")
    print(f"keys per side: {len(plan['keys'])}, stack: PCB bottom z={PCB_BOT}, plate top z={PLATE_TOP}")


if __name__ == "__main__":
    main()

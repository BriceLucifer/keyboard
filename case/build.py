"""根据 Ergogen 算出的按键坐标，生成外轮廓、预览图和可打印的 STL。

用法（在项目根目录）：
    npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug
    .venv/bin/python case/build.py
"""
import math
from pathlib import Path

import manifold3d as mf
import numpy as np
import trimesh
import yaml
from shapely import affinity
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
POINTS = ROOT / "ergogen/output/points/points.yaml"
UNITS = ROOT / "ergogen/output/points/units.yaml"
OUT = ROOT / "case/output"

# ---------------- 参数（单位 mm） ----------------
U = 19.0            # 键距
KEY_MARGIN = 1.5    # 键区外沿留边
CLOSE_R = 10.0      # 填平列错位造成的小凹口
ROUND_R = 3.0       # 外轮廓圆角
SWITCH_HOLE = 14.0  # MX 轴孔
MCU_W, MCU_H = 18.0, 33.0     # Pro Micro
TRRS_W, TRRS_H = 12.0, 7.0    # PJ-320A 大致占位

# 测试定位板：只用来插轴、装键帽试手感和指距
TEST_PLATE_T = 3.5      # 总厚度
PLATE_LIP_T = 1.5       # MX 卡扣需要 1.5mm 厚的边
CLIP_POCKET = 15.0      # 底部让位槽


def load():
    pts = yaml.safe_load(POINTS.read_text())
    units = yaml.safe_load(UNITS.read_text())
    return pts, units


def local_to_world(p, dx, dy):
    """把某个点局部坐标系里的偏移换算成世界坐标（Ergogen: y 朝上，r 为逆时针角度）。"""
    a = math.radians(p["r"])
    return (p["x"] + dx * math.cos(a) - dy * math.sin(a),
            p["y"] + dx * math.sin(a) + dy * math.cos(a))


def rect_at(p, w, h, dx=0.0, dy=0.0):
    r = box(-w / 2, -h / 2, w / 2, h / 2)
    r = affinity.translate(r, dx, dy)
    r = affinity.rotate(r, p["r"], origin=(0, 0))
    return affinity.translate(r, p["x"], p["y"])


def left_keys(pts):
    return {n: p for n, p in pts.items()
            if not n.startswith("mirror_") and n.split("_")[0] in ("matrix", "thumb")}


def mirror_axis(pts):
    a = pts["matrix_outer_bottom"]["x"]
    b = pts["mirror_matrix_outer_bottom"]["x"]
    return (a + b) / 2


def build_left(pts, units):
    keys = left_keys(pts)
    ref = pts["matrix_inner_top"]
    mcu = rect_at(ref, MCU_W, MCU_H, units["mcu_x"], units["mcu_y"])
    trrs = rect_at(ref, TRRS_H, TRRS_W, units["trrs_x"] + (MCU_W - TRRS_H) / 2, units["trrs_y"])

    blobs = [rect_at(p, U + 2 * KEY_MARGIN, U + 2 * KEY_MARGIN) for p in keys.values()]
    blobs += [mcu.buffer(1.5, join_style="mitre"), trrs.buffer(1.0, join_style="mitre")]
    # 主控/TRRS 与拇指区之间补实，避免出现凹口
    bridge = [trrs, mcu] + [rect_at(keys[k], U, U) for k in
                            ("thumb_reach_cluster", "thumb_home_cluster", "matrix_inner_bottom")]
    blobs.append(unary_union(bridge).convex_hull)
    shape = unary_union(blobs)
    # 闭运算：填平列错位的台阶凹口；开运算：把凸角倒圆
    shape = shape.buffer(CLOSE_R).buffer(-CLOSE_R)
    shape = shape.buffer(-ROUND_R).buffer(ROUND_R)
    shape = shape.simplify(0.05)

    switches = [rect_at(p, SWITCH_HOLE, SWITCH_HOLE) for p in keys.values()]
    caps = [rect_at(p, U - 1, U - 1) for p in keys.values()]
    pockets = [rect_at(p, CLIP_POCKET, CLIP_POCKET) for p in keys.values()]
    return dict(outline=shape, switches=switches, caps=caps, pockets=pockets,
                mcu=mcu, trrs=trrs, keys=keys)


def mirror_geom(g, axis):
    return affinity.scale(g, xfact=-1, yfact=1, origin=(axis, 0))


# ---------------- 3D ----------------
def to_cross_section(geom):
    rings = []
    polys = getattr(geom, "geoms", [geom])
    for poly in polys:
        rings.append(np.array(poly.exterior.coords[:-1]))
        rings += [np.array(i.coords[:-1]) for i in poly.interiors]
    return mf.CrossSection(rings, mf.FillRule.EvenOdd)


def extrude(geom, h, z0=0.0):
    return to_cross_section(geom).extrude(h).translate((0, 0, z0))


def save_stl(man, path):
    mesh = man.to_mesh()
    tm = trimesh.Trimesh(vertices=mesh.vert_properties[:, :3], faces=mesh.tri_verts)
    tm.export(path)
    return tm


def test_plate(half):
    """测试定位板：上表面 1.5mm 卡扣边，底部挖让位槽，中间留肋保证刚度。"""
    body = extrude(half["outline"], TEST_PLATE_T)
    holes = extrude(unary_union(half["switches"]), TEST_PLATE_T + 2, -1)
    pocket = extrude(unary_union(half["pockets"]), TEST_PLATE_T - PLATE_LIP_T + 1, -1)
    return body - holes - pocket


# ---------------- 预览 SVG ----------------
def svg_path(geom):
    d = []
    for poly in getattr(geom, "geoms", [geom]):
        for ring in [poly.exterior, *poly.interiors]:
            c = list(ring.coords)
            d.append("M" + " L".join(f"{x:.2f},{-y:.2f}" for x, y in c) + " Z")
    return " ".join(d)


def write_preview(left, right, path):
    allg = unary_union([left["outline"], right["outline"]])
    minx, miny, maxx, maxy = allg.bounds
    pad = 12
    vb = f"{minx - pad:.1f} {-maxy - pad:.1f} {maxx - minx + 2 * pad:.1f} {maxy - miny + 2 * pad + 14:.1f}"
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" '
             f'width="{(maxx - minx + 2 * pad) * 4:.0f}" height="{(maxy - miny + 2 * pad + 14) * 4:.0f}" '
             'font-family="-apple-system, Helvetica, sans-serif">',
             f'<rect x="{minx - pad}" y="{-maxy - pad}" width="100%" height="100%" fill="#fafaf8" '
             'transform="scale(1)"/>']
    finger_color = {"outer": "#e8d5f0", "pinky": "#e8d5f0", "ring": "#d5e3f5",
                    "middle": "#d5f0e0", "index": "#f5ead0", "inner": "#f5ead0"}
    for half in (left, right):
        parts.append(f'<path d="{svg_path(half["outline"])}" fill="#ffffff" stroke="#333" stroke-width="0.6"/>')
        for name, cap in zip(half["keys"], half["caps"]):
            col = name.split("_")[1]
            fill = "#f0d9d0" if name.startswith("thumb") else finger_color.get(col, "#eee")
            parts.append(f'<path d="{svg_path(cap)}" fill="{fill}" stroke="#666" stroke-width="0.3"/>')
        for g, label in ((half["mcu"], "MCU"), (half["trrs"], "TRRS")):
            parts.append(f'<path d="{svg_path(g)}" fill="#cfd8dc" stroke="#555" stroke-width="0.3" stroke-dasharray="1,0.6"/>')
            cx, cy = g.centroid.x, g.centroid.y
            parts.append(f'<text x="{cx:.1f}" y="{-cy + 1.2:.1f}" font-size="3.2" text-anchor="middle" fill="#333">{label}</text>')
    w = left["outline"].bounds
    parts.append(f'<text x="{minx:.1f}" y="{-miny + pad + 6:.1f}" font-size="4" fill="#333">'
                 f'单边尺寸约 {w[2] - w[0]:.0f} × {w[3] - w[1]:.0f} mm · 每边 21 键 · 紫=小指 蓝=无名指 绿=中指 黄=食指 红=拇指</text>')
    parts.append("</svg>")
    path.write_text("\n".join(parts))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pts, units = load()
    left = build_left(pts, units)
    axis = mirror_axis(pts)
    right = {k: (mirror_geom(v, axis) if k in ("outline", "mcu", "trrs") else
                 [mirror_geom(g, axis) for g in v] if k in ("switches", "caps", "pockets") else v)
             for k, v in left.items()}

    write_preview(left, right, OUT / "preview.svg")

    for side, half in (("left", left), ("right", right)):
        tm = save_stl(test_plate(half), OUT / f"test_plate_{side}.stl")
        b = half["outline"].bounds
        print(f"{side}: {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm, "
              f"test plate watertight={tm.is_watertight}, volume={tm.volume / 1000:.1f} cm³")
    print(f"written to {OUT}")


if __name__ == "__main__":
    main()

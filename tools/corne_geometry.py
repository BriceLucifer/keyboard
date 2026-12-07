"""从 Corne v4 (cherry hotswap) 官方文件中提取左半边几何信息，输出 case/corne_left.json。

- 外形：官方底板 plates/3x6/pcb/plate-bottom.kicad_pcb（单独的左半轮廓）
- 按键/元件/安装孔：pcbs/corne-cherry/hotswap/corne-cherry.kicad_pcb
两个文件的坐标原点差约 0.4mm，用安装孔配对自动对齐。

坐标约定：输出统一为 y 朝上（KiCad 原始 y 朝下），单位 mm。不依赖 KiCad。
"""
import json
import math
import sys
from pathlib import Path

from shapely import set_precision
from shapely.affinity import translate
from shapely.geometry import LineString, Point, mapping
from shapely.ops import polygonize, unary_union

sys.path.insert(0, str(Path(__file__).parent))
from kicad_sexp import find, first, num, parse  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CRKBD = ROOT / "vendor/crkbd"
PCB = CRKBD / "pcbs/corne-cherry/hotswap/corne-cherry.kicad_pcb"
PLATE = CRKBD / "plates/3x6/pcb/plate-bottom.kicad_pcb"
OUT = ROOT / "case/corne_left.json"


def xy(n):
    return (round(num(n[1]), 4), round(-num(n[2]), 4))


def arc_points(s, m, e, n=24):
    (x1, y1), (x2, y2), (x3, y3) = s, m, e
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    ux = ((x1**2 + y1**2) * (y2 - y3) + (x2**2 + y2**2) * (y3 - y1) + (x3**2 + y3**2) * (y1 - y2)) / d
    uy = ((x1**2 + y1**2) * (x3 - x2) + (x2**2 + y2**2) * (x1 - x3) + (x3**2 + y3**2) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1, a2, a3 = (math.atan2(p[1] - uy, p[0] - ux) for p in (s, m, e))
    tau = 2 * math.pi
    sweep = (a3 - a1) % tau if (a2 - a1) % tau < (a3 - a1) % tau else -((a1 - a3) % tau)
    pts = [(ux + r * math.cos(a1 + sweep * i / n), uy + r * math.sin(a1 + sweep * i / n)) for i in range(n + 1)]
    pts[0], pts[-1] = s, e  # 端点精确对齐，保证能拼成闭合轮廓
    return pts


def bezier_points(p, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        w = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t**2, t**3)
        out.append((sum(w[k] * p[k][0] for k in range(4)), sum(w[k] * p[k][1] for k in range(4))))
    return out


def edge_cuts(pcb):
    lines, holes = [], []
    for c in pcb:
        if not (isinstance(c, list) and c[0].startswith("gr_")):
            continue
        layer = first(c, "layer")
        if not layer or layer[1] != "Edge.Cuts":
            continue
        if c[0] == "gr_line":
            lines.append(LineString([xy(first(c, "start")), xy(first(c, "end"))]))
        elif c[0] == "gr_arc":
            lines.append(LineString(arc_points(xy(first(c, "start")), xy(first(c, "mid")), xy(first(c, "end")))))
        elif c[0] == "gr_curve":
            lines.append(LineString(bezier_points([xy(p) for p in first(c, "pts")[1:]])))
        elif c[0] == "gr_circle":
            ce, en = xy(first(c, "center")), xy(first(c, "end"))
            holes.append(dict(x=ce[0], y=ce[1], d=round(2 * math.dist(ce, en), 3)))
    faces = list(polygonize(set_precision(unary_union(lines), 0.01)))
    return faces, holes


def main():
    pcb = parse(PCB.read_text())
    _, pcb_holes = edge_cuts(pcb)
    pcb_holes = [h for h in pcb_holes if h["x"] < 0]

    plate_faces, plate_holes = edge_cuts(parse(PLATE.read_text()))
    outline = max(plate_faces, key=lambda f: f.area)

    # 底板上的 4 个 M2 孔 = 官方铜柱位置；与 PCB 上最近的 5mm 孔配对，求坐标偏移
    pairs = []
    for ph in plate_holes:
        h = min(pcb_holes, key=lambda h: math.dist((h["x"], h["y"]), (ph["x"], ph["y"])))
        pairs.append((h, ph))
    dx = sum(h["x"] - ph["x"] for h, ph in pairs) / len(pairs)
    dy = sum(h["y"] - ph["y"] for h, ph in pairs) / len(pairs)
    residual = max(math.dist((h["x"], h["y"]), (ph["x"] + dx, ph["y"] + dy)) for h, ph in pairs)
    outline = translate(outline, dx, dy)
    spacers = [dict(x=h["x"], y=h["y"], pcb_hole_d=h["d"]) for h, _ in pairs]

    switches, parts = [], {}
    for fp in find(pcb, "footprint"):
        at = first(fp, "at")
        x, y = num(at[1]), -num(at[2])
        rot = num(at[3]) if len(at) > 3 else 0.0
        if x > 0:
            continue
        name = fp[1].split(":")[1]
        ref = next((p[2] for p in find(fp, "fp_text") if p[1] == "reference"), "")
        if name.startswith("keyswitch_cherrymx_hotswap"):
            switches.append(dict(ref=ref, x=x, y=y, rot=rot,
                                 width=1.5 if "1.5u" in name else 1.0,
                                 optional=ref.startswith("EXSW")))
        elif name.startswith(("TYPE-C", "PJ-398", "TS-1088", "QFN-56")):
            parts.setdefault(name.split("-")[0] if name.startswith("TYPE") else name.split("_")[0], []).append(
                dict(ref=ref, x=x, y=y, rot=rot))

    assert all(outline.contains(Point(s["x"], s["y"])) for s in switches)
    data = dict(source="foostan/crkbd corne-cherry v4 hotswap", outline=mapping(outline),
                spacers=spacers, switches=switches, parts=parts)
    OUT.write_text(json.dumps(data, indent=1))
    b = outline.bounds
    print(f"outline {b[2] - b[0]:.1f} x {b[3] - b[1]:.1f} mm, offset ({dx:.3f}, {dy:.3f}), "
          f"hole match residual {residual:.3f} mm")
    print(f"{len(switches)} switches ({sum(s['optional'] for s in switches)} optional), spacers {spacers}")
    print("parts", {k: [(p['ref'], round(p['x'], 2), round(p['y'], 2), p['rot']) for p in v] for k, v in parts.items()})


if __name__ == "__main__":
    main()

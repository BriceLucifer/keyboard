"""从 circuit.json 画 PCB（独立于 tscircuit 的渲染），可放大局部。

用法：.venv/bin/python pcb/render_pcb.py <circuit.json> <out.png> [cx cy halfsize]
颜色：红 = 正面铜，蓝 = 背面铜，绿点 = 过孔，灰 = 非金属化孔，黄 = 禁布区
"""
import json
import math
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Polygon as MplPolygon  # noqa: E402

LAYER_COLOR = {"top": "#e53935", "bottom": "#1e88e5"}


def rect_pts(x, y, w, h, rot_deg=0.0):
    a = math.radians(rot_deg)
    pts = []
    for dx, dy in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)):
        pts.append((x + dx * math.cos(a) - dy * math.sin(a), y + dx * math.sin(a) + dy * math.cos(a)))
    return pts


def pad_polygon(e):
    if e["shape"] in ("rect", "rotated_rect"):
        return rect_pts(e["x"], e["y"], e["width"], e["height"], e.get("ccw_rotation", 0))
    if e["shape"] == "polygon":
        return [(p["x"], p["y"]) for p in e["points"]]
    if e["shape"] == "circle":
        r = e["radius"]
        return [(e["x"] + r * math.cos(t / 16 * 2 * math.pi), e["y"] + r * math.sin(t / 16 * 2 * math.pi)) for t in range(16)]
    raise ValueError(e["shape"])


def main():
    path, out = sys.argv[1], sys.argv[2]
    zoom = list(map(float, sys.argv[3:6])) if len(sys.argv) >= 6 else None
    c = json.load(open(path))
    fig, ax = plt.subplots(figsize=(12, 9) if not zoom else (10, 10), dpi=130)
    ax.set_facecolor("#111")
    board = next(e for e in c if e["type"] == "pcb_board")
    ax.add_patch(MplPolygon([(p["x"], p["y"]) for p in board["outline"]], closed=True, fill=True,
                            facecolor="#1b2a1b", edgecolor="#cfcfcf", lw=1))
    for e in c:
        t = e["type"]
        if t == "pcb_keepout" and e["shape"] == "circle":
            ax.add_patch(Circle((e["center"]["x"], e["center"]["y"]), e["radius"], fill=False, edgecolor="#fdd835", lw=0.4))
        elif t == "pcb_keepout":
            ax.add_patch(MplPolygon(rect_pts(e["center"]["x"], e["center"]["y"], e["width"], e["height"]),
                                    closed=True, fill=False, edgecolor="#fdd835", hatch="//", lw=0.8))
        elif t == "pcb_smtpad":
            ax.add_patch(MplPolygon(pad_polygon(e), closed=True, facecolor=LAYER_COLOR[e["layer"]], alpha=0.85))
        elif t == "pcb_trace":
            pts = e["route"]
            for a, b in zip(pts, pts[1:]):
                if a.get("route_type") == "wire" and b.get("route_type") == "wire" and a["layer"] == b["layer"]:
                    w = a["width"]
                    col = LAYER_COLOR[a["layer"]] if w >= 0.127 else "#ff00ff"
                    ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color=col, lw=max(w * (40 if zoom else 6), 0.4),
                            solid_capstyle="round", alpha=0.9)
        elif t == "pcb_via":
            ax.add_patch(Circle((e["x"], e["y"]), e["outer_diameter"] / 2, color="#43a047"))
            ax.add_patch(Circle((e["x"], e["y"]), e["hole_diameter"] / 2, color="#111"))
        elif t == "pcb_hole":
            ax.add_patch(Circle((e["x"], e["y"]), e["hole_diameter"] / 2, facecolor="#555", edgecolor="#999", lw=0.3))
    if zoom:
        cx, cy, hs = zoom
        ax.set_xlim(cx - hs, cx + hs)
        ax.set_ylim(cy - hs, cy + hs)
    else:
        xs = [p["x"] for p in board["outline"]]
        ys = [p["y"] for p in board["outline"]]
        ax.set_xlim(min(xs) - 3, max(xs) + 3)
        ax.set_ylim(min(ys) - 3, max(ys) + 3)
    ax.set_aspect("equal")
    ax.set_title("red=top copper, blue=bottom copper, magenta=trace<0.127mm, green=via, grey=NPTH, yellow=keepout",
                 fontsize=8)
    fig.tight_layout()
    fig.savefig(out, facecolor="white")
    print("wrote", out)


if __name__ == "__main__":
    main()

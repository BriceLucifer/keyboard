"""把 Corne 外壳 STL 渲染成 PNG（俯视、仰视、爆炸图），方便不开切片软件就能看。"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

import corne_case as cc  # noqa: E402

OUT = cc.OUT
LIGHT = np.array([0.35, -0.45, 0.82])
LIGHT /= np.linalg.norm(LIGHT)


def shaded(ax, tm, color, offset=(0, 0, 0), alpha=1.0):
    tris = tm.vertices[tm.faces] + np.array(offset)
    n = tm.face_normals
    k = 0.45 + 0.55 * np.clip(n @ LIGHT, 0, 1)
    base = np.array(matplotlib.colors.to_rgb(color))
    cols = np.clip(base[None, :] * k[:, None], 0, 1)
    pc = Poly3DCollection(tris, facecolors=np.c_[cols, np.full(len(cols), alpha)], edgecolors="none")
    ax.add_collection3d(pc)
    return tris.reshape(-1, 3)


def frame(ax, pts, elev, azim):
    lo, hi = pts.min(0), pts.max(0)
    c, r = (lo + hi) / 2, (hi - lo).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r)
    ax.set_ylim(c[1] - r, c[1] + r)
    ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()


def pcb_mesh():
    g = json.loads(cc.GEOM.read_text())
    from shapely.geometry import shape
    m = cc.prism(shape(g["outline"]), cc.PCB_BOT, cc.PCB_TOP).to_mesh()
    return trimesh.Trimesh(m.vert_properties[:, :3], m.tri_verts)


def main():
    top = trimesh.load(OUT / "top_left.stl")
    bottom = trimesh.load(OUT / "bottom_left.stl")
    pcb = pcb_mesh()

    views = [
        ("render_top.png", "上壳 · 俯视（定位板一体）", [(top, "#9fb6d6", (0, 0, 0))], 55, -60),
        ("render_under.png", "上壳 · 仰视（立柱、卡扣让位槽、线材开口）", [(top, "#9fb6d6", (0, 0, 0))], -50, -60),
        ("render_exploded.png", "爆炸图：上壳 / PCB（绿）/ 底板",
         [(top, "#9fb6d6", (0, 0, 28)), (pcb, "#3f8f4f", (0, 0, 12)), (bottom, "#b0b0b0", (0, 0, 0))], 28, -62),
    ]
    # 装好后放在 10° 侧翻底座上
    g = json.loads(cc.GEOM.read_text())
    _, _, plan = cc.build(g)
    deg = max(cc.TENT_ANGLES)
    tent = trimesh.load(OUT / f"tent{deg}_left.stl")
    rot = trimesh.transformations.rotation_matrix(
        -np.radians(deg), [0, 1, 0], [cc.tent_axis_x(plan), 0, 0])
    lift = trimesh.transformations.translation_matrix([0, 0, cc.TENT_BASE_T - cc.TENT_RECESS])
    kb = [m.copy().apply_transform(rot @ lift) for m in (top, bottom)]
    views.append((f"render_tent{deg}.png", f"装在 {deg}° 侧翻底座上（内侧抬高，从用户方向看）",
                  [(kb[0], "#9fb6d6", (0, 0, 0)), (kb[1], "#b0b0b0", (0, 0, 0)), (tent, "#d9b38c", (0, 0, 0))],
                  12, -88))

    plt.rcParams["font.family"] = ["PingFang SC", "Heiti SC", "Arial Unicode MS", "sans-serif"]
    for fname, title, parts, elev, azim in views:
        fig = plt.figure(figsize=(10, 8), dpi=130)
        ax = fig.add_subplot(projection="3d")
        pts = np.vstack([shaded(ax, tm, c, off) for tm, c, off in parts])
        frame(ax, pts, elev, azim)
        fig.suptitle(title, fontsize=14)
        fig.tight_layout()
        fig.savefig(OUT / fname, facecolor="white")
        plt.close(fig)
        print("wrote", OUT / fname)


if __name__ == "__main__":
    main()

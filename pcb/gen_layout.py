"""从 Ergogen 的按键坐标生成 PCB 布局数据（layout.generated.ts），供 tscircuit 使用。

用法（项目根目录）：
    npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug
    .venv/bin/python pcb/gen_layout.py

坐标：mm，y 朝上，角度逆时针为正（与 Ergogen、tscircuit 一致）。
左半为原始坐标，右半为镜像。每一半各自平移到以板子中心为原点。
"""
import json
import math
from pathlib import Path

import yaml
from shapely import affinity
from shapely.geometry import Point, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
PTS = yaml.safe_load((ROOT / "ergogen/output/points/points.yaml").read_text())
OUT = ROOT / "pcb/layout.generated.ts"
OUT_JSON = ROOT / "pcb/layout.generated.json"

U = 19.0
KEY_MARGIN = 1.5            # 键区外沿留边（与外壳一致）
CLOSE_R, ROUND_R = 10.0, 3.0

# XIAO nRF52840：17.8 x 21，USB 一端朝键区上沿，并伸出板边 0.9mm 让插头能插到底
# 注意：XIAO 本体相对焊盘不居中（Seeed 官方封装 F.Fab：y -9.87..11.08），USB 端面比 '中心+10.5' 再多 0.58mm
XIAO_W, XIAO_L, XIAO_OVERHANG = 17.8, 21.0, 0.0   # → USB 端面实际伸出板边约 0.58mm   # USB 端测试焊盘离 XIAO 边 0.79mm，伸出不能超过 0.59
MCU_GAP = 1.5               # XIAO 与内侧一列键之间的距离
MCU_EDGE = 1.5              # XIAO 外侧到板边

# 按键内部元件相对轴中心的位置（轴的局部坐标，y 朝上，MX 引脚朝上）
SOCKET_OFFSET = (-0.635, 3.81)   # 热插拔座中心（背面），孔正对 MX 两个引脚
DIODE_OFFSET = (0.0, -6.2)       # 二极管（背面），在轴中心孔下方

COLS = ["outer", "pinky", "ring", "middle", "index", "inner"]
ROWS = ["top", "home", "bottom"]
THUMB_COL = {"tuck": 3, "home": 4, "reach": 5}


def rot(v, deg):
    a = math.radians(deg)
    return (v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a))


def local(p, dx, dy):
    ox, oy = rot((dx, dy), p["r"])
    return (p["x"] + ox, p["y"] + oy)


def rect_at(p, w, h, dx=0.0, dy=0.0):
    r = box(-w / 2, -h / 2, w / 2, h / 2)
    r = affinity.translate(r, dx, dy)
    r = affinity.rotate(r, p["r"], origin=(0, 0))
    return affinity.translate(r, p["x"], p["y"])


def left_half():
    keys = []
    for name, p in PTS.items():
        if name.startswith("mirror_"):
            continue
        zone, col, row = name.split("_")
        if zone == "matrix":
            c, r = COLS.index(col), ROWS.index(row)
        elif zone == "thumb":
            c, r = THUMB_COL[col], 3
        else:
            continue
        keys.append(dict(name=name, x=p["x"], y=p["y"], r=p["r"], col=c, row=r))

    ref = PTS["matrix_inner_top"]
    top_edge = 0.5 * U + KEY_MARGIN                       # 键区上沿（局部 y）
    xiao_cx = 0.5 * U + MCU_GAP + XIAO_W / 2              # 局部 x
    xiao_cy = top_edge + XIAO_OVERHANG - XIAO_L / 2       # 局部 y
    col_right = xiao_cx + XIAO_W / 2 + MCU_EDGE           # 主控这一列的外沿（局部 x）
    col_bottom = -40.0                                    # 主控列向下延伸到拇指区

    xiao = dict(x=local(ref, xiao_cx, xiao_cy)[0], y=local(ref, xiao_cx, xiao_cy)[1], r=ref["r"])
    # 电源开关：贴着内侧板边，拨杆朝外；电池座在 XIAO 下方
    sw_local = (col_right - 3.9,   # 由 verify 实测：固定焊盘离板边 ≥0.4mm，拨杆仍伸出板边约 0.8mm
                 xiao_cy - XIAO_L / 2 - 5.0)
    swp = local(ref, *sw_local)
    # 立创原封装（EasyEDA）的原点在焊盘行之外：开关原点比信号脚行低 1.494mm，电池座低 2.825mm
    # （由 circuit.json 实测焊盘反推，左右四处一致，误差 < 0.001mm）。这里换算成原点位置，CPL 用的就是它。
    sw_r = ref["r"] + 90
    o = rot((0.0, -1.494), sw_r)
    power_switch = dict(x=swp[0] + o[0], y=swp[1] + o[1], r=sw_r)
    jp = local(ref, xiao_cx - 2.0, xiao_cy - XIAO_L / 2 - 9.0)
    o = rot((0.0, -2.825), ref["r"])
    battery = dict(x=jp[0] + o[0], y=jp[1] + o[1], r=ref["r"])

    # 外形：键位方块 + 主控列，再做闭运算/倒圆（同外壳算法）
    blobs = [rect_at(k, U + 2 * KEY_MARGIN, U + 2 * KEY_MARGIN) for k in keys]
    mcu_col = box(0.5 * U, col_bottom, col_right, top_edge)
    mcu_col = affinity.translate(affinity.rotate(mcu_col, ref["r"], origin=(0, 0)), ref["x"], ref["y"])
    thumbs = [k for k in keys if k["row"] == 3]
    bridge = unary_union([mcu_col] + [rect_at(k, U, U) for k in thumbs]).convex_hull
    shape = unary_union(blobs + [mcu_col, bridge])
    shape = shape.buffer(CLOSE_R).buffer(-CLOSE_R).buffer(-ROUND_R).buffer(ROUND_R)
    # 主控列保持直角（倒圆会切掉 XIAO 角上的焊盘），上沿笔直，USB 才能伸出去
    shape = unary_union([shape, mcu_col]).simplify(0.05)

    return dict(keys=keys, xiao=xiao, power_switch=power_switch, battery=battery, outline=shape)


def mounting_holes(half, n=5, post_d=4.4, clearance=0.4):
    """在不碰到轴、热插拔座、二极管的地方找立柱孔位，尽量分散。"""
    obstacles = []
    for k in half["keys"]:
        obstacles.append(rect_at(k, 14.6, 16.6))                                   # 轴体 + 卡扣
        # 热插拔座：tscircuit 用禁布框的外接矩形判断冲突，这里也按外接矩形避让
        obstacles.append(rect_at(k, 16.6, 6.6, *SOCKET_OFFSET).envelope)
        obstacles.append(rect_at(k, 5.6, 2.4, *DIODE_OFFSET))                      # 二极管
    # 其余元件：用真实禁布范围（背面元件 x 已镜像）的外接矩形，与 tscircuit 的判断方式一致
    x = half["xiao"]          # 立创封装禁布框 x -10.65..9.71, y -10.21..12.72 → 镜像后 x -9.71..10.65
    obstacles.append(rect_at(x, 20.36 + 1, 22.93 + 1, 0.47, 1.255).envelope)
    sw = half["power_switch"]  # 焊盘 x ±4.2、y -2.26..2.26，本体/拨杆到 y -3.56
    obstacles.append(rect_at(sw, 9.4 + 1, 6.6 + 1, 0.0, -0.65).envelope)
    bt = half["battery"]       # 焊盘 x ±4.1、y ±4.73
    obstacles.append(rect_at(bt, 8.7 + 1, 9.95 + 1).envelope)
    blocked = unary_union(obstacles)
    r = post_d / 2 + clearance
    free = half["outline"].buffer(-(r + 1.0)).difference(blocked.buffer(r))
    minx, miny, maxx, maxy = free.bounds
    cands = []
    step = 0.5
    y = miny
    while y <= maxy:
        xx = minx
        while xx <= maxx:
            if free.contains(Point(xx, y)):
                cands.append((xx, y))
            xx += step
        y += step
    # 最远点采样：从离外形中心最远的点开始，依次挑离已选点最远的
    cx, cy = half["outline"].centroid.x, half["outline"].centroid.y
    chosen = [max(cands, key=lambda c: math.dist(c, (cx, cy)))]
    while len(chosen) < n:
        chosen.append(max(cands, key=lambda c: min(math.dist(c, s) for s in chosen)))
    return [dict(x=c[0], y=c[1]) for c in chosen]


def mirror_half(left, axis):
    def mp(d, drot=None):
        out = dict(d)
        out["x"] = 2 * axis - d["x"]
        out["r"] = -d["r"] if drot is None else drot(d["r"])
        return out

    right = dict(
        keys=[mp(k) for k in left["keys"]],
        xiao=mp(left["xiao"]),
        # 开关拨杆朝内侧（右半为 -x）：镜像后角度 = -(左半角度)
        power_switch=mp(left["power_switch"]),
        battery=mp(left["battery"]),
        outline=affinity.scale(left["outline"], xfact=-1, yfact=1, origin=(axis, 0)),
    )
    right["holes"] = [dict(x=2 * axis - h["x"], y=h["y"]) for h in left["holes"]]
    return right


def recenter(half):
    minx, miny, maxx, maxy = half["outline"].bounds
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2

    def sh(d):
        return {**d, "x": round(d["x"] - cx, 4), "y": round(d["y"] - cy, 4), "r": round(d["r"], 4)}

    pts = [(round(x - cx, 4), round(y - cy, 4)) for x, y in list(half["outline"].exterior.coords)[:-1]]
    return dict(
        keys=[sh(k) for k in half["keys"]],
        xiao=sh(half["xiao"]), power_switch=sh(half["power_switch"]), battery=sh(half["battery"]),
        holes=[{"x": round(h["x"] - cx, 4), "y": round(h["y"] - cy, 4)} for h in half["holes"]],
        outline=[{"x": x, "y": y} for x, y in pts],
        size=dict(w=round(maxx - minx, 2), h=round(maxy - miny, 2)),
        offset=dict(x=round(cx, 4), y=round(cy, 4)),
    )


def main():
    left = left_half()
    left["holes"] = mounting_holes(left)
    axis = (PTS["matrix_outer_bottom"]["x"] + PTS["mirror_matrix_outer_bottom"]["x"]) / 2
    right = mirror_half(left, axis)
    data = dict(
        socketOffset=dict(x=SOCKET_OFFSET[0], y=SOCKET_OFFSET[1]),
        diodeOffset=dict(x=DIODE_OFFSET[0], y=DIODE_OFFSET[1]),
        left=recenter(left), right=recenter(right),
    )
    OUT_JSON.write_text(json.dumps(data, indent=1))
    OUT.write_text("// 由 gen_layout.py 生成，不要手改\nexport const layout = " + json.dumps(data, indent=1) + " as const\n")
    for side in ("left", "right"):
        d = data[side]
        print(f"{side}: {d['size']['w']} x {d['size']['h']} mm, {len(d['keys'])} keys, "
              f"{len(d['outline'])} outline pts, holes {[(h['x'], h['y']) for h in d['holes']]}")


if __name__ == "__main__":
    main()

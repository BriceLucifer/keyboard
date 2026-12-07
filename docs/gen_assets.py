"""生成文档站（Hugo）用到的素材，并做检查。

  键位图   assets/gen/keymaps/{zh,en}/{BASE,NAV,SYM,NUM,SYS,ADJ}.svg  （来自 firmware/keymap.yaml，和固件一致）
  拇指卡片 assets/gen/keymaps/{zh,en}/thumbs.html
  图片     static/img/*.webp          （PCB 俯视图、外壳渲染图；去掉渲染图里烧进去的中文标题）
  3D 模型  static/models/*.glb        （PCB 由 tscircuit 从验证过的 circuit.json 导出；
                                       外壳用 case/output/nexus 的 STL；轴和键帽是示意模型）

检查：每个键帽标签都有英文；外壳和 PCB 的轮廓对得上（IoU ≥ 0.95）；每半边 21 个轴孔都对上布局坐标。
用法（项目根目录）：.venv/bin/python docs/gen_assets.py   然后 hugo -s docs（或 hugo server -s docs 预览）
"""
import html
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import trimesh
import yaml
from PIL import Image, ImageChops
from shapely import affinity
from shapely.geometry import Polygon
from shapely.ops import unary_union
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
FW = ROOT / "firmware"
KM = yaml.safe_load((FW / "keymap.yaml").read_text())
POS = json.loads((FW / "nexus42-info.json").read_text())["layouts"]["LAYOUT"]["layout"]
LAYOUT = json.loads((ROOT / "pcb/layout.generated.json").read_text())
GEN = DOCS / "assets/gen"
IMG = DOCS / "static/img"
MODELS = DOCS / "static/models"
U = 60
CJK = re.compile(r"[⺀-鿿　-〿＀-￯]")
MISSING = set()
OK = True


def chk(ok, msg):
    global OK
    OK &= bool(ok)
    print(("PASS " if ok else "FAIL ") + msg)


def esc(s):
    return html.escape(str(s))


# ======================= 键位图 =======================
LAYER = {"BASE": ("基础层", "Base", "--ink"), "NAV": ("导航层", "Navigation", "--nav"), "SYM": ("符号层", "Symbols", "--sym"),
         "NUM": ("数字层", "Numbers", "--num"), "SYS": ("系统层", "System", "--sys"), "ADJ": ("设置层", "Settings", "--adj")}
SHORT = {"NAV": ("导航", "NAV"), "SYM": ("符号", "SYM"), "NUM": ("数字", "NUM")}
HOLD_LAYER = {"NAV", "SYM", "NUM"}
NICE = {"BT CLR": "清除配对", "OUT TOG": "有线/无线", "OUT USB": "只用 USB", "OUT BLE": "只用蓝牙",
        "&studio_unlock": "Studio 解锁", "&bootloader": "刷机", "&sys_reset": "重启",
        "&caps_word": "连续大写", "C_VOL_UP": "音量+", "C_VOL_DN": "音量−", "C_MUTE": "静音",
        "C_BRI_UP": "亮度+", "C_BRI_DN": "亮度−", "C_PP": "⏯", "C_NEXT": "⏭", "C_PREV": "⏮",
        "VOL UP": "音量+", "VOL DN": "音量−", "MUTE": "静音", "BRI UP": "亮度+", "BRI DN": "亮度−",
        "PP": "⏯", "NEXT": "⏭", "PREV": "⏮", "⏎ 回车": "⏎", "⇥ Tab": "⇥", "⇪ Caps": "⇪ Caps"}
EN_KEY = {
    "空格": "Space", "输入法": "Input\nsource", "撤销": "Undo", "剪切": "Cut", "复制": "Copy", "粘贴": "Paste",
    "重做": "Redo", "关标签": "Close\ntab", "新标签": "New\ntab", "重开标签": "Reopen\ntab", "←标签": "←Tab",
    "标签→": "Tab→", "⌥← 词": "←\nword", "词 ⌥→": "word\n→", "行首": "Line\nstart", "行尾": "Line\nend",
    "文首": "Doc\ntop", "文末": "Doc\nend", "上翻页": "PgUp", "下翻页": "PgDn", "删词": "Del\nword",
    "后退": "Back", "前进": "Fwd", "查找": "Find",
    "截全屏": "Shot\nscreen", "截图区域": "Shot\narea", "截图面板": "Shot\npanel", "表情": "Emoji", "锁屏": "Lock",
    "强制退出": "Force\nquit", "隐藏文件": "Hidden\nfiles", "调度中心": "Mission\nControl", "应用窗口": "App\nwindows",
    "←桌面": "←Desk", "桌面→": "Desk→", "显示桌面": "Show\ndesktop",
    "左半屏": "Left\nhalf", "右半屏": "Right\nhalf", "上半屏": "Top\nhalf", "下半屏": "Bottom\nhalf",
    "最大化": "Max", "居中": "Center", "还原": "Restore", "←屏幕": "Prev\ndisplay", "屏幕→": "Next\ndisplay",
    "清除配对": "Clear\npairing", "有线/无线": "USB/BT", "只用 USB": "USB\nonly", "只用蓝牙": "BT\nonly",
    "Studio 解锁": "Studio\nunlock", "刷机": "Flash", "重启": "Reset", "连续大写": "Caps\nWord",
    "音量+": "Vol+", "音量−": "Vol−", "静音": "Mute", "亮度+": "Bri+", "亮度−": "Bri−",
}


def label(zh, lang):
    if lang == "zh" or not CJK.search(zh):
        return zh
    m = re.fullmatch(r"设备 (\d)", zh)
    if m:
        return f"BT {m.group(1)}"
    if zh not in EN_KEY:
        MISSING.add(zh)
        return zh
    return EN_KEY[zh]


def norm(k):
    if isinstance(k, str):
        if k in HOLD_LAYER:
            return None, k, "layer"
        return NICE.get(k, k), None, None
    t = k.get("t")
    t = NICE.get(t, t) if t else None
    h = k.get("h")
    if t == "BT" and h is not None:
        t, h = f"设备 {int(h) + 1}", None
    return t, h, k.get("type")


def text_size(s, base, avail, lo=10.5):
    em = sum(1.0 if ord(c) > 0x2E80 else 0.62 for c in s) or 1
    return max(lo, min(base, avail / em))


def svg_text(cx, cy, s, base, avail, cls, style=""):
    lines = s.split("\n")
    if len(lines) == 1:
        return f'<text class="{cls}" {style} x="{cx}" y="{cy}" font-size="{text_size(s, base, avail):.1f}">{esc(s)}</text>'
    fs = min(text_size(ln, 13, avail, lo=9) for ln in lines)
    lh = fs * 1.12
    y0 = cy - lh * (len(lines) - 1) / 2
    spans = "".join(f'<tspan x="{cx}" y="{y0 + i * lh:.1f}">{esc(ln)}</tspan>' for i, ln in enumerate(lines))
    return f'<text class="{cls}" {style} font-size="{fs:.1f}">{spans}</text>'


def keyboard_svg(layer, lang):
    keys = KM["layers"][layer]
    zh, en, color = LAYER[layer]
    hold_word = "按住" if lang == "zh" else "Hold"
    xs, ys = [p["x"] for p in POS], [p["y"] for p in POS]
    pad = 0.35
    vb = (f"{(min(xs) - pad) * U:.0f} {(min(ys) - pad) * U:.0f} "
          f"{(max(xs) - min(xs) + 1 + 2 * pad) * U:.0f} {(max(ys) - min(ys) + 1 + 2 * pad + 0.3) * U:.0f}")
    out = [f'<svg class="kb" viewBox="{vb}" role="img" aria-label="{esc(zh if lang == "zh" else en)}">']
    for p, k in zip(POS, keys):
        tap, hold, typ = norm(k)
        x, y = p["x"] * U, p["y"] * U
        cx, cy = x + U / 2, y + U / 2
        rot = f' transform="rotate({p["r"]:.2f} {p["rx"] * U:.1f} {p["ry"] * U:.1f})"' if p["r"] else ""
        cls = "key" + (" trans" if typ == "trans" else "") + (" held" if typ == "held" else "")
        g = [f'<g class="{cls}"{rot} style="--c:var({color})">',
             f'<rect class="side" x="{x + 2}" y="{y + 2}" width="{U - 4}" height="{U - 4}" rx="9"/>',
             f'<rect class="top" x="{x + 6}" y="{y + 4}" width="{U - 12}" height="{U - 14}" rx="7"/>']
        if typ == "held":
            g.append(svg_text(cx, cy - 2, hold_word, 12, U - 16, "tl hl"))
        elif typ == "layer":
            st = f'style="fill:var({LAYER[hold][2]})"'
            g.append(svg_text(cx, cy - 5, SHORT[hold][lang == "en"], 15, U - 16, "tl", st))
            g.append(svg_text(cx, cy + 15, hold_word, 11.5, U - 18, "hd"))
        elif typ != "trans" and tap:
            ty = cy - (5 if hold else 2)
            base = 19 if len(tap) <= 2 else 15
            g.append(svg_text(cx, ty, label(tap, lang), base, U - 16, "tl"))
            if hold:
                lay = hold if hold in HOLD_LAYER else None
                lab = SHORT[lay][lang == "en"] if lay else hold
                st = f'style="fill:var({LAYER[lay][2]})"' if lay else ""
                g.append(svg_text(cx, cy + 15, lab, 11.5, U - 18, "hd", st))
        g.append("</g>")
        out.append("".join(g))
    for c in KM.get("combos", []):
        if layer not in c.get("l", [layer]):
            continue
        a, b = (POS[j] for j in c["p"])
        mx, my = (a["rx"] + b["rx"]) / 2 * U, (a["ry"] + b["ry"]) / 2 * U
        lab = label(NICE.get(c["k"], c["k"]), lang).replace("\n", " ")
        my += U * (0.62 if c["p"] == [38, 39] else 0.47)
        w = max(34, sum(13 if ord(ch) > 0x2E80 else 7.5 for ch in lab) + 16)
        out.append(f'<g class="combo"><rect x="{mx - w / 2}" y="{my - 11}" width="{w}" height="22" rx="11"/>'
                   f'<text x="{mx}" y="{my + 1}" font-size="11.5">{esc(lab)}</text></g>')
    out.append("</svg>")
    return "".join(out)


BIG = {"⏎": ("⏎ 回车", "⏎ Enter"), "⌫": ("⌫ 退格", "⌫ Backspace"), "⌘": ("⌘ Cmd", "⌘ Cmd"),
       "⇥": ("⇥ Tab", "⇥ Tab"), "空格": ("空格", "Space")}
HOLD_DESC = {"⌃": ("⌃ Control", "⌃ Control"), "⌥": ("⌥ Option", "⌥ Option"), "NAV": ("导航层", "Navigation layer"),
             "SYM": ("符号层", "Symbols layer"), "NUM": ("数字层", "Numbers layer")}
WHERE = [("左手 · 最外", "Left · outer"), ("左手 · 中间", "Left · middle"), ("左手 · 最里", "Left · inner"),
         ("右手 · 最里", "Right · inner"), ("右手 · 中间", "Right · middle"), ("右手 · 最外", "Right · outer")]


def thumbs_html(lang):
    i_ = lang == "en"
    cards = []
    for i, (k, w) in enumerate(zip(KM["layers"]["BASE"][36:], WHERE)):
        tap, hold, typ = norm(k)
        lay = hold if hold in HOLD_LAYER else None
        color = LAYER[lay][2] if lay else "--mod"
        hold_txt = HOLD_DESC.get(hold, (hold, hold))[i_] if hold else ("⌘（配合字母）", "⌘ (with a letter)")[i_]
        tap_txt = BIG.get(tap, (tap, label(tap or "", "en")))[i_] if tap else ("不出字", "Types nothing")[i_]
        big = HOLD_DESC[hold][i_].replace(" layer", "") if typ == "layer" else tap_txt
        cards.append(f'<div class="tc{" lay" if lay else ""}" style="--c:var({color})">'
                     f'<div class="where">{esc(w[i_])}</div><div class="big">{esc(big)}</div>'
                     f'<div class="line"><i class="tap">{("轻按", "Tap")[i_]}</i><span>{esc(tap_txt)}</span></div>'
                     f'<div class="line"><i class="hold">{("按住", "Hold")[i_]}</i><span>{esc(hold_txt)}</span></div></div>')
        if i == 2:
            cards.append('<div class="mid" aria-hidden="true"></div>')
    return f'<div class="thumbs">{"".join(cards)}</div>'


def gen_keymaps():
    for lang in ("zh", "en"):
        d = GEN / "keymaps" / lang
        d.mkdir(parents=True, exist_ok=True)
        for layer in LAYER:
            (d / f"{layer}.svg").write_text(keyboard_svg(layer, lang))
        (d / "thumbs.html").write_text(thumbs_html(lang))
    n_keys = sum(len(re.findall(r'<g class="key', (GEN / f"keymaps/{l}/{L}.svg").read_text())) for l in ("zh", "en") for L in LAYER)
    chk(n_keys == 2 * 6 * 42, f"键位图：2 种语言 × 6 层 × 42 键 = {n_keys}")
    en_text = " ".join(re.sub(r"<[^>]+>", " ", (GEN / f"keymaps/en/{L}.svg").read_text()) for L in LAYER)
    en_text += re.sub(r"<[^>]+>", " ", (GEN / "keymaps/en/thumbs.html").read_text())
    chk(not MISSING and not CJK.search(en_text), "英文键位图里没有中文" + (f"，缺翻译：{sorted(MISSING)}" if MISSING else ""))


# ======================= 图片 =======================
def webp(src, dst, strip_title=False, max_w=1200):
    im = Image.open(src).convert("RGB")
    if strip_title:   # matplotlib 渲染图：去掉顶部标题，再裁掉四周空白
        im = im.crop((0, 70, im.width, im.height))
        box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
        pad = 28
        im = im.crop((max(box[0] - pad, 0), max(box[1] - pad, 0), min(box[2] + pad, im.width), min(box[3] + pad, im.height)))
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    im.save(dst, "WEBP", quality=86)


def gen_images():
    IMG.mkdir(parents=True, exist_ok=True)
    webp(ROOT / "pcb/dist/index/pcb.png", IMG / "pcb-left.webp")
    webp(ROOT / "pcb/dist/right/pcb.png", IMG / "pcb-right.webp")
    for n in ("exploded_left", "under_left", "bottom_top_left"):
        webp(ROOT / f"case/output/nexus/render_{n}.png", IMG / f"case-{n.replace('_left', '').replace('_', '-')}.webp", strip_title=True)
    chk(len(list(IMG.glob("*.webp"))) >= 5, f"图片 {len(list(IMG.glob('*.webp')))} 张")


# ======================= 3D 模型 =======================
# 外壳坐标（case/nexus_case.py）：x, y = 布局坐标（俯视），z 向上；PCB 背面 z = 7.0，正面 8.6，定位板顶面 13.6
PCB_MID, PLATE_TOP = 7.8, 13.6
# glTF：Y 向上。外壳 (x, y, z) → (x, z, -y)：默认相机在 +Z 一侧，看到的就是坐在键盘前的视角
TO_GLTF = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], float)
# tscircuit 导出的 PCB：板子中心在原点、Y 向上；实测它的 (X, Z) = 外壳的 (-x, y)，即绕 Y 转 180° 后和外壳一致
PCB_TO_GLTF = trimesh.transformations.rotation_matrix(np.pi, [0, 1, 0])
PCB_TO_GLTF[1, 3] = PCB_MID

COLORS = {"top": (154, 172, 196), "bottom": (88, 98, 112), "switch": (40, 44, 52), "stem": (60, 120, 230),
          "cap": (236, 234, 228), "cap_mod": (190, 195, 204), "NAV": (98, 140, 235), "SYM": (40, 175, 125),
          "NUM": (150, 115, 230), "ESC": (232, 118, 58)}


def mat(rgb, rough=0.65):
    """glTF 的 baseColorFactor 是线性值：先把 sRGB 颜色换算过去，否则整体发白。"""
    lin = [round(255 * (((c / 255) / 12.92) if c / 255 <= 0.04045 else (((c / 255) + 0.055) / 1.055) ** 2.4)) for c in rgb]
    return TextureVisuals(material=PBRMaterial(baseColorFactor=[*lin, 255], metallicFactor=0.0, roughnessFactor=rough))


def frustum(bw, tw, h):
    """底边 bw、顶边 tw 的方台（键帽）。"""
    b, t = bw / 2, tw / 2
    v = np.array([[-b, -b, 0], [b, -b, 0], [b, b, 0], [-b, b, 0], [-t, -t, h], [t, -t, h], [t, t, h], [-t, t, h]], float)
    f = [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
         [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]]
    return trimesh.Trimesh(v, f, process=True)


def footprint(xy, faces):
    return unary_union([Polygon(xy[f]).buffer(0) for f in faces if Polygon(xy[f]).area > 1e-9])


def export_pcb(side):
    src = ROOT / f"pcb/dist/{'index' if side == 'left' else 'right'}/circuit.json"
    dst = MODELS / f"pcb-{side}.glb"
    env = {"PATH": f"{ROOT / 'pcb/node_modules/.bin'}:/usr/bin:/bin:/opt/homebrew/bin"}
    subprocess.run(["npx", "tsci", "export", str(src), "-f", "glb", "-o", str(dst)], cwd=ROOT / "pcb",
                   check=True, capture_output=True, env=env)
    native = trimesh.load(dst)
    # 单独展示时元件面（背面）朝上：绕左右方向的轴翻转 180°
    flip = trimesh.Scene()
    R = trimesh.transformations.rotation_matrix(np.pi, [1, 0, 0])
    for node in native.graph.nodes_geometry:
        T, g = native.graph[node]
        flip.add_geometry(native.geometry[g], node_name=node, geom_name=g, transform=R @ T)
    flip.export(dst)
    return native


def key_role(side, name):
    if side == "left" and name == "thumb_reach_cluster":
        return "NAV"
    if side == "right" and name == "thumb_reach_cluster":
        return "SYM"
    if side == "right" and name == "thumb_home_cluster":
        return "NUM"
    if side == "left" and name == "matrix_outer_top":
        return "ESC"
    if name.startswith("thumb_") or name.startswith("matrix_outer"):
        return "cap_mod"
    return "cap"


def build_half(side, pcb_scene, exploded=False):
    """一半键盘：底板 + PCB + 上壳 + 轴 + 键帽。exploded=True 时各层沿竖直方向拉开。"""
    dz = {"bottom": -24, "pcb": 0, "top": 22, "switch": 36, "cap": 52} if exploded else dict.fromkeys(("bottom", "pcb", "top", "switch", "cap"), 0)
    sc = trimesh.Scene()

    def add(mesh, name, color, z=0.0, T=None):
        mesh = mesh.copy()
        mesh.visual = mat(color)
        M = TO_GLTF @ trimesh.transformations.translation_matrix([0, 0, z])
        if T is not None:
            M = M @ T
        sc.add_geometry(mesh, node_name=name, geom_name=name, transform=M)

    add(trimesh.load(ROOT / f"case/output/nexus/bottom_{side}.stl"), "bottom", COLORS["bottom"], dz["bottom"])
    add(trimesh.load(ROOT / f"case/output/nexus/top_{side}.stl"), "top_shell", COLORS["top"], dz["top"])
    lift = trimesh.transformations.translation_matrix([0, dz["pcb"], 0])
    for node in pcb_scene.graph.nodes_geometry:
        T, gname = pcb_scene.graph[node]
        sc.add_geometry(pcb_scene.geometry[gname], node_name=f"pcb_{node}", geom_name=f"pcb_{gname}",
                        transform=lift @ PCB_TO_GLTF @ T)
    housing = trimesh.creation.box([14.0, 14.0, 11.0])          # MX 外壳（定位板上 6、下 5）
    stem = trimesh.creation.box([4.0, 4.0, 3.6])
    cap = frustum(18.0, 13.0, 7.8)
    for k in LAYOUT[side]["keys"]:
        R = trimesh.transformations.rotation_matrix(np.radians(k["r"]), [0, 0, 1])
        Tk = trimesh.transformations.translation_matrix([k["x"], k["y"], 0]) @ R
        add(housing, f"sw_{k['name']}", COLORS["switch"], dz["switch"],
            Tk @ trimesh.transformations.translation_matrix([0, 0, PLATE_TOP + 0.5]))
        add(stem, f"stem_{k['name']}", COLORS["stem"], dz["switch"],
            Tk @ trimesh.transformations.translation_matrix([0, 0, PLATE_TOP + 6.0 + 1.8]))
        add(cap, f"cap_{k['name']}", COLORS[key_role(side, k["name"])], dz["cap"],
            Tk @ trimesh.transformations.translation_matrix([0, 0, PLATE_TOP + 7.2]))
    return sc


def check_alignment(side, pcb_scene):
    """外壳底板轮廓 vs PCB 板框（转到外壳坐标后外扩 2.7mm 壳壁）；21 个轴孔 vs 布局坐标。"""
    node = [n for n in pcb_scene.graph.nodes_geometry if pcb_scene.graph[n][1] == "MeshWithTextures0"][0]
    T, g = pcb_scene.graph[node][0], pcb_scene.geometry["MeshWithTextures0"]
    v = trimesh.transform_points(g.vertices, T)
    board = footprint(np.c_[-v[:, 0], v[:, 2]], g.faces)            # tscircuit (X, Z) → 外壳 (-X, Z)
    bot = trimesh.load(ROOT / f"case/output/nexus/bottom_{side}.stl")
    case = footprint(bot.vertices[:, :2], bot.faces[bot.face_normals[:, 2] < -0.9])
    bb = board.buffer(2.7, join_style=1)
    iou = bb.intersection(case).area / bb.union(case).area
    chk(iou > 0.95, f"[{side}] 3D 模型里外壳和 PCB 对齐：轮廓 IoU = {iou:.3f}")
    top = trimesh.load(ROOT / f"case/output/nexus/top_{side}.stl")
    sel = (top.face_normals[:, 2] > 0.9) & (np.abs(top.triangles_center[:, 2] - PLATE_TOP) < 0.01)
    fp = footprint(top.vertices[:, :2], top.faces[sel])
    holes = [Polygon(i) for g_ in getattr(fp, "geoms", [fp]) for i in g_.interiors if Polygon(i).area > 150]
    ks = LAYOUT[side]["keys"]
    dist = [min(np.hypot(k["x"] - h.centroid.x, k["y"] - h.centroid.y) for h in holes) for k in ks] if holes else [99]
    chk(len(holes) == 21 and max(dist) < 0.05, f"[{side}] 定位板 {len(holes)} 个轴孔，键帽中心偏差 ≤ {max(dist):.3f}mm")
    # 键帽转角 = 轴孔方向（模 90°）：确认布局里的 r 是逆时针为正，和 3D 里的旋转方向一致
    worst = 0.0
    for k in ks:
        h = min(holes, key=lambda h_: np.hypot(k["x"] - h_.centroid.x, k["y"] - h_.centroid.y))
        c = np.array(h.minimum_rotated_rectangle.exterior.coords)
        ang = np.degrees(np.arctan2(c[1, 1] - c[0, 1], c[1, 0] - c[0, 0]))
        worst = max(worst, abs(((ang - k["r"]) + 45) % 90 - 45))
    chk(worst < 0.5, f"[{side}] 键帽转角和轴孔方向一致（最大偏差 {worst:.2f}°）")


def gen_models():
    MODELS.mkdir(parents=True, exist_ok=True)
    halves = {}
    for side in ("left", "right"):
        pcb = export_pcb(side)
        check_alignment(side, pcb)
        halves[side] = build_half(side, pcb)
        halves[side].export(MODELS / f"kb-{side}.glb")
        if side == "left":
            build_half(side, pcb, exploded=True).export(MODELS / "kb-left-exploded.glb")
    pair = trimesh.Scene()
    for side, dx in (("left", -82.0), ("right", 82.0)):
        sh = trimesh.transformations.translation_matrix([dx, 0, 0])
        h = halves[side]
        for node in h.graph.nodes_geometry:
            T, g = h.graph[node]
            pair.add_geometry(h.geometry[g], node_name=f"{side}_{node}", geom_name=f"{side}_{g}", transform=sh @ T)
    pair.export(MODELS / "kb-pair.glb")
    for f in sorted(MODELS.glob("*.glb")):
        s = trimesh.load(f)
        chk(len(s.geometry) > 20, f"{f.name}: {f.stat().st_size / 1e6:.1f} MB, {len(s.geometry)} 个零件, "
                                  f"尺寸 {np.round(s.extents).astype(int).tolist()} mm")


if __name__ == "__main__":
    gen_keymaps()
    gen_images()
    gen_models()
    print("\n全部通过" if OK else "\n有失败项")
    raise SystemExit(0 if OK else 1)

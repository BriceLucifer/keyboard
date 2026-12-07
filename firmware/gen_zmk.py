"""生成 nexus42 的 ZMK 配置（v0.3，seeeduino_xiao_ble），并做代码检查。

输出 firmware/zmk-config/（结构同官方 unified-zmk-config-template，可直接推到 GitHub 用 Actions 编译）。

检查：
  1. 每层正好 42 个键；每个键码都在 ZMK v0.3 的 keys.h 里有定义
  2. 端到端：按 PCB（circuit.json 的实际连线）推出“键位表第 i 个位置 = 板子上哪颗物理按键”，
     并确认它和物理布局（ZMK Studio 显示用）第 i 个键是同一颗
用法（项目根目录）：.venv/bin/python firmware/gen_zmk.py
"""
import json
import math
import re
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "firmware/zmk-config"
SHIELD = OUT / "boards/shields/nexus42"
PTS = yaml.safe_load((ROOT / "ergogen/output/points/points.yaml").read_text())
LAYOUT = json.loads((ROOT / "pcb/layout.generated.json").read_text())
KEYS_H = ROOT / "vendor/ref/zmk/v03/app/include/dt-bindings/zmk/keys.h"
U = 19.0  # 1u = 19mm（与 PCB 键距一致）

COLS = ["outer", "pinky", "ring", "middle", "index", "inner"]
ROWS = ["top", "home", "bottom"]
COL_PINS = [0, 1, 2, 3, 4, 5]     # XIAO D0..D5 = COL0..COL5（外侧 → 内侧），与 PCB 一致
ROW_PINS = [7, 8, 9, 10]          # XIAO D7..D10 = ROW0..ROW3


def physical_order():
    """键位表顺序：每行 左外→左内、右内→右外；最后拇指 左(tuck,home,reach) 右(reach,home,tuck)。"""
    order = []
    for r in ROWS:
        order += [f"matrix_{c}_{r}" for c in COLS]
        order += [f"mirror_matrix_{c}_{r}" for c in reversed(COLS)]
    order += [f"thumb_{c}_cluster" for c in ("tuck", "home", "reach")]
    order += [f"mirror_thumb_{c}_cluster" for c in ("reach", "home", "tuck")]
    return order


ORDER = physical_order()
assert len(ORDER) == 42 and len(set(ORDER)) == 42

# ---------------- 键位表（Mac + Vim + Rime，极客版）----------------
# 按这台 Mac 的实际设置定的（2026-12 读取）：
#   按键重复 KeyRepeat=1（15ms）、InitialKeyRepeat=10（150ms）→ 重复全交给 Mac，固件不做连发
#   Rime（鼠须管 + 雾凇）：Caps_Lock 切中英（default.custom.yaml），单按左 Shift 也切中英
#     → ⇪ 和左 ⇧ 必须是普通键（不能做双功能，否则 Mac 收不到一次完整的单独按下/松开）
#   Rime 选字用数字 1–9、翻页 - =、以词定字 [ ] → 数字层/符号层要能在打完拼音后立刻按出来
#   Neovim / Zed(vim_mode) 的 Leader 是空格 → 空格连按 Leader 序列时不能误切层
#   没装 Raycast/Karabiner/Hammerspoon → 不需要 Hyper 键，Esc 做成普通键（Vim 里零延迟）
_ = "&trans"
L = dict(BASE=0, NAV=1, SYM=2, NUM=3, SYS=4, ADJ=5)
T = [_] * 6                          # 一行 6 个透明键
TH = [_] * 6                         # 拇指 6 个透明键

# 拇指双功能键的判定参数（ZMK v0.3 hold-tap；行为名 ≤ 8 个字符）
#   flavor  tap-preferred：只有按住超过 tapping-term 才算“按住”（连打、Leader 序列最安全）
#           balanced：按住期间另一个键“按下并松开”才算按住；手指滚动（本键先松开）仍算轻按
#   idle    require-prior-idle-ms：前 idle 毫秒内按过普通键（修饰键不算）→ 直接当轻按，零延迟
#   quick   quick-tap-ms：轻按后 quick 毫秒内再按住 → 轻按键保持按下，Mac 自己连发（15ms 一次）
#   retro   retro-tap：单独按得太久（超过 tapping-term）又没按别的键 → 松开时仍补一次轻按
HOLD_TAPS = {
    # 空格|NAV：打字时空格在两个词之间，前面刚按过字母 → idle 直接出空格；Leader 序列也不会误切层
    "lt_spc": dict(hold="&mo", flavor="tap-preferred", term=200, idle=150, quick=175, retro=True),
    # 回车|SYM：写代码 foo( 要在刚打完字时立刻进层
    #   → 不能加 idle；用 balanced，手指滚动不会误触，按住+点一下符号就算进层（不用等 200ms）
    "lt_ent": dict(hold="&mo", flavor="balanced", term=200, idle=None, quick=175, retro=False),
    # Tab|⌃：Tab 常紧跟在回车后（缩进）→ idle 直接出 Tab；⌃C/⌃D 是按住拇指 + 点字母
    "mt_tab": dict(hold="&kp", flavor="balanced", term=200, idle=125, quick=175, retro=False),
    # Tab|⌥：⌘Tab 时 ⌘ 是修饰键，不触发 idle；不加 idle，⌥ 组合键随时可用
    "mt_alt": dict(hold="&kp", flavor="balanced", term=200, idle=None, quick=175, retro=False),
}
KEYMAP = {
    "BASE": [
        "&kp ESC", "&kp Q", "&kp W", "&kp E", "&kp R", "&kp T",
        "&kp Y", "&kp U", "&kp I", "&kp O", "&kp P", "&kp BSPC",
        "&kp CAPS", "&kp A", "&kp S", "&kp D", "&kp F", "&kp G",
        "&kp H", "&kp J", "&kp K", "&kp L", "&kp SEMI", "&kp SQT",
        "&kp LSHFT", "&kp Z", "&kp X", "&kp C", "&kp V", "&kp B",
        "&kp N", "&kp M", "&kp COMMA", "&kp DOT", "&kp FSLH", "&kp RSHFT",
        "&mt_tab LCTRL TAB", "&kp LGUI", "&lt_spc NAV SPACE",
        "&lt_ent SYM RET", "&mo NUM", "&mt_alt LALT TAB",
    ],
    # 按住左拇指空格：右手 Vim 方向 + 跳转；左手修饰键 + 剪贴板 + 标签页
    "NAV": [
        "&kp LC(SPACE)", "&kp LG(W)", "&kp LG(LS(LBKT))", "&kp LG(LS(RBKT))", "&kp LG(T)", "&kp LG(LS(T))",
        "&kp LA(LEFT)", "&kp LG(LEFT)", "&kp LG(RIGHT)", "&kp LA(RIGHT)", "&kp PG_UP", "&kp DEL",
        _, "&kp LCTRL", "&kp LALT", "&kp LGUI", "&kp LSHFT", "&caps_word",
        "&kp LEFT", "&kp DOWN", "&kp UP", "&kp RIGHT", "&kp PG_DN", "&kp LA(BSPC)",
        _, "&kp LG(Z)", "&kp LG(X)", "&kp LG(C)", "&kp LG(V)", "&kp LG(LS(Z))",
        "&kp LG(UP)", "&kp LG(DOWN)", "&kp LG(LBKT)", "&kp LG(RBKT)", "&kp LG(F)", _,
    ] + TH,
    # 按住右拇指回车：编程符号
    "SYM": [
        "&kp GRAVE", "&kp EXCL", "&kp AT", "&kp HASH", "&kp DLLR", "&kp PRCNT",
        "&kp CARET", "&kp AMPS", "&kp STAR", "&kp LPAR", "&kp RPAR", "&kp BSPC",
        "&kp TILDE", "&kp MINUS", "&kp EQUAL", "&kp LBKT", "&kp RBKT", "&kp BSLH",
        "&kp LBRC", "&kp RBRC", "&kp LT", "&kp GT", "&kp COLON", "&kp DQT",
        _, "&kp UNDER", "&kp PLUS", "&kp PIPE", "&kp QMARK", _,
    ] + T + TH,
    # 按住右拇指退格：数字、F 键、媒体
    "NUM": [
        _, "&kp N1", "&kp N2", "&kp N3", "&kp N4", "&kp N5",
        "&kp N6", "&kp N7", "&kp N8", "&kp N9", "&kp N0", _,
        _, "&kp F1", "&kp F2", "&kp F3", "&kp F4", "&kp F5",
        "&kp F6", "&kp F7", "&kp F8", "&kp F9", "&kp F10", "&kp F11",
        _, "&kp C_PREV", "&kp C_PP", "&kp C_NEXT", _, _,
        "&kp C_VOL_DN", "&kp C_VOL_UP", "&kp C_MUTE", "&kp C_BRI_DN", "&kp C_BRI_UP", "&kp F12",
    ] + TH,
    # NAV + NUM：macOS 系统操作（左手）+ 窗口管理（右手，Rectangle 默认快捷键，Vim 方向）
    "SYS": [
        _, "&kp LG(SPACE)", "&kp LC(LG(SPACE))", "&kp LC(LG(Q))", "&kp LG(LA(ESC))", "&kp LG(LS(DOT))",
        "&kp LC(LA(U))", "&kp LC(LA(I))", "&kp LC(LA(RET))", "&kp LC(LA(C))", "&kp LC(LA(LG(LEFT)))", "&kp LC(LA(LG(RIGHT)))",
        _, "&kp LG(LS(N3))", "&kp LG(LS(N4))", "&kp LG(LS(N5))", "&kp LC(UP)", "&kp LC(DOWN)",
        "&kp LC(LA(LEFT))", "&kp LC(LA(DOWN))", "&kp LC(LA(UP))", "&kp LC(LA(RIGHT))", "&kp LC(LA(BSPC))", _,
        _, "&kp LC(LEFT)", "&kp LC(RIGHT)", "&kp LG(F3)", _, _,
        "&kp LC(LA(J))", "&kp LC(LA(K))", _, _, _, _,
    ] + TH,
    # NAV + SYM：蓝牙、有线/无线、Studio 解锁、刷机
    "ADJ": [
        "&bt BT_CLR", "&bt BT_SEL 0", "&bt BT_SEL 1", "&bt BT_SEL 2", "&bt BT_SEL 3", "&bt BT_SEL 4",
        "&out OUT_TOG", "&out OUT_USB", "&out OUT_BLE", _, "&studio_unlock", "&bootloader",
        _, _, _, _, _, _,
        _, _, _, _, _, "&sys_reset",
    ] + T + T + TH,
}
CONDITIONAL = [("tri_adj", ["NAV", "SYM"], "ADJ"), ("tri_sys", ["NAV", "NUM"], "SYS")]
# 组合键（40ms 内同时按）：(名字, 位置, 行为, 层, require-prior-idle-ms)
#   J+K = Esc：不加 idle，Vim 里打完字立刻 jk 也能退出；拼音和英文里 j、k 几乎不会挨着出现
#   空格+回车（两个最内侧拇指）= Caps Word：加 idle 150，打字中途两个拇指碰巧一起按也不会误开
COMBOS = [("combo_esc", [19, 20], "&kp ESC", ["BASE"], None),
          ("combo_capsword", [38, 39], "&caps_word", ["BASE"], 150)]
LEFT_HAND = [i for i in range(36) if i % 12 < 6]
RIGHT_HAND = [i for i in range(36) if i % 12 >= 6]
THUMBS = list(range(36, 42))


def key_name_to_index(label):
    """把 BASE 层上的字母找回位置编号。"""
    return KEYMAP["BASE"].index(f"&kp {label}")


# ---------------- 生成文件 ----------------
def physical_layout_dtsi():
    xs = [PTS[n]["x"] for n in ORDER]
    ys = [PTS[n]["y"] for n in ORDER]
    minx, maxy = min(xs), max(ys)
    rows = []
    for n in ORDER:
        p = PTS[n]
        cx = (p["x"] - minx) / U * 100 + 50          # 键中心（1/100u，原点左上，y 朝下）
        cy = (maxy - p["y"]) / U * 100 + 50
        rot = round(-p["r"] * 100)                   # ZMK：0.01°，顺时针为正；Ergogen 逆时针为正
        x, y = round(cx - 50), round(cy - 50)
        fmt = lambda v: f"({v})" if v < 0 else str(v)  # noqa: E731
        rows.append(f"<&key_physical_attrs 100 100 {fmt(x):>5} {fmt(y):>5} {fmt(rot):>7} "
                    f"{fmt(round(cx)):>5} {fmt(round(cy)):>5}>")
    body = "\n            , ".join(rows)   # 每个键各自一对 < >（与 ZMK 官方 layouts 写法一致）
    return f"""#include <physical_layouts.dtsi>

/ {{
    nexus42_layout: nexus42_layout {{
        compatible = "zmk,physical-layout";
        display-name = "nexus42";
        transform = <&default_transform>;

        // 由 firmware/gen_zmk.py 从 ergogen 按键坐标生成（1u = 19mm）
        keys  //                     w   h     x     y     rot    rx    ry
            = {body}
            ;
    }};
}};
"""


def transform_map():
    left = lambda r: " ".join(f"RC({r},{c})" for c in range(6))  # noqa: E731
    right = lambda r: " ".join(f"RC({r},{c})" for c in range(6, 12))  # noqa: E731
    lines = [f"{left(r)}  {right(r)}" for r in range(3)]
    lines.append("                        RC(3,3) RC(3,4) RC(3,5)  RC(3,6) RC(3,7) RC(3,8)")
    return "\n".join(lines)


def write_all():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "config").mkdir(parents=True)
    (OUT / "zephyr").mkdir()
    SHIELD.mkdir(parents=True)
    (OUT / ".github/workflows").mkdir(parents=True)

    (OUT / "config/west.yml").write_text("""manifest:
  defaults:
    revision: v0.3
  remotes:
    - name: zmkfirmware
      url-base: https://github.com/zmkfirmware
  projects:
    - name: zmk
      remote: zmkfirmware
      import: app/west.yml
  self:
    path: config
""")
    (OUT / "zephyr/module.yml").write_text("build:\n  settings:\n    board_root: .\n")
    (OUT / ".github/workflows/build.yml").write_text("""name: Build ZMK firmware
on: [push, pull_request, workflow_dispatch]

jobs:
  build:
    uses: zmkfirmware/zmk/.github/workflows/build-user-config.yml@v0.3
""")
    (OUT / "build.yaml").write_text("""# GitHub Actions 编译矩阵：左半（主控，带 ZMK Studio）、右半、清除配对用的 settings_reset
---
include:
  - board: seeeduino_xiao_ble
    shield: nexus42_left
    snippet: studio-rpc-usb-uart
    cmake-args: -DCONFIG_ZMK_STUDIO=y
  - board: seeeduino_xiao_ble
    shield: nexus42_right
  - board: seeeduino_xiao_ble
    shield: settings_reset
""")

    (SHIELD / "Kconfig.shield").write_text("""config SHIELD_NEXUS42_LEFT
    def_bool $(shields_list_contains,nexus42_left)

config SHIELD_NEXUS42_RIGHT
    def_bool $(shields_list_contains,nexus42_right)
""")
    (SHIELD / "Kconfig.defconfig").write_text("""if SHIELD_NEXUS42_LEFT

config ZMK_KEYBOARD_NAME
    default "nexus42"

config ZMK_SPLIT_ROLE_CENTRAL
    default y

endif

if SHIELD_NEXUS42_LEFT || SHIELD_NEXUS42_RIGHT

config ZMK_SPLIT
    default y

endif
""")
    (SHIELD / "nexus42.zmk.yml").write_text("""file_format: "1"
id: nexus42
name: nexus42
type: shield
url: https://github.com/
requires: [seeed_xiao]
features:
  - keys
  - studio
siblings:
  - nexus42_left
  - nexus42_right
""")
    (SHIELD / "nexus42-layouts.dtsi").write_text(physical_layout_dtsi())
    rows = "\n".join(f"            , <&xiao_d {p} (GPIO_ACTIVE_HIGH | GPIO_PULL_DOWN)>" for p in ROW_PINS)
    (SHIELD / "nexus42.dtsi").write_text(f"""#include <dt-bindings/zmk/matrix_transform.h>
#include "nexus42-layouts.dtsi"

/ {{
    chosen {{
        zmk,kscan = &kscan0;
        zmk,physical-layout = &nexus42_layout;
    }};

    default_transform: keymap_transform_0 {{
        compatible = "zmk,matrix-transform";
        columns = <12>;
        rows = <4>;
        map = <
{transform_map()}
        >;
    }};

    // PCB：列 COL0..COL5 = XIAO D0..D5，行 ROW0..ROW3 = XIAO D7..D10，二极管 COL2ROW
    kscan0: kscan {{
        compatible = "zmk,kscan-gpio-matrix";
        wakeup-source;
        diode-direction = "col2row";
        row-gpios
            = {rows[14:]}
            ;
    }};
}};
""")
    cols = lambda pins: "\n        , ".join(f"<&xiao_d {p} GPIO_ACTIVE_HIGH>" for p in pins)  # noqa: E731
    (SHIELD / "nexus42_left.overlay").write_text(f"""#include "nexus42.dtsi"

// 左半：键位表从左到右 = 外侧 → 内侧 = COL0..COL5 = D0..D5
&kscan0 {{
    col-gpios
        = {cols(COL_PINS)}
        ;
}};
""")
    (SHIELD / "nexus42_right.overlay").write_text(f"""#include "nexus42.dtsi"

&default_transform {{
    col-offset = <6>;
}};

// 右半是镜像：键位表从左到右 = 内侧 → 外侧 = COL5..COL0 = D5..D0
&kscan0 {{
    col-gpios
        = {cols(list(reversed(COL_PINS)))}
        ;
}};
""")
    (SHIELD / "nexus42.conf").write_text("""# 省电：30 分钟无操作进入深度睡眠，按任意键唤醒
CONFIG_ZMK_SLEEP=y
CONFIG_ZMK_IDLE_SLEEP_TIMEOUT=1800000
# 电量：左半汇报两半的电量（Mac 菜单栏蓝牙里能看到）
CONFIG_ZMK_BATTERY_REPORTING=y
CONFIG_ZMK_SPLIT_BLE_CENTRAL_BATTERY_LEVEL_FETCHING=y
CONFIG_ZMK_SPLIT_BLE_CENTRAL_BATTERY_LEVEL_PROXY=y
""")

    def layer_block(name):
        b = KEYMAP[name]
        cell = lambda s: f"{s:<16}"  # noqa: E731
        lines = []
        for r in range(3):
            row = b[r * 12:(r + 1) * 12]
            lines.append("  ".join(cell(x) for x in row[:6]) + "    " + "  ".join(cell(x) for x in row[6:]))
        t = b[36:]
        lines.append(" " * 54 + "  ".join(cell(x) for x in t[:3]) + "    " + "  ".join(cell(x) for x in t[3:]))
        joined = "\n".join("                " + ln.rstrip() for ln in lines)
        return f"""        {name.lower()}_layer {{
            display-name = "{name}";
            bindings = <
{joined}
            >;
        }};"""

    defines = "\n".join(f"#define {k} {v}" for k, v in L.items())
    combos = "\n".join(
        f"""        {cname} {{
            timeout-ms = <40>;
            key-positions = <{' '.join(map(str, pos))}>;
            bindings = <{binding}>;
            layers = <{' '.join(layers)}>;""" + (f"""
            require-prior-idle-ms = <{idle}>;""" if idle else "") + """
        };""" for cname, pos, binding, layers, idle in COMBOS)

    def hold_tap_node(name, p):
        lines = [f"{name}: {name} {{",
                 '    compatible = "zmk,behavior-hold-tap";',
                 "    #binding-cells = <2>;",
                 f'    flavor = "{p["flavor"]}";',
                 f"    tapping-term-ms = <{p['term']}>;",
                 f"    quick-tap-ms = <{p['quick']}>;"]
        if p["idle"]:
            lines.append(f"    require-prior-idle-ms = <{p['idle']}>;")
        if p["retro"]:
            lines.append("    retro-tap;")
        lines += [f"    bindings = <{p['hold']}>, <&kp>;", "};"]
        return "\n".join("        " + ln for ln in lines)
    hold_taps = "\n".join(hold_tap_node(n, p) for n, p in HOLD_TAPS.items())
    conds = "\n".join(
        f"""        {n} {{
            if-layers = <{' '.join(ifs)}>;
            then-layer = <{then}>;
        }};""" for n, ifs, then in CONDITIONAL)
    nums = lambda xs: " ".join(map(str, xs))  # noqa: E731
    layers = "\n\n".join(layer_block(n) for n in KEYMAP)
    (SHIELD / "nexus42.keymap").write_text(f"""/*
 * nexus42 键位（Mac + Vim + Rime 极客版）——由 firmware/gen_zmk.py 生成。
 * 改键：改脚本里的 KEYMAP 后重新生成；或刷好固件后用 ZMK Studio（https://zmk.studio）实时改。
 *
 * 拇指：左 [Tab|按住 ⌃] ⌘ [空格|按住 NAV]    右 [回车|按住 SYM] [按住 NUM] [Tab|按住 ⌥]
 * 退格在右上角（普通键，按住连删）；拇指双功能键想连续重复：先点一下，马上再按住
 * ⌘Tab 切换应用：左拇指按住 ⌘，右拇指连点最外侧（Tab）
 * 左上角 Esc、⇪ Caps（Rime 切中英）、左右 ⇧ 都是普通键，和 MacBook 键盘一样
 * NAV：HJKL 方向，Y/O 按词，U/I 行首行尾，' 删一个词……  NAV+NUM = SYS（系统/窗口），NAV+SYM = ADJ
 * 组合：J+K = Esc；空格+回车（两个内侧拇指）= Caps Word
 */

#include <behaviors.dtsi>
#include <dt-bindings/zmk/keys.h>
#include <dt-bindings/zmk/bt.h>
#include <dt-bindings/zmk/outputs.h>

{defines}

/ {{
    behaviors {{
        // 拇指双功能键。参数含义和取舍见 gen_zmk.py 里的 HOLD_TAPS
{hold_taps}
    }};

    conditional_layers {{
        compatible = "zmk,conditional-layers";
{conds}
    }};

    combos {{
        compatible = "zmk,combos";
{combos}
    }};

    keymap {{
        compatible = "zmk,keymap";

{layers}
    }};
}};
""")


# ---------------- 检查 ----------------
def checks():
    ok_all = True

    def chk(ok, msg):
        nonlocal ok_all
        ok_all &= ok
        print(("PASS " if ok else "FAIL ") + msg)

    # 1. 每层 42 键
    chk(all(len(v) == 42 for v in KEYMAP.values()), f"{len(KEYMAP)} 层，每层 42 个键")
    # 2. 每个行为的参数都合法：键码在 ZMK v0.3 keys.h 里、层名存在、行为存在
    defined = set(re.findall(r"#define\s+(\w+)", KEYS_H.read_text()))
    funcs = {"LG", "LS", "LC", "LA", "RG", "RS", "RC", "RA"}
    def keycode_ok(expr):
        return all(tok in defined or tok in funcs for tok in re.findall(r"[A-Z_][A-Z0-9_]*", expr))
    arity = {"&kp": ["key"], "&mo": ["layer"], "&lt": ["layer", "key"], "&mt": ["key", "key"], "&tog": ["layer"], "&hml": ["key", "key"],
             "&hmr": ["key", "key"], "&trans": [], "&none": [],
             "&caps_word": [], "&studio_unlock": [], "&bootloader": [], "&sys_reset": [],
             "&bt": None, "&out": ["out"]}
    arity.update({f"&{n}": (["layer", "key"] if p["hold"] == "&mo" else ["key", "key"]) for n, p in HOLD_TAPS.items()})
    bad = []
    for lname, layer in KEYMAP.items():
        for i, b in enumerate(layer):
            parts = b.split()
            beh, args = parts[0], parts[1:]
            if beh not in arity:
                bad.append((lname, i, b, "unknown behavior")); continue
            spec = arity[beh]
            if beh == "&bt":
                okb = (args == ["BT_CLR"]) or (len(args) == 2 and args[0] == "BT_SEL" and args[1] in "01234")
                if not okb: bad.append((lname, i, b))
                continue
            if len(args) != len(spec):
                bad.append((lname, i, b, "arity")); continue
            for kind, a_ in zip(spec, args):
                if kind == "key" and not keycode_ok(a_): bad.append((lname, i, b, a_))
                if kind == "layer" and a_ not in L: bad.append((lname, i, b, a_))
                if kind == "out" and a_ not in ("OUT_TOG", "OUT_USB", "OUT_BLE"): bad.append((lname, i, b))
    chk(not bad, f"所有键位的行为和参数合法（{sum(len(v) for v in KEYMAP.values())} 个绑定）" + (f"，错：{bad[:4]}" if bad else ""))
    # 2b. 条件层、组合键引用的层存在
    chk(all(set(ifs) <= set(L) and then in L for _, ifs, then in CONDITIONAL) and
        all(set(ls) <= set(L) for _, _, _, ls, _ in COMBOS), "条件层/组合键引用的层都存在")
    # 3. 端到端：键位表位置 → (行, 列) → XIAO 引脚 → PCB 网络 → 物理按键
    pcb = {}
    for side, f in (("left", "index"), ("right", "right")):
        c = json.loads((ROOT / f"pcb/dist/{f}/circuit.json").read_text())
        src = {e["source_component_id"]: e["name"] for e in c if e["type"] == "source_component"}
        net = {e["source_net_id"]: e["name"] for e in c if e["type"] == "source_net"}
        port_net = {}
        for t in c:
            if t["type"] == "source_trace":
                for p in t.get("connected_source_port_ids", []):
                    for n in t.get("connected_source_net_ids", []):
                        port_net[p] = net[n]
        ports = {e["source_port_id"]: e for e in c if e["type"] == "source_port"}
        xiao_pin_net = {}
        for pid, p in ports.items():
            if src[p["source_component_id"]] == "U1" and pid in port_net:
                for h in p.get("port_hints", []):
                    if re.fullmatch(r"D\d+", h):
                        xiao_pin_net[int(h[1:])] = port_net[pid]
        pcb[side] = xiao_pin_net
    bad = []
    for i, name in enumerate(ORDER):
        side = "right" if name.startswith("mirror_") else "left"
        lk = LAYOUT[side]["keys"]
        # 由键位表编号求 transform 里的 (行, 列)
        r = 3 if i >= 36 else i // 12
        if i < 36:
            col_in_row = i % 12
        else:
            col_in_row = [3, 4, 5, 6, 7, 8][i - 36]
        if col_in_row < 6:
            gpio = COL_PINS[col_in_row]
        else:
            gpio = list(reversed(COL_PINS))[col_in_row - 6]
        col_net, row_net = pcb[side][gpio], pcb[side][ROW_PINS[r]]
        # PCB 上接在这对行列网络上的按键
        want_col, want_row = int(col_net[3:]), int(row_net[3:])
        hit = [k["name"] for k in lk if k["col"] == want_col and k["row"] == want_row]
        base = name.replace("mirror_", "")
        if hit != [base]:
            bad.append((i, name, col_net, row_net, hit))
    chk(not bad, "端到端：键位表 42 个位置都对应到 PCB 上正确的物理按键" + (f"，错 {bad[:3]}" if bad else ""))
    # 4. 组合键位置：J+K 是右手本行食指+中指；空格+回车是两个最内侧拇指
    chk([ORDER[p] for p in COMBOS[0][1]] == ["mirror_matrix_index_home", "mirror_matrix_middle_home"]
        and KEYMAP["BASE"][19] == "&kp J" and KEYMAP["BASE"][20] == "&kp K", "组合键 J+K 位于右手本行食指、中指")
    chk([ORDER[p] for p in COMBOS[1][1]] == ["thumb_reach_cluster", "mirror_thumb_reach_cluster"],
        "组合键 空格+回车 = 左右最内侧拇指")

    # 4b. 适配这台 Mac 的设置（见 KEYMAP 上方注释）
    base = KEYMAP["BASE"]
    chk(base[12] == "&kp CAPS" and base[24] == "&kp LSHFT",
        "⇪ 和左 ⇧ 是普通键（Rime 用它们切中英，需要一次完整的单独按下/松开）")
    chk(base[0] == "&kp ESC", "左上角 Esc 是普通键（Vim 零延迟）")
    used = [b.split()[0][1:] for b in base if b.split()[0][1:] in HOLD_TAPS]
    chk(sorted(used) == sorted(HOLD_TAPS) and all(len(n) <= 8 for n in HOLD_TAPS),
        f"拇指双功能键 {used} 都在用，行为名 ≤ 8 个字符")
    ht = lambda i: HOLD_TAPS[base[i].split()[0][1:]]  # noqa: E731
    chk(base[38].endswith("SPACE") and ht(38)["idle"] and ht(38)["flavor"] == "tap-preferred",
        "空格：刚打过字直接出空格；空格 Leader 序列不会误切层")
    chk(base[39].endswith("RET") and ht(39)["idle"] is None and ht(39)["flavor"] == "balanced",
        "回车：打完字可立刻进符号层（写 foo( ）")
    chk(base[40] == "&mo NUM" and base[11] == "&kp BSPC",
        "右拇指中间 = 纯数字层键（零误触零延迟，Rime 打完拼音马上选字）；退格在右上角，普通键直接按住连删")
    chk(base[36].endswith("TAB") and ht(36)["idle"], "Tab|⌃：紧跟回车按 Tab 缩进不会变成 ⌃")
    chk(all(p["quick"] and p["quick"] < p["term"] for p in HOLD_TAPS.values()),
        "所有拇指双功能键：点一下再按住 = 连续重复（Mac 15ms 连发）")
    # 4c. 所有可打印 ASCII 字符都能打出来（⇧ 是普通键，可叠加在任意层上）
    pairs = {f"N{d}": f"{d}{s}" for d, s in zip("1234567890", "!@#$%^&*()")}
    pairs |= {c: c.lower() + c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    pairs |= {"MINUS": "-_", "EQUAL": "=+", "LBKT": "[{", "RBKT": "]}", "BSLH": "\\|", "SEMI": ";:",
              "SQT": "'\"", "GRAVE": "`~", "COMMA": ",<", "DOT": ".>", "FSLH": "/?", "SPACE": " "}
    shifted = {"EXCL": "!", "AT": "@", "HASH": "#", "DLLR": "$", "PRCNT": "%", "CARET": "^", "AMPS": "&",
               "STAR": "*", "LPAR": "(", "RPAR": ")", "UNDER": "_", "PLUS": "+", "LBRC": "{", "RBRC": "}",
               "PIPE": "|", "COLON": ":", "DQT": '"', "TILDE": "~", "LT": "<", "GT": ">", "QMARK": "?"}
    reach = set()
    for lname in ("BASE", "SYM", "NUM"):
        for b in KEYMAP[lname]:
            parts = b.split()
            if parts[0] == "&kp" or parts[0][1:] in HOLD_TAPS:
                kc = parts[-1]
                reach |= set(pairs.get(kc, "")) | set(shifted.get(kc, ""))
    missing = sorted(set(map(chr, range(32, 127))) - reach)
    chk(not missing, "95 个可打印 ASCII 字符全部能打出来（基础层/符号层/数字层 + ⇧）"
        + (f"，缺：{missing}" if missing else ""))

    # 5. 设备树语法：用 Zephyr 官方 dtlib 解析（ZMK 内置行为用占位节点代替）
    import subprocess, tempfile
    from devicetree import dtlib
    ref = ROOT / "vendor/ref"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        stub = td / "stub"; (stub).mkdir()
        (stub / "behaviors.dtsi").write_text("/ { behaviors { " + " ".join(
            f"{n}: {n.replace('_', '-')} {{ #binding-cells = <{c}>; }};" for n, c in [
                ("kp", 1), ("lt", 2), ("mt", 2), ("mo", 1), ("tog", 1), ("trans", 0), ("none", 0), ("bt", 2), ("out", 1),
                ("caps_word", 0), ("studio_unlock", 0), ("bootloader", 0), ("sys_reset", 0)]) + " }; };\n")
        top = td / "test.dts"
        # 真实编译时板级设备树（XIAO / nRF52840）会先 include gpio.h，这里模拟这一点
        top.write_text(f"""/dts-v1/;
#include <dt-bindings/gpio/gpio.h>
/ {{ }};
xiao_d: &{{/}} {{ }};
#include "{SHIELD}/nexus42_{{SIDE}}.overlay"
#include "{SHIELD}/nexus42.keymap"
""")
        top_tmpl = top.read_text()
        inc = [stub, SHIELD, ref / "zmk/v03/app/include", ref / "zmk/v03/app/dts", ref / "zephyr/include"]
        for side in ("left", "right"):
            top.write_text(top_tmpl.replace("{SIDE}", side))
            cmd = ["clang", "-E", "-nostdinc", "-undef", "-x", "assembler-with-cpp", "-D__DTS__", "-P"] + \
                sum((["-I", str(i)] for i in inc), []) + [str(top), "-o", str(td / "out.dts")]
            pre = subprocess.run(cmd, capture_output=True, text=True)
            if pre.returncode:
                chk(False, f"[{side}] C 预处理失败：" + pre.stderr[:300])
                continue
            try:
                dt = dtlib.DT(str(td / "out.dts"))
            except Exception as e:  # noqa: BLE001
                chk(False, f"[{side}] 设备树解析失败：{e}")
                continue
            # 解析成功即说明语法正确、所有 &标签 都能解析；再数每层的行为引用个数应为 42
            nl = list(dt.get_node("/keymap").nodes.values())
            refs = [len(re.findall(r"&\w+", str(n.props["bindings"]))) for n in nl]
            chk(all(r == 42 for r in refs), f"[{side}] 设备树解析通过（Zephyr dtlib）：{len(nl)} 层，每层行为引用 {refs}")
            # 5b. 属性名/取值对照 ZMK v0.3 官方 bindings（vendor/ref/zmk/v03/app/dts/bindings，原样下载）
            bnd = ref / "zmk/v03/app/dts/bindings"
            ht_schema = yaml.safe_load((bnd / "behaviors/zmk,behavior-hold-tap.yaml").read_text())
            cb_schema = yaml.safe_load((bnd / "zmk,combos.yaml").read_text())["child-binding"]["properties"]
            ht_props = set(ht_schema["properties"]) | {"compatible", "#binding-cells", "phandle"}  # phandle：dtlib 给被引用节点自动加的
            flavors = ht_schema["properties"]["flavor"]["enum"]
            ht_nodes = [n for n in dt.node_iter()
                        if "compatible" in n.props and n.props["compatible"].to_string() == "zmk,behavior-hold-tap"]
            cb_nodes = list(dt.get_node("/combos").nodes.values())
            bad = [(n.name, p) for n in ht_nodes for p in n.props if p not in ht_props]
            bad += [(n.name, n.props["flavor"].to_string()) for n in ht_nodes if n.props["flavor"].to_string() not in flavors]
            bad += [(n.name, p) for n in cb_nodes for p in n.props if p not in cb_schema]
            chk(len(ht_nodes) == len(HOLD_TAPS) and len(cb_nodes) == len(COMBOS) and not bad,
                f"[{side}] {len(ht_nodes)} 个双功能键、{len(cb_nodes)} 个组合键的属性名和取值都在 ZMK v0.3 官方定义里"
                + (f"，错：{bad}" if bad else ""))
            kscan = dt.label2node["kscan0"]
            ncol = len(re.findall(r"&xiao_d", str(kscan.props["col-gpios"])))
            nrow = len(re.findall(r"&xiao_d", str(kscan.props["row-gpios"])))
            offset = dt.label2node["default_transform"].props.get("col-offset")
            chk(ncol == 6 and nrow == 4 and len(re.findall(r"&key_physical_attrs", str(dt.label2node["nexus42_layout"].props["keys"]))) == 42
                and ((offset is None) if side == "left" else (offset.to_num() == 6)),
                f"[{side}] 6 列 4 行、物理布局 42 键、列偏移 {'无' if offset is None else offset.to_num()}")
    return ok_all


if __name__ == "__main__":
    write_all()
    ok = checks()
    print("\n全部通过" if ok else "\n有失败项")

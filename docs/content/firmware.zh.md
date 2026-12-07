---
title: 固件
description: ZMK v0.3，6 层。拇指键怎么判定“轻按”和“按住”，为什么这样调，以及每次生成都会跑的检查。
eyebrow: 软件
weight: 50
---

## 概况

| 项目 | 内容 |
|---|---|
| 固件 | ZMK v0.3，开发板 `seeeduino_xiao_ble`，键盘定义 `nexus42` |
| 分体 | 左半是主机，连电脑；右半通过蓝牙连左半 |
| 连接 | 蓝牙（记住 5 台设备）或 USB-C；插着 USB 默认走有线 |
| 改键 | 左半带 ZMK Studio，刷好后在浏览器里实时改，不用重新编译 |
| 来源 | `firmware/gen_zmk.py` 生成 `firmware/zmk-config/`，结构和官方模板一致 |

## 6 层

| 层 | 怎么进 | 内容 |
|---|---|---|
| 基础层 | — | QWERTY；Esc、Caps Lock、Shift、Backspace 都是普通键 |
| 导航层 | 按住空格 | 右手 HJKL 方向键、按词 / 按行跳；左手修饰键和剪贴板 |
| 符号层 | 按住回车 | 编程符号，括号成对放在一起 |
| 数字层 | 按住右拇指中间 | 数字、F1–F12、媒体、音量、亮度 |
| 系统层 | 导航层 + 数字层 | 截图、锁屏、调度中心、切桌面、窗口分屏 |
| 设置层 | 导航层 + 符号层 | 蓝牙设备、有线 / 无线、Studio 解锁、刷机 |

完整键位图见[使用说明]({{< relref "guide" >}})。

## 拇指键怎么判定“轻按”还是“按住”

主人 Mac 上的按键重复很快：按住 150ms 开始重复，之后每 15ms 一次。所以**连发全交给 Mac**，固件只负责判断轻按还是按住。每个双功能键的规则都按实际用法单独定：

| 键 | 判定方式 | 为什么 |
|---|---|---|
| 空格 / 导航层 | 按住超过 200ms 才算按住；**前 150ms 内按过字母就直接出空格**；单独按久了松开也补一个空格 | 打字时空格永远不会误切层；Neovim 和 Zed 的 Leader 键是空格，连按 Leader 序列也安全 |
| 回车 / 符号层 | 按住时另一个键“按下并松开”就算按住，不用等 200ms；手指滚动（拇指先松开）仍算轻按 | 写 `foo(` 要在刚打完字时立刻进层 |
| Tab / Ctrl | 同上；另外**前 125ms 内按过字母就直接出 Tab** | 回车后马上按 Tab 缩进，不会变成 Ctrl |
| Tab / Option | 同回车 | Cmd+Tab 时 Cmd 是修饰键，不影响判定 |
| 右拇指中间 | 不是双功能键，按下就是数字层 | Rime 打完拼音马上按数字选字，零延迟 |
| 空格、回车、两个 Tab | **点一下、175ms 内再按住 = 一直按着**，由 Mac 连发 | 拇指上的键也能连打 |

生成出来的空格键定义：

```c
lt_spc: lt_spc {
    compatible = "zmk,behavior-hold-tap";
    #binding-cells = <2>;
    flavor = "tap-preferred";
    tapping-term-ms = <200>;
    quick-tap-ms = <175>;
    require-prior-idle-ms = <150>;
    retro-tap;
    bindings = <&mo>, <&kp>;
};
```

这些规则都在 ZMK v0.3 的源码里核对过，例如“前面刚按过字母”只看普通键，按 Cmd、Shift 不算，所以不影响 Cmd+Tab。

## 适配这台 Mac

- **Rime 输入法用 Caps Lock 切中英文，单独点左 Shift 也会切** → 这两个必须是普通键，键盘发出的按键和 MacBook 完全一样；
- **没装 Raycast 一类会用 Hyper 的软件** → 左上角的 Esc 是普通键，Vim 里零延迟；
- **Rime 用 `-` `=` 翻页、`[` `]` 以词定字** → 都在符号层左手本行，右拇指按住回车、左手直接按；
- **组合键**：J + K 同时按 = Esc（不限制，打完字马上按也行）；两个最里面的拇指同时按 = Caps Word（打字中途碰巧一起按不会误开）。

## 每次生成都会跑的检查

`firmware/gen_zmk.py` 生成以后立刻检查，一共 21 项，例如：

- 6 层 × 42 键，252 个绑定的行为和参数都合法，键码都在 ZMK v0.3 的定义里；
- **从 PCB 到固件的端到端核对**：顺着 PCB 的实际连线（XIAO 引脚 → 行列网络 → 按键）反推，键位表的 42 个位置都对应正确的物理按键；
- Caps Lock、左 Shift、Esc 是普通键；各双功能键的判定参数符合上表；
- 95 个可打印 ASCII 字符全部能打出来；
- 双功能键和组合键的属性名、取值都在 ZMK v0.3 官方定义文件里；故意写错一个属性名，这项检查会报错（已试过）；
- 左右两半的设备树用 Zephyr 官方的 dtlib 解析通过。

{{< note ok >}}
**已经真正编译过**：dtlib 只能查语法和引用，查不了 Kconfig、驱动这类只有编译时才暴露的问题。2026-12-07 推到 GitHub 后，ZMK v0.3 第一次真正编译，左半、右半、settings_reset **3 / 3 全部成功**，用时 3 分 58 秒。经过见 [GitHub 自动化]({{< relref "github" >}})。
{{< /note >}}

## 编译和刷机

1. 改了 `firmware/zmk-config/` 并推到 GitHub 后，Actions 会自动编译，产出 `nexus42_left`（带 ZMK Studio）、`nexus42_right` 和 `settings_reset` 三个 `.uf2` 文件：打开 [Actions](https://github.com/BriceLucifer/keyboard/actions) → **Firmware (ZMK)** → 最新一次成功的运行 → 页面底部 Artifacts 里下载 `firmware`；
2. USB 接上一半，**快速按两下 XIAO 的复位键**（底板开窗处，用牙签按），电脑上会出现一个 U 盘；
3. 把对应的 `.uf2` 拖进去，自动重启；
4. 两半都刷好后，在 Mac 的蓝牙设置里配对 **nexus42**。

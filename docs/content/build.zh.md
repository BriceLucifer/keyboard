---
title: 复现与进度
description: 还差哪些步骤、整条流水线怎么从头重跑、目录结构，以及这个站点怎么构建。
eyebrow: 自己做一把
weight: 70
---

## 进度

{{< note ok >}}
**已完成**：布局、PCB（20 项检查通过）、生产文件（验算通过）、外壳（检查通过）、固件配置（21 项检查通过）、**固件在 GitHub 云端真正编译成功（3 / 3）**、这个文档站（已自动发布到 GitHub Pages）。经过见 [GitHub 自动化]({{< relref "github" >}})。
{{< /note >}}

还差的，按顺序：

1. **嘉立创下单 PCB**：上传后在贴片预览里确认元件角度，重点看二极管方向（见 [PCB]({{< relref "pcb" >}})）。
2. **打印外壳**：先打轴孔测试条，选好孔径，再打上壳、底板和侧翻底座（见[外壳]({{< relref "case" >}})）。
3. **采购**：
   | 东西 | 数量 | 备注 |
   |---|---|---|
   | MX 青轴 | 45 左右 | 热插拔，三脚或五脚都行 |
   | 键帽 | 42 个 1u | 拇指键也是 1u |
   | 锂电池 301230（约 110mAh），JST-PH 2.0 插头 | 2 | **插头线序没有统一标准**，到货先对照板子丝印 + / − |
   | M2×8 自攻螺丝 | 10 | 每边 5 颗 |
   | 防滑脚垫 | 若干 | |
   | Rectangle（软件） | | 免费，系统层的窗口分屏要用 |
4. **组装、刷固件、测试**：插电池前再核对一次极性；逐个测 42 个键；实测蓝牙距离、开关哪边是开、USB 能不能插到底、轴孔松紧；快速点 Caps Lock 切中英 20 次，看每次都切；快速混打英文、拼音和代码，看有没有误触。

**以后可选**：接收器模式（第三块 XIAO 当“2.4G”接收器）；根据实际手感出第二版 PCB。

## 整条流水线

所有东西都从同一份按键坐标生成。改了布局以后，按顺序重跑：

```bash
cd ~/Nexus/keyboard
npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug          # 按键坐标
.venv/bin/python pcb/gen_layout.py                                          # PCB 布局数据
(cd pcb && PATH=$PWD/node_modules/.bin:$PATH npx tsci build index.circuit.tsx && npx tsci build right.circuit.tsx)
.venv/bin/python pcb/verify.py pcb/dist/index/circuit.json left             # 20 项检查
.venv/bin/python pcb/verify.py pcb/dist/right/circuit.json right
PATH=$PWD/pcb/node_modules/.bin:$PATH .venv/bin/python pcb/make_fab.py      # 生产文件 + 验算
(cd case && ../.venv/bin/python nexus_case.py)                              # 外壳 + 检查
.venv/bin/python firmware/gen_zmk.py                                        # 固件 + 21 项检查
.venv/bin/keymap -c firmware/keymap_drawer.yaml parse -z firmware/zmk-config/boards/shields/nexus42/nexus42.keymap > firmware/keymap.yaml
.venv/bin/python docs/gen_assets.py                                         # 站点素材 + 检查
hugo -s docs && .venv/bin/python docs/check_site.py                         # 构建站点 → docs/public/ + 检查
```

任何一步出现 FAIL，都先别下单。

## 目录

```
ergogen/config.yaml     按键布局（错位、旋转、拇指位置），一切的源头
pcb/                    PCB（tscircuit，TypeScript）
  gen_layout.py         由 Ergogen 坐标生成 PCB 布局数据
  index.circuit.tsx     左半电路；right.circuit.tsx 右半
  verify.py             20 项独立检查
  make_fab.py           嘉立创生产文件 + 验算
  fab/                  下单文件（gerbers.zip / bom.csv / cpl.csv）
case/
  nexus_case.py         外壳 + 侧翻底座
  output/nexus/         STL
firmware/
  gen_zmk.py            生成 ZMK 配置 + 检查（改键改这里的 KEYMAP）
  zmk-config/           ZMK 配置，推到 GitHub 后自动编译
docs/                   这个站点（Hugo）
  gen_assets.py         生成键位图、图片、3D 模型 + 检查
  check_site.py         构建后检查：中英页面对应、站内链接、英文页无中文
  content/              中英文页面
vendor/                 参考资料（Corne 官方文件、Seeed 封装和模型、ZMK 头文件等；不随仓库分发）
.github/workflows/      推送后按改动自动运行：firmware.yml 编译固件，pages.yml 发布这个网站
```

## 这个站点怎么构建

```bash
.venv/bin/python docs/gen_assets.py     # 先生成素材
hugo server -s docs                     # 本机预览：浏览器打开它给的地址
hugo -s docs                            # 构建到 docs/public/，整个目录放到任意静态托管即可
.venv/bin/python docs/check_site.py     # 检查中英页面、链接、翻译
```

推到 GitHub 以后，网站由 GitHub Actions 自动构建、检查并发布，固件也在云端自动编译，见 [GitHub 自动化]({{< relref "github" >}})。

- 不依赖外部主题，模板在 `docs/layouts/`，样式在 `docs/assets/css/main.css`；
- 3D 查看器是 Google 开源的 `<model-viewer>`（v4.4.0，Apache-2.0），放在 `docs/static/vendor/`，不依赖外部网络；
- 3D 模型需要通过网页服务器打开，直接双击 HTML 文件时浏览器不允许加载模型；
- 链接都是相对路径，放在 GitHub Pages 的子路径下也能用。

## 环境

所有工具都装在项目目录里，没有改动系统：`.venv/`（Python：shapely、manifold3d、trimesh、gerbonara、devicetree、keymap-drawer 等）、`node_modules/`（Ergogen）、`pcb/node_modules/`（tscircuit）。没有安装 KiCad。站点用 Homebrew 里已有的 Hugo。

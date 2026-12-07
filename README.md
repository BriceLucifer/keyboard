# nexus42：自制无线人体工学分体键盘

每边 21 键（3×6 + 3 个拇指键），列错位，整体内旋 10°，MX 热插拔青轴；
Seeed XIAO nRF52840 主控（蓝牙 + USB，自带锂电池充电）；嘉立创贴好全部元件，**免焊接**，只需插轴、装壳；
ZMK 固件，Mac + Vim + Rime 键位（按这台 Mac 的按键重复、输入法设置调过）；外壳和侧翻底座 3D 打印。

**文档站**：<https://bricelucifer.github.io/keyboard/>（中文）· <https://bricelucifer.github.io/keyboard/en/>（English）
源码在 `docs/`（Hugo）：AI 用代码设计电路、制作经历、设计取舍、PCB / 外壳 / 固件详解、使用说明、复现与进度、GitHub 自动化，PCB 和整把键盘都有可拖动的 3D 模型。
本机预览：`hugo server -s docs`；推到 GitHub 后由 Actions 自动构建、检查、发布。

**自动化**（`.github/workflows/`）：改了 `firmware/zmk-config/` → 云端编译固件，在 [Actions](https://github.com/BriceLucifer/keyboard/actions) 的 Artifacts 里下载 `firmware`；
改了 `docs/` → 网站构建 + `check_site.py` 检查，通过才发布。

**自己验证 PCB**：`python3 -m venv .venv && .venv/bin/pip install shapely`，然后
`.venv/bin/python pcb/verify.py pcb/dist/index/circuit.json left`（右半把 `index` 换成 `right`），20 项检查。

---

## 充电和供电

- **怎么充**：每半边各有一个 XIAO，USB-C 插上就充（XIAO 自带 BQ25101 充电芯片）。两半各充各的，可以同时插两根线，也可以轮流充
- **开关要拨到“开”才会充**：开关串在电池和 XIAO 之间，拨到关时电池整个断开（存放时最省电），插线也充不进去
- **充电电流约 50mA**：固件不设置 XIAO 的 P0.13，Seeed 官方说明这时是 50mA 档（另一档 100mA 需要固件拉低 P0.13）；
  110mAh 电池从空到满大约 2.5 小时，对小电池比较温和
- **指示灯**：XIAO 上的红色充电灯，底板 XIAO 下面有开窗能看到；亮 = 在充，灭 = 充满（或开关没开）
- **电量**：Mac 菜单栏的蓝牙里能看到左半的电量；右半的电量也会经左半上报，但 macOS 不一定显示
- **有线用**：USB 接左半，ZMK 默认插着 USB 就走有线（已核对 v0.3 源码；设置层 Y 可切换，切过之后会记住）；右半仍然靠电池、通过蓝牙连左半，所以右半开关也要开
- **电压读取**：ZMK 官方 XIAO 配置用 P0.14 读电压，采用开漏输出、低电平有效，不会把 P0.14 拉高（Seeed 警告拉高可能损坏 P0.31）

## 还差的任务（按顺序）

### ~~1. 固件真正编译一次~~ ✅ 2026-12-07 完成
- [x] 推到 GitHub，Actions 自动编译（`.github/workflows/firmware.yml`）
- [x] 三个产物都编译成功：`nexus42_left`（带 ZMK Studio）、`nexus42_right`、`settings_reset`，3 / 3，用时 3 分 58 秒

### 2. 下单 PCB（嘉立创）⬅ 下一步
- [ ] 左右两半各一个订单：上传 `pcb/fab/<left|right>/gerbers.zip`，PCB 2 层、1.6mm、数量 5、过孔盖油
- [ ] SMT：经济型，**贴装面选底面（Bottom）**，贴 2 片；BOM 传 `bom.csv`，坐标传 `cpl.csv`
- [ ] **在贴片预览里看角度**：元件和焊盘方向一致就对；如果所有元件都歪了约 20°，换成 `cpl_alt_unmirrored.csv`
      （嘉立创没有公开背面元件的角度规则，这一步只能看预览确认）
- [ ] 逐项看预览（详见 `pcb/README.md`）：二极管色带和丝印竖线同一侧（**最重要**）、热插拔座两个孔对上、
      XIAO 的 USB 朝板外、电池座和开关朝向
- [ ] 顺手把“左右拼一块板”也报个价，对比一下（预计只省约 $22，可能被多设计费抵消）
- 预估：每半边约 $67（5 片板、贴 2 片），左右合计约 $135，可以装两把；国内站一般更便宜

### 3. 打印外壳
- [ ] 先打轴孔测试条 `case/output/corne/switch_fit_test.stl`（13.9 / 14.0 / 14.1mm），选最合适的孔径，
      改 `case/nexus_case.py` 里的 `SWITCH_HOLE` 后重新生成
- [ ] 打印 `case/output/nexus/`：`top_*`（定位板那面贴平台，不用支撑）、`bottom_*`、可选侧翻底座 `tent6_*` / `tent10_*`（填充 10–15%）

### 4. 采购
| 东西 | 数量 | 备注 |
|---|---|---|
| MX 青轴 | 45 左右 | 热插拔，三脚或五脚都行 |
| 键帽 | 42 个 1u | 拇指键也是 1u |
| 锂电池 301230（3×12×30mm，约 110mAh），JST-PH 2.0 插头 | 2 | **插头线序没有统一标准**，到货先对照板子丝印 + / −，反了会烧 XIAO |
| M2×8 自攻螺丝 | 10 | 每边 5 颗 |
| 防滑脚垫 | 若干 | |
| （装软件）Rectangle | | 免费，系统层的窗口分屏用 |

### 5. 组装和第一次上电
- [ ] 插电池前再核对一次极性（红线对 +）
- [ ] 刷固件：USB 接上，快速按两下 XIAO 复位键（底板开窗处，用牙签），把 `.uf2` 拖进出现的 U 盘
- [ ] Mac 蓝牙配对 `nexus42`，用键盘测试网页逐个测 42 个键
- [ ] 实测项：蓝牙信号距离、电源开关哪边是开、USB 插头能否插到底、立柱能否穿过 PCB 孔、轴孔松紧
- [ ] 打字实测：快速点 ⇪ 切中英 20 次每次都切；单点左 ⇧ 切中英；右上角 ⌫ 按住能连删；
      快速打一段英文 + 一段拼音（数字选字）+ 一段代码（括号符号），看有没有误切层
- [ ] 充电：开关拨到开、插 USB-C，XIAO 窗口里红灯亮；充满后灯灭

### 以后可选
- [ ] 接收器模式（第三块 XIAO 插在 Mac 上当“2.4G”接收器）：需要在固件里加一个 dongle 配置
- [ ] 快速点 ⇪ 偶尔不切中英的话：把 ⇪ 改成“每次按下至少保持一小段时间”的宏（macOS 可能会忽略特别短的 Caps Lock）
- [ ] home row mods（本行字母兼做修饰键）：生成器里删掉了，想要再加回来
- [ ] 第二版 PCB：根据实际手感调错位、角度、拇指位置（改 `ergogen/config.yaml` 后整条流水线重跑）

---

## 已经完成并用代码验证的

| 部分 | 验证 |
|---|---|
| PCB 设计（`pcb/`） | `verify.py` 20 项独立检查：短路、断路、线宽、间距、板边距离、MX 孔位、二极管极性、XIAO 引脚（对照 Zephyr 官方定义）、电池极性（Seeed 官方封装 + 原理图符号 + 规格书三处印证）、丝印标记等 |
| 生产文件（`pcb/fab/`） | `make_fab.py`：按 CPL 摆放立创封装与设计偏差 0.0001mm；Gerber 用 gerbonara 读回，孔数、外形、钢网开口一致；钢网旋转开口改写为多边形 |
| KiCad 导出（`pcb/fab/lceda/`） | `verify_kicad_export.py`：元件、焊盘、孔、过孔、板框与设计一致（可导入立创 EDA；KiCad 9 格式，立创是否支持未确认） |
| 外壳（`case/nexus_case.py`） | 元件高度取自 3D 模型实测（XIAO 4.46mm 来自 Seeed 官方 STEP，电池座 5.5mm）；元件下方留空 ≥ 0.3mm、立柱不碰元件、电池上方间隙、开口穿透等 |
| 固件（`firmware/gen_zmk.py`） | 6 层 × 42 键；键码都在 ZMK v0.3 定义里；**PCB → 固件端到端**：按实际连线反推，42 个位置都对应正确的物理按键；设备树用 Zephyr dtlib 解析通过；双功能键/组合键的属性对照 ZMK v0.3 官方定义；⇪、左 ⇧、Esc 是普通键（Rime / Vim）；95 个可打印字符都能打出来 |
| 文档站（`docs/`） | `gen_assets.py`：英文键位图无漏翻；3D 模型里外壳和 PCB 轮廓 IoU 0.98、21 个轴孔与键帽位置 / 角度偏差 0；`check_site.py`：中英 8 / 8 页对应、站内链接和资源全部存在、英文页正文无中文 |

---

## 目录

```
ergogen/config.yaml        按键布局（错位、旋转、拇指位置）——一切的源头
pcb/                       PCB（tscircuit，TypeScript）
  gen_layout.py            由 ergogen 坐标生成 PCB 布局数据
  index.circuit.tsx        左半电路；right.circuit.tsx 右半
  verify.py                20 项独立验证
  make_fab.py              生成嘉立创文件 + 验算
  fab/                     下单文件（gerbers.zip / bom.csv / cpl.csv）和 KiCad 导出
  README.md                下单清单和剩余风险
case/
  nexus_case.py            无线版外壳 + 侧翻底座（当前使用）
  output/nexus/            STL
firmware/
  gen_zmk.py               生成 ZMK 配置 + 检查（改键改这里的 KEYMAP）
  zmk-config/              推到 GitHub 编译的 ZMK 配置
docs/                      文档站（Hugo，中英双语，不依赖外部主题）
  gen_assets.py            生成键位图、图片、3D 模型（GLB）+ 检查
  check_site.py            构建后检查：中英页面对应、站内链接、英文页无中文
  content/                 页面（*.zh.md / *.en.md）
vendor/                    参考资料（Corne 官方文件、Seeed 封装/模型、ZMK 头文件等）
tools/                     KiCad 文件解析等小工具
```

**旧方案留档**（不再使用）：`case/build.py` + `build.sh`（第一版测试定位板）、`case/corne_case.py` + `build_corne.sh`（Corne v4 外壳）。

## 改了布局后整条流水线重跑

```bash
cd ~/Nexus/keyboard
npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug
.venv/bin/python pcb/gen_layout.py
(cd pcb && PATH=$PWD/node_modules/.bin:$PATH npx tsci build index.circuit.tsx && npx tsci build right.circuit.tsx)
.venv/bin/python pcb/verify.py pcb/dist/index/circuit.json left
.venv/bin/python pcb/verify.py pcb/dist/right/circuit.json right
PATH=$PWD/pcb/node_modules/.bin:$PATH .venv/bin/python pcb/make_fab.py
(cd case && ../.venv/bin/python nexus_case.py)
.venv/bin/python firmware/gen_zmk.py
.venv/bin/keymap -c firmware/keymap_drawer.yaml parse -z firmware/zmk-config/boards/shields/nexus42/nexus42.keymap > firmware/keymap.yaml
.venv/bin/python docs/gen_assets.py
hugo -s docs && .venv/bin/python docs/check_site.py
```

任何一步出现 FAIL 都先别下单。

## 环境

全部装在项目目录内，没有动系统：`.venv/`（Python：shapely、manifold3d、trimesh、gerbonara、devicetree、keymap-drawer 等）、
`node_modules/`（ergogen）、`pcb/node_modules/`（tscircuit、bun）。没有安装 KiCad。
文档站用 Homebrew 里已有的 Hugo；3D 查看器 `<model-viewer>`（v4.4.0，Apache-2.0）放在 `docs/static/vendor/`。

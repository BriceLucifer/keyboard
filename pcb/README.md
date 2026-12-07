# nexus42 无线分体键盘 PCB（v0.1）

每半边：21 键 MX 热插拔 + Seeed XIAO nRF52840（蓝牙，带充电）+ 锂电池座 + 电源开关。
所有元件都在 PCB 背面，由嘉立创单面贴片，**你只需要插轴、装外壳**。

## 文件

| 用途 | 左半 | 右半 |
|---|---|---|
| PCB 下单（Gerber + 钻孔） | `fab/left/gerbers.zip` | `fab/right/gerbers.zip` |
| SMT 贴片 BOM | `fab/left/bom.csv` | `fab/right/bom.csv` |
| SMT 贴片坐标（默认，背面角度镜像） | `fab/left/cpl.csv` | `fab/right/cpl.csv` |
| SMT 贴片坐标（备用，不镜像） | `fab/left/cpl_alt_unmirrored.csv` | `fab/right/cpl_alt_unmirrored.csv` |
| 验算记录 | `fab/left/check.txt` | `fab/right/check.txt` |
| 预览图 | `fab/left/preview.png` | `fab/right/preview.png` |

## 重新生成（改了布局或电路之后）

```bash
cd ~/Nexus/keyboard
npx ergogen ergogen/config.yaml -o ergogen/output --clean --debug   # 按键坐标
.venv/bin/python pcb/gen_layout.py                                   # PCB 布局数据
cd pcb && PATH=$PWD/node_modules/.bin:$PATH
npx tsci build index.circuit.tsx && npx tsci build right.circuit.tsx # 布线
cd .. && .venv/bin/python pcb/verify.py pcb/dist/index/circuit.json left
.venv/bin/python pcb/verify.py pcb/dist/right/circuit.json right     # 20 项独立验证
PATH=$PWD/pcb/node_modules/.bin:$PATH .venv/bin/python pcb/make_fab.py  # 生产文件 + 验算
```

任何一项 FAIL 都不要下单。

## 已经用代码验算过的（每次重新生成都会再跑）

- 无短路、无断路（从铜皮几何重新计算连通性，不依赖 tscircuit 的检查）
- 线宽 ≥ 0.2mm，过孔 0.3/0.6mm，铜皮间距 ≥ 0.2mm，离板边 ≥ 0.3mm，离非金属化孔 ≥ 0.2mm
- MX 轴 5 个孔与标准孔位一致（对照 Ergogen mx 封装）
- 二极管极性：1 脚负极接行线（嘉立创 C81598 定义），丝印负极竖线在负极一侧
- XIAO 22 个焊盘与 **Seeed 官方 KiCad 封装** 逐个对照（偏差 ≤ 0.018mm）；
  电池正极/地焊盘与 **Seeed 官方原理图符号**（19 = VBAT，20 = GND）一致；
  D0–D10 的 GPIO 与 **Zephyr 官方板级定义** 一致
- 电池通路：电池+ → 开关 → XIAO VBAT，丝印 +/− 与接线一致
- 贴片坐标：把立创封装按 cpl.csv 放回去，焊盘与设计偏差 0.0001mm
- Gerber 用独立库 gerbonara 读回：外形、孔数、过孔数、钢网开口数一致；钢网的旋转开口
  已改写为多边形（不依赖较新的 `%LR` 指令），且每个开口都在焊盘内
- USB 口伸出板边 0.57mm，电源开关拨杆伸出板边 0.83mm（由 3D 模型实测尺寸推算）

## 嘉立创下单设置

- PCB：2 层，FR-4，1.6mm，数量 5，阻焊颜色随意，过孔盖油（tented）
- SMT：经济型，**贴装面选「底面 / Bottom」**，贴装数量 2
- 左右两半是两个独立的订单（或同一购物车里两项）

## 下单时必须在嘉立创「贴片预览」里亲眼确认的（代码无法验证的部分）

**背面元件的角度约定，嘉立创没有公开文档。** `cpl.csv` 按 KiCad 生态三个常用嘉立创导出工具
（Bouni/kicad-jlcpcb-tools、Fabrication-Toolkit、KiBot）的做法把背面角度镜像（左半 10°、右半 350°）；
tscircuit 自带的坐标文件在这一点上有已知问题（tscircuit/circuit-json-to-pnp-csv#41），不要用。

**先做这个判断（不用付款，上传后就能预览）：** 板子整体转了 10°，所以

- 元件和焊盘方向一致 → 坐标文件对了，继续检查下面 5 项；
- 所有背面元件都比焊盘**歪了约 20°** → 删掉坐标文件，换成 `cpl_alt_unmirrored.csv` 重新上传。

然后逐项确认：

1. **二极管 D1–D21**：元件的负极色带要和 PCB 丝印上的竖线在同一侧。**最重要**，反了整把键盘不能用。
2. **热插拔座 SK1–SK21**：座子的两个圆孔要对上 PCB 上的两个 3mm 圆孔。
3. **XIAO（U1）**：USB 口朝外，对着板边。
4. **电池座 J1**：插口朝向 XIAO 的反方向（朝拇指区）。
5. **开关 SW1**：拨杆朝外，对着板边。

不对的话，在预览页里旋转该元件（通常是 180°）再确认；拿不准就勾选「人工确认贴片」，
嘉立创工程师会发图让你确认。

## 其他剩余风险（第一版只能实物验证）

- **电池插头极性**：JST-PH 没有统一的线序标准，买来的电池先对照丝印 + / −（红线应在 + 侧），
  反了的话用镊子挑出端子换位，或买「XIAO/Adafruit 线序」的电池。插反会烧 XIAO。
- **蓝牙信号**：XIAO 倒装在主板背面，天线下方已禁止走线，但实际距离需要实测。
- **开关的 ON 方向**：拨到哪一边是开，装好后用电表或直接试一下。
- 固件（ZMK）和配套外壳还要按这块板做，见项目根目录后续更新。

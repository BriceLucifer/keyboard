/**
 * 无线分体键盘（左半）— XIAO nRF52840 + MX 热插拔 + 锂电池
 *
 * 全部元件都在 PCB 背面（嘉立创单面贴片）：热插拔座、二极管、XIAO、电池座、电源开关。
 * 正面只有轴插进来，所以不用焊接。
 *
 * 矩阵：4 行 × 6 列，COL2ROW（电流：列 → 轴 → 二极管 → 行）
 *   列 COL0..COL5 = XIAO D0..D5（外侧小指 → 内侧食指）
 *   行 ROW0..ROW3 = XIAO D7..D10（上排、本行、下排、拇指）
 *   D6 空闲
 *
 * 按键坐标来自 ../ergogen/config.yaml，运行 gen_layout.py 生成 layout.generated.ts。
 */
import { layout } from "./layout.generated"
import { XiaoNrf52840 } from "./imports/XiaoNrf52840"
import { MxHotswap as HotswapSocket } from "./imports/MxHotswap"
import { S2B_PH_SM4_TB_LF__SN_ as BatteryConnector } from "./imports/exact/imports/S2B_PH_SM4_TB_LF__SN_"
import { MSK12C02 as SlideSwitch } from "./imports/exact/imports/MSK12C02"
import { A_1N4148W as Diode1N4148W } from "./imports/exact/imports/A_1N4148W"

type Side = "left" | "right"

const COL_PINS = ["D0", "D1", "D2", "D3", "D4", "D5"] as const
const ROW_PINS = ["D7", "D8", "D9", "D10"] as const

// MX 轴的孔（轴中心为原点，y 朝上）：中心 4mm、定位柱 1.75mm、两个引脚孔 3mm
const MX_HOLES: [number, number, number][] = [
  [0, 0, 4],
  [-5.08, 0, 1.75],
  [5.08, 0, 1.75],
  [-3.81, 2.54, 3],
  [2.54, 5.08, 3],
]
const HOLE_KEEPOUT = 0.35

const rot = (v: { x: number; y: number }, deg: number) => {
  const a = (deg * Math.PI) / 180
  return { x: v.x * Math.cos(a) - v.y * Math.sin(a), y: v.x * Math.sin(a) + v.y * Math.cos(a) }
}
const at = (p: { x: number; y: number; r: number }, off: { x: number; y: number }) => {
  const o = rot(off, p.r)
  return { x: p.x + o.x, y: p.y + o.y }
}

const Key = ({ k, i }: { k: (typeof layout)["left"]["keys"][number]; i: number }) => {
  const n = i + 1
  const sock = at(k, layout.socketOffset)
  const diode = at(k, layout.diodeOffset)
  return (
    <>
      {/* 轴的中心孔和定位柱孔在 MxHotswap 封装里；孔周围 0.35mm 禁布（tscircuit 的孔间距规则不管过孔） */}
      {MX_HOLES.map(([hx, hy, d], j) => {
        const p = at(k, { x: hx, y: hy })
        return (
          <keepout
            key={j}
            shape="circle"
            radius={d / 2 + HOLE_KEEPOUT}
            pcbX={p.x}
            pcbY={p.y}
            layers={["top", "bottom"]}
            allowPlacements
          />
        )
      })}
      <HotswapSocket name={`SK${n}`} layer="bottom" pcbX={sock.x} pcbY={sock.y} pcbRotation={k.r} />
      {/* 1N4148W (C81598)：1 脚 = 负极，用嘉立创自己的封装，避免极性贴反 */}
      <Diode1N4148W name={`D${n}`} layer="bottom" pcbX={diode.x} pcbY={diode.y} pcbRotation={k.r} />
      <trace from={`.SK${n} > .pin1`} to={`net.COL${k.col}`} />
      <trace from={`.SK${n} > .pin2`} to={`.D${n} > .anode`} />
      <trace from={`.D${n} > .cathode`} to={`net.ROW${k.row}`} />
    </>
  )
}

export const KeyboardHalf = ({ side }: { side: Side }) => {
  const L = layout[side]
  const x = L.xiao
  const antenna = at(x, { x: 0, y: -7.75 }) // XIAO 远离 USB 的一端，下面不走线
  return (
    <board
      outline={L.outline as any}
      layers={2}
      title={`kb-${side}`}
      /* 嘉立创两层板常规工艺（留余量）：线宽/线距 ≥ 0.127mm，过孔孔径 ≥ 0.3mm、外径 ≥ 0.5mm */
      nominalTraceWidth="0.25mm"
      minTraceWidth="0.2mm"
      minViaHoleDiameter="0.3mm"
      minViaPadDiameter="0.6mm"
      pcbStyle={{ viaHoleDiameter: "0.3mm", viaPadDiameter: "0.6mm" }}
      minTraceToPadEdgeClearance="0.2mm"
      minTraceToHoleEdgeClearance="0.3mm"
      minBoardEdgeClearance="0.4mm"
    >
      {L.keys.map((k, i) => (
        <Key key={k.name} k={k} i={i} />
      ))}

      {/* 主控 */}
      <XiaoNrf52840 name="U1" layer="bottom" allowOffBoard pcbX={x.x} pcbY={x.y} pcbRotation={x.r} />
      {COL_PINS.map((pin, c) => (
        <trace key={pin} from={`.U1 > .${pin}`} to={`net.COL${c}`} />
      ))}
      {ROW_PINS.map((pin, r) => (
        <trace key={pin} from={`.U1 > .${pin}`} to={`net.ROW${r}`} />
      ))}
      <trace from=".U1 > .GND1" to="net.GND" />
      <trace from=".U1 > .GND2" to="net.GND" />
      <keepout
        shape="rect"
        pcbX={antenna.x}
        pcbY={antenna.y}
        width="13mm"
        height="5.5mm"
        layers={["top", "bottom"]}
        allowPlacements
        excludeRefs={[".U1"]}
      />

      {/* 电源：电池 → 开关 → XIAO 的 BAT+ 焊盘（XIAO 自带充电） */}
      <BatteryConnector
        name="J1"
        layer="bottom"
        pcbX={L.battery.x}
        pcbY={L.battery.y}
        pcbRotation={L.battery.r}
      />
      <SlideSwitch
        name="SW1"
        layer="bottom"
        allowOffBoard
        pcbX={L.power_switch.x}
        pcbY={L.power_switch.y}
        pcbRotation={L.power_switch.r}
      />
      <trace from=".J1 > .pin1" to=".SW1 > .pin2" width="0.4mm" />
      <trace from=".SW1 > .pin1" to=".U1 > .BAT_POS" width="0.4mm" />
      <trace from=".J1 > .pin2" to="net.GND" width="0.4mm" />

      {/* 背面丝印：电池极性（背面元件 x 镜像：J1 的 1 脚局部 (-1, 2.825) → (+1, 2.825)） */}
      {(() => {
        const plus = at(L.battery, { x: 1.0, y: 6.0 })
        const minus = at(L.battery, { x: -1.0, y: 6.0 })
        const lbl = at(L.battery, { x: 0, y: -6.2 })
        return (
          <>
            <silkscreentext text="+" layer="bottom" fontSize="1.5mm" pcbX={plus.x} pcbY={plus.y} />
            <silkscreentext text="-" layer="bottom" fontSize="1.5mm" pcbX={minus.x} pcbY={minus.y} />
            <silkscreentext text="BAT" layer="bottom" fontSize="1.2mm" pcbX={lbl.x} pcbY={lbl.y} pcbRotation={L.battery.r} />
          </>
        )
      })()}
      <silkscreentext
        text={`nexus42 ${side === "left" ? "L" : "R"} v0.1`}
        layer="bottom"
        fontSize="1.5mm"
        pcbX={at(L.xiao, { x: 0, y: -16 }).x}
        pcbY={at(L.xiao, { x: 0, y: -16 }).y}
        pcbRotation={L.xiao.r}
      />

      {/* 外壳立柱孔（立柱外径 4.4mm） */}
      {L.holes.map((h, i) => (
        <hole key={i} diameter="5mm" pcbX={h.x} pcbY={h.y} />
      ))}
      {L.holes.map((h, i) => (
        <keepout key={`hk${i}`} shape="circle" radius={2.5 + HOLE_KEEPOUT} pcbX={h.x} pcbY={h.y} layers={["top", "bottom"]} />
      ))}
    </board>
  )
}

export default () => <KeyboardHalf side="left" />

import type { ChipProps } from "@tscircuit/props"

const pinLabels = {
  pin1: ["P0_02","A0","D0"],
  pin2: ["P0_03","A1","D1"],
  pin3: ["P0_28","A2","D2"],
  pin4: ["P0_29","A3","D3"],
  pin5: ["P0_04","SDA","A4","D4"],
  pin6: ["P0_05","SCL","A5","D5"],
  pin7: ["P1_11","TX","D6"],
  pin8: ["P1_12","RX","D7"],
  pin9: ["P1_13","SCK","D8"],
  pin10: ["P1_14","MISO","D9"],
  pin11: ["P1_15","MOSI","D10"],
  pin12: ["3V3"],
  pin13: ["GND1"],
  pin14: ["5V"],
  pin15: ["NFC1"],
  pin16: ["NFC2"],
  pin17: ["BAT_POS"],
  pin18: ["GND2"],
  pin19: ["TP1"],
  pin20: ["TP2"],
  pin21: ["TP3"],
  pin22: ["TP5"]
} as const

const pinAttributes = {
  pin13: {requiresGround: true},
  pin18: {requiresGround: true}
} as const

/** Seeed XIAO nRF52840（C17209540）。焊盘由立创多边形换成同尺寸矩形（自动布线对多边形焊盘会把线收窄）。 */
export const XiaoNrf52840 = (props: ChipProps<typeof pinLabels>) => {
  return (
    <chip
      pinLabels={pinLabels}
      pinAttributes={pinAttributes}
      supplierPartNumbers={{
  "jlcpcb": [
    "C17209540"
  ]
}}
      manufacturerPartNumber="102010448"
      footprint={<footprint>
        <smtpad portHints={["pin16"]} pcbX="5.6876mm" pcbY="-8.6973mm" width="1.0160mm" height="2.0320mm" shape="rect" />
<smtpad portHints={["pin15"]} pcbX="3.7826mm" pcbY="-8.6973mm" width="1.0160mm" height="2.0320mm" shape="rect" />
<smtpad portHints={["pin14"]} pcbX="8.0825mm" pcbY="8.1525mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin13"]} pcbX="8.0825mm" pcbY="5.6125mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin12"]} pcbX="8.0825mm" pcbY="3.0725mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin11"]} pcbX="8.0825mm" pcbY="0.5327mm" width="2.7498mm" height="2.0002mm" shape="rect" />
<smtpad portHints={["pin10"]} pcbX="8.0825mm" pcbY="-2.0072mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin9"]} pcbX="8.0825mm" pcbY="-4.5472mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin8"]} pcbX="8.0825mm" pcbY="-7.0872mm" width="2.7498mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin1"]} pcbX="-8.0824mm" pcbY="8.1525mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin2"]} pcbX="-8.0824mm" pcbY="5.6125mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin3"]} pcbX="-8.0824mm" pcbY="3.0725mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin4"]} pcbX="-8.0824mm" pcbY="0.5327mm" width="2.7501mm" height="2.0002mm" shape="rect" />
<smtpad portHints={["pin5"]} pcbX="-8.0824mm" pcbY="-2.0072mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin6"]} pcbX="-8.0824mm" pcbY="-4.5472mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin7"]} pcbX="-8.0824mm" pcbY="-7.0872mm" width="2.7501mm" height="2.0000mm" shape="rect" />
<smtpad portHints={["pin19"]} pcbX="1.2426mm" pcbY="6.5426mm" width="1.2540mm" height="1.2615mm" shape="rect" />
<smtpad portHints={["pin21"]} pcbX="1.2426mm" pcbY="9.0826mm" width="1.2540mm" height="1.2615mm" shape="rect" />
<smtpad portHints={["pin22"]} pcbX="-1.2974mm" pcbY="9.0826mm" width="1.2540mm" height="1.2615mm" shape="rect" />
<smtpad portHints={["pin20"]} pcbX="-1.2974mm" pcbY="6.5426mm" width="1.2540mm" height="1.2615mm" shape="rect" />
<smtpad portHints={["pin18"]} pcbX="-4.4725mm" pcbY="2.7326mm" width="2.0320mm" height="1.0160mm" shape="rect" />
<smtpad portHints={["pin17"]} pcbX="-4.4725mm" pcbY="0.8276mm" width="2.0320mm" height="1.0160mm" shape="rect" />
<silkscreenpath route={[{"x":-4.517390000000205,"y":12.456566399999929},{"x":-4.517390000000205,"y":11.032591599999932}]} />
<silkscreenpath route={[{"x":4.477511999999933,"y":12.456566399999929},{"x":4.477511999999933,"y":11.032591599999932}]} />
<silkscreenpath route={[{"x":-4.517390000000205,"y":12.456566399999929},{"x":4.477511999999933,"y":12.456566399999929}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":11.032591599999932},{"x":-8.917990800000211,"y":11.032591599999932}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":9.383674400000132},{"x":-8.917990800000211,"y":11.031575599999996}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":6.8436744000000544},{"x":-8.917990800000211,"y":6.921398400000044}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":4.303674399999977},{"x":-8.917990800000211,"y":4.38139840000008}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":1.7639283999999407},{"x":-8.917990800000211,"y":1.8413984000000028}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":-0.776071600000023},{"x":-8.917990800000211,"y":-0.6986016000000745}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":-3.3160715999999866},{"x":-8.917990800000211,"y":-3.238347600000111}]} />
<silkscreenpath route={[{"x":-8.917990800000211,"y":-5.856071600000064},{"x":-8.917990800000211,"y":-5.778347599999961}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":-8.318347600000038},{"x":8.88197359999981,"y":-9.968382399999996},{"x":-8.917990800000211,"y":-9.968382399999996},{"x":-8.917990800000211,"y":-8.318347600000038}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":-5.778347599999961},{"x":8.88197359999981,"y":-5.856071600000064}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":-3.238347600000111},{"x":8.88197359999981,"y":-3.3160715999999866}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":-0.6986016000000745},{"x":8.88197359999981,"y":-0.776071600000023}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":1.8413984000000028},{"x":8.88197359999981,"y":1.7639283999999407}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":4.38139840000008},{"x":8.88197359999981,"y":4.303674399999977}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":6.921398400000044},{"x":8.88197359999981,"y":6.8436744000000544}]} />
<silkscreenpath route={[{"x":8.88197359999981,"y":11.032591599999932},{"x":8.88197359999981,"y":9.383674400000132}]} />
<silkscreencircle pcbX="-10.1930708mm" pcbY="9.0795602mm" radius="0.199898mm" />
<silkscreentext text="{NAME}" pcbX="-0.4704588mm" pcbY="13.4674122mm" anchorAlignment="center" fontSize="1mm" />
<fabricationnotepath route={[{"x":-4.517415400000118,"y":12.456642599999896},{"x":4.477486599999793,"y":12.456642599999896},{"x":4.477486599999793,"y":5.104612599999996},{"x":-4.521479400000089,"y":5.104612599999996},{"x":-4.521479400000089,"y":12.457658600000059}]} strokeWidth="0.254mm" />
<fabricationnotepath route={[{"x":-2.5674320000000534,"y":5.907684399999994},{"x":2.512567999999874,"y":5.907684399999994},{"x":2.512567999999874,"y":10.352684400000044},{"x":-2.5674320000000534,"y":10.352684400000044},{"x":-2.5674320000000534,"y":5.907684399999994}]} strokeWidth="0mm" isFilled hasStroke={false} />
<fabricationnotepath route={[{"x":-3.329431999999997,"y":0.19268440000007558},{"x":-3.329431999999997,"y":3.36768440000003},{"x":-5.615432000000055,"y":3.36768440000003},{"x":-5.615432000000055,"y":0.19268440000007558},{"x":-3.329431999999997,"y":0.19268440000007558}]} strokeWidth="0mm" isFilled hasStroke={false} />
<fabricationnotepath route={[{"x":3.4015679999999975,"y":8.447684400000071},{"x":5.1795680000000175,"y":8.447684400000071},{"x":5.1795680000000175,"y":11.114684400000101},{"x":3.4015679999999975,"y":11.114684400000101},{"x":3.4015679999999975,"y":8.447684400000071}]} strokeWidth="0mm" isFilled hasStroke={false} />
<fabricationnotepath route={[{"x":3.4015679999999975,"y":4.383684399999993},{"x":5.1795680000000175,"y":4.383684399999993},{"x":5.1795680000000175,"y":7.050684400000023},{"x":3.4015679999999975,"y":7.050684400000023},{"x":3.4015679999999975,"y":4.383684399999993}]} strokeWidth="0mm" isFilled hasStroke={false} />
<fabricationnotepath route={[{"x":-5.23443199999997,"y":4.383684399999993},{"x":-3.4564319999999498,"y":4.383684399999993},{"x":-3.4564319999999498,"y":7.050684400000023},{"x":-5.23443199999997,"y":7.050684400000023},{"x":-5.23443199999997,"y":4.383684399999993}]} strokeWidth="0mm" isFilled hasStroke={false} />
<fabricationnotepath route={[{"x":-5.23443199999997,"y":8.447684400000071},{"x":-3.4564319999999498,"y":8.447684400000071},{"x":-3.4564319999999498,"y":11.114684400000101},{"x":-5.23443199999997,"y":11.114684400000101},{"x":-5.23443199999997,"y":8.447684400000071}]} strokeWidth="0mm" isFilled hasStroke={false} />
<courtyardoutline outline={[{"x":-10.651858800000014,"y":12.717412200000126},{"x":9.71094119999998,"y":12.717412200000126},{"x":9.71094119999998,"y":-10.210787800000048},{"x":-10.651858800000014,"y":-10.210787800000048},{"x":-10.651858800000014,"y":12.717412200000126}]} />
      </footprint>}
      
      {...props}
    />
  )
}
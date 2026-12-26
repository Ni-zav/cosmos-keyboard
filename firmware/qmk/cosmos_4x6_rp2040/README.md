# Provisional QMK Firmware — Cosmos `4×6 + 4` Wired Split (`2× RP2040-Zero`)

> **Status: PROVISIONAL (uncompiled / untested on physical matrix).** Verify your physical diode orientation (`COL2ROW`) and 3-wire split pinout (`5V`, `GND`, `GP0`) before flashing and connecting both halves.

## Pin Assignment (Long Sides Only — Rear Row `GP9–GP13` Untouched)

| Function | Pins (same on both halves) |
|---|---|
| Half-duplex split serial (PIO0) | `GP0` |
| Matrix rows (`5`: rows `0–3` fingers, row `4` thumbs) | `GP1, GP2, GP3, GP4, GP5` |
| Matrix columns (`6`: cols `0–5`) | `GP6, GP7, GP8, GP14, GP15, GP26` |
| Free GPIOs (future trackball / encoder) | `GP27, GP28, GP29` |
| Rear keepout (do not solder for Cosmos holder clearance) | `GP9–GP13` |

## Compile & Flash Workflow (macOS Apple Silicon)

1. Install QMK CLI once (`brew install qmk/qmk/qmk && qmk setup`).
2. Copy or symlink this folder into `~/qmk_firmware/keyboards/handwired/cosmos_4x6_rp2040`:
   ```sh
   ln -s "$(pwd)/firmware/qmk/cosmos_4x6_rp2040" "$HOME/qmk_firmware/keyboards/handwired/cosmos_4x6_rp2040"
   ```
3. **Flash Left half (Master):** hold `BOOT` on Left `RP2040-Zero`, plug USB-C in (`/Volumes/RPI-RP2` mounts), then run:
   ```sh
   qmk flash -kb handwired/cosmos_4x6_rp2040 -km default -bl uf2-split-left
   ```
4. **Flash Right half (Slave):** unplug Left, hold `BOOT` on Right `RP2040-Zero`, plug USB-C in, then run:
   ```sh
   qmk flash -kb handwired/cosmos_4x6_rp2040 -km default -bl uf2-split-right
   ```
5. **Test one half alone first** (shorting any `Row` pin to any `Col` pin with tweezers through a `1N4148` diode should type the mapped key!). Only connect the 3-wire split cable (`5V`, `GND`, `GP0`) with USB unplugged, and **never plug USB into both halves simultaneously**.

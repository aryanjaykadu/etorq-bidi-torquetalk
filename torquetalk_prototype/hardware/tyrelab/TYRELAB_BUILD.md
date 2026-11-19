# TyreLab: desktop rig build guide
**The tyre that talks, and the motor that listens, on your desk.**

A BLDC-driven test wheel with a cast **TreadCode** tread rolls on a motor-driven drum (the "road"). An ESP32 runs everything on the device:
- **FOC motor control** (SimpleFOC, current mode)
- **TreadCode decoding** from an accelerometer
- **GripPing** grip probing
- **Grip-Aware Regen**
- A **phone dashboard**

> **Status:** CAD, molds and firmware are done. The firmware compiles for the ESP32 (78% flash), and the decoder and GripPing are cross-checked against the Python reference. **Nothing is printed, cast or flashed yet.** Prices are rough Indian retail, approximate only.

![rig](out/tyrelab_render.png)

---

## 1. Parts list (~₹9,000–13,000)
| Part | Spec | ≈ ₹ |
|---|---|---|
| ESP32 DevKitC | ESP32-WROOM-32 | 450 |
| BLDC test-wheel motor | GBM5208-class gimbal motor, 11 pole pairs, hollow shaft | 2,200 |
| FOC driver with current sense | SimpleFOCShield v2 (inline current sense) or equivalent DRV8313 + INA240 | 1,800 |
| Magnetic encoder | AS5600 board + diametric magnet | 250 |
| Accelerometer | ADXL345 breakout (SPI) | 300 |
| Drum motor | JGB37-520 12 V 30:1 gearmotor with hall encoder | 900 |
| Drum motor driver | BTS7960 43 A H-bridge | 450 |
| Bearings / shafts | 2 × 608ZZ, 8 mm steel shaft 150 mm, M3/M5 hardware | 400 |
| Power | 12 V 5 A adapter | 500 |
| Casting rubber | RTV-2 silicone or PU rubber, Shore 60–70A, 500 g | 900 |
| Filament | PETG 1 kg (rig) + PLA 250 g (molds) | 1,400 |
| Road surfaces | P80 + P120 sandpaper, PTFE tape (low-grip strip), spray bottle | 200 |
| Dead weight | 3 kg (sets about 30 N contact load) | – |

## 2. Print (files in `out/print/`)
| Part | Settings |
|---|---|
| `base_plate.stl` | 320 × 200 mm: print in 4 tiles or use 12 mm plywood with the same hole pattern |
| `drum.stl` | PETG, 5 walls, 40% gyroid. Wrap the surface with P120 sandpaper |
| `drum_motor_mount.stl`, `bearing_pillar.stl` | PETG, 6 walls |
| `pivot_posts.stl`, `swing_arm.stl`, `swing_arm_R.stl` | PETG, 6 walls, 50% infill (the arms carry the dead weight) |
| `motor_plate.stl`, `adxl345_pad.stl` | PETG |

`rig_assembly.step` opens in SolidWorks or Fusion to check fits before printing.

## 3. Cast the TreadCode wheels (files in `out/molds/`)
Three wheels make the demo:

| Wheel | Mold | What the rig should read |
|---|---|---|
| **Tyre #3, new** | `mold_tyre3_new_{a,b}.stl` | "Tyre #3 · new tread" |
| **Tyre #3, 50% worn** (the emerging grooves are molded open) | `mold_tyre3_worn50_{a,b}.stl` | "Tyre #3 · ≥50% worn" |
| **Tyre #7, new** | `mold_tyre7_new_{a,b}.stl` | "Tyre #7 · new tread" |

1. Print the mold halves in PLA at 0.12 mm layers, and the hub (`hub.stl`) in PETG.
2. Bolt the two halves together (M3), coat with mold release, and set the hub on the centring boss.
3. Mix the rubber, degas if you can, and pour slowly down one side. Cure for 24 h, then split the mold.

Each wheel's grooves are a different pitch sequence. That sequence **is** the barcode.

## 4. Wiring
| From | To ESP32 |
|---|---|
| FOC driver PWM A/B/C, enable | GPIO 25 / 26 / 27, 14 |
| FOC driver current sense A/B | GPIO 36 / 39 |
| AS5600 SDA/SCL (magnet on the wheel hub centre) | GPIO 21 / 22 |
| ADXL345 CS/SCK/MISO/MOSI (on `adxl345_pad`, on the swing arm) | GPIO 5 / 18 / 19 / 23 |
| BTS7960 RPWM/LPWM | GPIO 32 / 33 |
| Drum encoder A/B | GPIO 34 / 35 |
| Status LED (low grip) | GPIO 2 |

All grounds are common. The 12 V supply feeds both drivers, and the ESP32 runs from USB or a 5 V buck.

## 5. Firmware
```bash
cd hardware && python make_passport_header.py
```
That regenerates the codebook, ping table and passport headers and syncs them into `firmware_esp32/TyreLab/`. Then:
```bash
arduino-cli lib install "Simple FOC"
```
```bash
arduino-cli compile --fqbn esp32:esp32:esp32 firmware_esp32/TyreLab
```
```bash
arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 firmware_esp32/TyreLab
```
**Gotcha:** if your Documents folder path contains non-ASCII characters, point arduino-cli at a plain folder first, or the ESP32 toolchain can't find libraries:
```bash
arduino-cli config set directories.user C:\ArduinoCLI
```

### Serial commands (115200 baud)
| Command | Action |
|---|---|
| `s2.0` | Drum surface to 2.0 m/s |
| `g` | GripPing on / off |
| `r` | Regen test: 0.25·Fz braking ramp for 3 s |
| `x` | Reset the TreadCode reader (do this after swapping wheels) |
| `c` | Print each ping's response R (used for calibration) |
| `?` | Status as JSON |

Phone dashboard: Wi-Fi **TyreLab** (password `etorq-bidi`) → http://192.168.4.1

## 6. Calibrate GripPing on the rig (once)
`firmware_esp32/TyreLab/pingtable_rig.h` ships with **placeholder** values. To calibrate:
1. **Measure μ** for each surface (dry P120, wet P120, PTFE tape, soapy PTFE). Lock the wheel, pull the swing arm along the drum with a force gauge, and divide by the 30 N load.
2. **Collect ping responses.** For each surface, set the drum to 1.0, 1.5, 2.0, 2.5 and 3.0 m/s, send `c`, and note the median R of about 10 pings.
3. **Fill in the table** (rows = speeds, columns = μ ascending), then rebuild and flash.

This is the same characterisation a tyre maker would do per SKU on a force & moment rig. It's what puts the "ping table" in the tyre passport.

## 7. The 90-second demo for judges
1. **"Which tyre is this?"** Fit tyre #3 and run the drum at 2 m/s. In about 5–10 s the phone shows **Tyre #3 · new tread**. There is no chip in the tyre: the barcode is the tread itself.
2. **Swap to the worn wheel**, send `x`, and the phone shows **Tyre #3 · ≥50% worn**: the hidden grooves opened and the barcode changed.
3. **Swap to tyre #7**, and it reads **Tyre #7**. A wheel with a random pattern is never accepted (the counterfeit test).
4. **"Wet road ahead"**: spray the PTFE strip. GripPing's μ estimate drops on the phone *while cruising*, before any braking.
5. **Regen test (`r`)**, first with GripPing off and then on. Off: the wheel skids briefly before the reactive guard catches it. On: braking starts within the measured grip and the slip stays low.

## 8. What the simulation predicts (from `validate_treadcode.py` and `validate_gripping.py`)
| Claim | Scooter-scale simulation |
|---|---|
| TreadCode ID + wear stage | 100% correct after 8 s at normal road noise; **0 wrong IDs accepted**; 16/16 counterfeits rejected |
| GripPing grip estimate | ±0.04 on wet surfaces, at speeds it wasn't calibrated at |
| Wet-marking stop, after one ping has landed | Peak slip **2.0%**, vs 7.7% reactive only, vs a locked wheel with no protection; 94% of the braking force kept |
| Ping feel | 0.09 g for 60 ms, 0.19 km/h speed ripple, every 0.5 s while cruising |

The rig's job is to measure these numbers on real rubber.

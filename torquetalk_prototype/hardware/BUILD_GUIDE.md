# Hardware build guide: E-TORQ BiDi + TorqueTalk
Two physical prototypes. Everything up to assembly is ready and checked on the PC: CAD files, molds, firmware, test scripts. **Nothing here has been built or flashed yet.** Prices are rough Indian retail (2026) and only approximate.

---

## Prototype A: tread-block test kit
**Goal:** re-measure the ANSYS result on a physical part. Directional blocks are much softer in regen than in drive; symmetric BiDi blocks are equal.

### Files (`specimens/out/`)
| File | What | How to make |
|---|---|---|
| `mold_ICE_5-20.stl`, `mold_BiDi_12.5-12.5.stl` | Open-top casting molds (tread faces down) | Print in PLA, 0.12 mm layers, 100% walls; sand the tread faces |
| `block_ICE_5-20.stl/.step`, `block_BiDi_12.5-12.5.stl/.step` | The specimens themselves (3 blocks, 20 mm wide, 5.5 mm tread on a 2 mm base) | **Cast** RTV-2 silicone or PU rubber, about Shore 60A, in the molds. *Alternative:* print directly in TPU 95A (stiffer than tread rubber; ratios still comparable) |
| `rig_base.stl` | Fixed base with a pocket for the specimen + 4 × M5 holes | PETG, 60% infill |
| `rig_road_plate.stl` | The "road": stick P120 sandpaper on the flat face; pull holes at both ends | PETG |

### Parts list (~₹4,000–6,000)
| Item | ≈ ₹ |
|---|---|
| RTV-2 silicone or PU rubber kit, Shore 50–60A, 500 g | 900 |
| PLA / PETG for molds and rig | 300 |
| P120 sandpaper, cyanoacrylate glue | 130 |
| Dial indicator 0–10 mm × 0.01 mm + magnetic base | 1,200 |
| Digital force gauge 50 N (or 0.01 kg hanging scale) | 400–3,000 |
| Dead weight: **22 kg** (→ 0.30 MPa on the 720 mm² block tops, recommended) or 7.3 kg (→ 0.10 MPa) | – |
| M5 bolts, M6 threaded rod + nut (pull screw), cord | 150 |

### Test procedure
1. **Prepare the specimen.** Cast it, cure for 24 h, glue its base into the rig pocket, and bolt the rig to a bench.
2. **Load the road.** Place the road plate (sandpaper down) on the block tops and add the weight: 22 kg recommended, 7.3 kg minimum.
3. **Set up the gauges.** Put the dial indicator against the plate's end face. Attach the force gauge to the pull cord on the **drive** side.
4. **Pull in drive.** Turn the screw slowly until the dial reads **0.30 mm** and record the force F. Release.
5. **Repeat** 3 times, then do the same from the **regen** side.
6. **Calculate** K = F / 0.30 mm for each direction, then the ratio K_regen / K_drive.
7. **Repeat** with the second specimen type.

**ANSYS predictions** for both loads are in the table at the end of this file.

The pass criteria are listed with the predictions table at the end of this file.

---

## Prototype B: TorqueTalk box (ESP32)
**Goal:** run the real TorqueTalk firmware on a microcontroller. First on the bench against the simulator (HIL), then on a scooter.

### Parts list (~₹2,300)
| Item | ≈ ₹ |
|---|---|
| ESP32 DevKitC (ESP32-WROOM-32) | 450 |
| ACS758LCB-100B bidirectional current sensor module (bench: ACS712-30A, ₹180) | 750 |
| US1881 / A3144 hall switch + 6 × 6×3 mm neodymium magnets | 160 |
| 9–90 V → 5 V DC-DC module (scooter battery to ESP32 VIN) | 350 |
| Resistors: 10k/20k (hall divider), 100k/4.3k (battery divider), 10k + 10 µF (PWM filter); 10k NTC | 80 |
| Perfboard, JST connectors, silicone wire, IP65 enclosure | 400 |
| USB cable | 100 |

### Wiring
See `wiring_diagram.png` and the pin list at the top of `firmware_esp32/TorqueTalk/TorqueTalk.ino`.
- **Rear wheel speed:** one hub-motor hall line → divider → GPIO34. Set `MOTOR_POLE_PAIRS` for the motor.
- **Front wheel speed:** hall switch facing 6 magnets on the front disc bolts → GPIO35.
- **Motor torque (incl. regen):** battery current (ACS758) → GPIO32, battery voltage divider → GPIO33. Torque = V·I·η/ω.
- **Ambient temperature:** 10k NTC → GPIO39.
- **Output:** GPIO25 PWM → RC filter → controller regen-limit input (or CAN on smart controllers). LED on GPIO2 = low grip.

### Firmware
```bash
python make_passport_header.py
```
That regenerates `passport.h` from `tyre_passport.json`, including the ANSYS stiffness curve. Then:
```bash
arduino-cli compile --fqbn esp32:esp32:esp32 firmware_esp32/TorqueTalk
```
```bash
arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 firmware_esp32/TorqueTalk
```
- `TT_MODE` defaults to **HIL**.
- For the scooter, compile with `--build-property "compiler.cpp.extra_flags=-DTT_MODE=2"`.

### Bench test first: hardware-in-the-loop
```bash
python hil/hil_test.py COM5
```
The PC simulates the scooter and tyre physics, and the **real ESP32** makes the decisions. It runs three checks:
1. Open-loop regen replay must match the reference.
2. A closed-loop wet-marking stop must **not** lock the wheel.
3. A per-ride stiffness estimate must match.

The script was self-tested with `--fake`, which uses a software stand-in for the board: all three pass.

### On the scooter (only after HIL passes)
1. Mount the box and wire the sensors. Leave the controller's regen input **unconnected** at first: logging only.
2. Ride and check on the phone (Wi-Fi `TorqueTalk` → http://192.168.4.1) that the speeds and torque look sensible.
3. Connect the regen-limit output, and test only on a closed course at low speed.

**Safety:** this is a research prototype. Never test on public roads. Keep the original braking system untouched.

---

## Verification status (on this PC)
| Item | Status |
|---|---|
| Specimen / mold / rig CAD | Generated (CadQuery → STL/STEP) |
| C++ firmware core vs Python reference | **PASS**: identical regen decisions, per-ride stiffness and wear stages (`pc_check/replay_cpp.cpp`, MSVC) |
| ESP32 firmware compile | **PASS**: arduino-cli + esp32 core 3.3.12. HIL build 32% flash / 9% RAM; vehicle build (Wi-Fi dashboard) 72% flash / 14% RAM. Flashable binaries in `firmware_esp32/build_vehicle/` |
| HIL script | **PASS** in `--fake` mode; needs a real board for the real test |
| Physical build / measurements | **Not done**: needs the parts above |

---

## ANSYS predictions for the lab rig (`fea/run_study_lab.py`, ANSYS Student 2026 R1)
The FEA models half the width (symmetry), so full-specimen values are **2×** the values below. "Drive" means pulling the road plate **towards the 20° (steep-buttress) wall side** of the directional specimen.

| Specimen | Contact pressure (load) | K drive | K regen | regen / drive | Force at 0.30 mm, full specimen (drive / regen) |
|---|---|---|---|---|---|
| Directional 5°/20° | 0.10 MPa (7.3 kg) | 59.6 N/mm | 55.2 N/mm | **0.93** | 35.7 N / 33.1 N |
| BiDi 12.5°/12.5° | 0.10 MPa (7.3 kg) | 57.0 N/mm | 57.0 N/mm | **1.00** | 34.2 N / 34.2 N |
| Directional 5°/20° | 0.30 MPa (22 kg) | 64.2 N/mm | 51.5 N/mm | **0.80** | 38.5 N / 30.9 N |
| BiDi 12.5°/12.5° | 0.30 MPa (22 kg) | 57.5 N/mm | 57.5 N/mm | **1.00** | 34.5 N / 34.5 N |

- **Use 22 kg if the rig can take it.** The asymmetry grows with load: about a 7.6 N difference at 22 kg, compared with about 2.6 N at 7.3 kg.
- **Pass criteria:**
  - Directional: regen/drive clearly below 1 (about 0.80 at 22 kg, about 0.93 at 7.3 kg).
  - BiDi: within ±5% of 1.00.
- **Absolute forces** scale with your rubber's stiffness: Shore 60A silicone is softer than the modelled tread compound (G ≈ 1.3 MPa). Compare the **ratios**.

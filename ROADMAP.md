# Eurogrip Equa: road to the ultimate version

Where the project really stands, and everything left to turn a validated design into a product. Names follow [BRAND.md](BRAND.md).

## Where it stands today

| Done and verified | Not done |
|---|---|
| Tyre design: CoolCore, Balance Tread, Spine, cost (₹930) and compliance mapping | No tyre has been molded or tested |
| ANSYS tread-block study (46 solves): regen ÷ drive stiffness 0.80 → 1.00 | Only a static block model; no rolling-tyre FEA |
| Signature and Feel: simulated, ported to C++ and Rust, cross-checked against Python | All sensor data is synthetic; no real rubber, motor or road data yet |
| Equa Lab rig: CAD, printable parts, molds, BOM, firmware that compiles | Rig not built, so nothing measured yet |
| Slide, script, package, animations, README | No prior-art search, no trademark clearance |
| Real motor-current study (Paderborn data): current 76 % vs vibration 99 % | No data from a real hub motor with a tyre yet |
| Virtual Equa Lab: firmware-in-the-loop, virtual ping-table calibration, Feel filter fix | Physical rig calibration still needed |
| **Sensorless Signature** (read from motor v_q): simulated, C++ port cross-checked, running on Equa Lab firmware | The real motor signal-to-noise is unknown (estimate −15 to −30 dB; it works down to about −10 to −15 dB) |
| **Signature Clip** (BLE reader) firmware + enclosure CAD, and the **Equa app** with demo replays | Clip not built; app's Bluetooth path not tested against real hardware |

**In one line:** the digital side is finished and checked; the physical side has not started.

---

## Phase 1: prove it on real rubber (4–6 weeks, about ₹15–20k)

1. **Build Equa Lab** from [TYRELAB_BUILD.md](torquetalk_prototype/hardware/tyrelab/TYRELAB_BUILD.md): print the parts, cast three Signature wheels (tyre #3 new, tyre #3 50% worn, tyre #7), wire the ESP32.
2. **Measure Signature for real**: read rate vs read time, wrong-ID rate, and how the wear-stage flip shows up on cast PU and silicone.
3. **Calibrate Feel**: fill `pingtable_rig.h` from measured slip on dry, wet and PTFE drum surfaces; compare against the simulated table.
4. **Publish the gap**: a "simulation vs rig" chart for every headline number. Judges trust a measured 1.8% more than a simulated 2.0%.

## Phase 2: prove it on a scooter (2–3 months)

5. **Equa Box on a real scooter**: an ESP32 + accelerometer on the swing-arm, reading wheel speed from the hub-motor hall sensors. Signature first (read-only, safe).
6. **Feel through the controller**: needs a CAN or UART torque-offset hook on the motor controller. Start with an open controller (VESC-class) on a test bench, then a partner OEM.
7. **Signature from the motor** (built: `sensorless.py`, `useMotorSignal()`): the simulation and on-device code are done. **Measure the real v_q signal-to-noise** on Equa Lab with the A/B report (`v` command). Above about −10 dB, Equa Sense needs **zero added hardware**. Below it, try longer reads, combining reads across rides (align by the 23 possible hall offsets), or higher-rate current sampling.
8. **Rider perception study**: blind rides to set the Feel ping amplitude below what riders notice (target: <5% notice rate).

## Phase 3: engineering depth

9. **Full-tyre FEA** (built: `tyre_fea/`, [ENGINEERING.md](torquetalk_prototype/ENGINEERING.md)). Inflation, footprint, rolling resistance, thermal, force–slip and wear are done for baseline and Equa. **Next:**
   - pressure sweep (done: **2.0 bar** recommended, ride penalty +18 % → +6 %) and breaker / sidewall sweep (done: keep the 67 mm breaker; the last 6 % is a hub-motor unsprung-mass target of about −2.8 kg, not a tyre change);
   - a mesh-convergence study on slip stiffness (10–15 across meshes);
   - true steady-state rolling (Abaqus *STEADY STATE TRANSPORT).
10. **Thermal FEA** (built): crown 61 → 51 °C on a hub-motor rim. **Next:** validate with a thermocouple tyre on Equa Drum.
10b. **Multibody weave/wobble** model of the scooter with the FEA tyre (lateral and camber stiffness still to compute).
11. **Compound lab**: Mooney, RPA and DMA (tan δ at 0 °C and 60 °C) on the rice-husk silica blend; abrasion (DIN 53516). These replace the literature data in `tyre_fea/materials.py`, and the rheometer t90 replaces the values in `manufacturing/cure.py`. The cure needs a package or mold-temperature trial, because the surface reaches 3.7× t90.
12. **Signature robustness**: codebook size vs speed range, retreads, stones in grooves, mixed-tyre fleets.

## Phase 4: product and business

13. **Equa app** (first version built: Bluetooth reading + Passport view): next, add Passport QR scanning, grip history and warranty registration from the Signature read.
14. **Fleet dashboard**: for rental and delivery fleets: tyre authenticity, wear forecasts, wet-grip events by street.
15. **OEM integration kit**: a C library + Rust crate for motor-controller vendors, with a reference integration and test vectors (the existing cross-check files).
16. **Pilot molding**: one 90/90-12 mold with the Signature pitch sequence, a 200-tyre pilot batch, then ECE R75 / IS 15627 type tests at an accredited lab.

## Phase 5: protect it

17. **Prior-art search** (patents and papers) on pitch-sequence identification and torque-pulse grip estimation. Until then, every claim stays "to our knowledge".
18. **Provisional patent** in India on the strongest claim found to be novel (likely the wear-changing pitch code).
19. **Trademark clearance** for Equa, Signature and Feel in Nice classes 12 and 9.

---

## New hardware worth building

| Build | What it proves | Rough cost |
|---|---|---|
| **Equa Lab** (designed, ready) | Signature and Feel on real rubber | ₹12–15k |
| **Instrumented wheel**: a scooter wheel with a strain-gauge hub and IMU, logging to SD | Real road data for Signature and Feel | ₹8–10k |
| **Mini force & moment rig**: a load cell + slip-angle stage on the Equa Lab drum | Measures the slip curve directly, to calibrate Feel | ₹6–8k |
| **Equa Drum** (designed: `machine/`): Ø1.7 m endurance drum, 130 km/h, 3 kN | ECE R75-style endurance, plus the thermal FEA check | ₹6–9 lakh (fabricated) |
| **Tread-block shear tester**: a linear actuator + load cell on cast blocks | Checks the ANSYS 0.80 → 1.00 result physically | ₹5–7k |
| **Signature Clip** (designed, firmware compiles): XIAO ESP32-S3 + ADXL345 + rim magnet, BLE to the Equa app | A demo any judge can hold: clip it on, read the tyre | ₹1.4k |
| **Wet-regen demo track**: a short treadmill belt with a "painted line" wet section | Live side-by-side: locked wheel vs Feel-protected wheel | ₹10k+ |

**If there is only time for one:** build Equa Lab (it also settles the motor-only question), then the Signature Clip. Together they turn "validated in simulation" into "watch it read this tyre".

# E-TORQ BiDi + TorqueTalk™: engineering prototype
**Eurogrip TORQ Challenge 4.0 · Case Study 2**

Everything here runs on this PC. It is **digital, not physical hardware**: CAD, ANSYS FEA, a physics simulator, firmware, and a live dashboard.

| Part | Tool on this PC | Where |
|---|---|---|
| **Tyre CAD** (90/90-12, BiDi tread, rim + hub motor) | CadQuery / OpenCascade → STEP (opens in SolidWorks, Fusion 360, SpaceClaim) | `cad/build_tyre.py` → `cad/out/ETORQ_BiDi_90-90-12.step` |
| **Renders** | Blender 5.1 (Cycles, GPU), scripted | `cad/render.py` → `cad/out/render_*.png` |
| **Tread FEA** | **ANSYS Mechanical APDL, Student 2026 R1**, batch | `fea/tread_fea.py` (mesh + APDL deck), `fea/run_study*.py`, `fea/analyse.py` → `fea/fea_*.png`, `fea/fea_summary.json` |
| **Tyre passport** | — | `tyre_passport.json`, including the **ANSYS-measured stiffness-vs-wear curve** |
| **Physics + firmware reference** | Python | `torquetalk/physics.py`, `torquetalk/firmware.py` |
| **On-device firmware** | Rust `#![no_std]`, f32, no heap, zero dependencies (680-byte state) | `firmware_rs/src/lib.rs`; cross-check `firmware_rs/src/bin/replay.rs` |
| **Validation** | Python | `run_validation.py` → `results/` |
| **Live demo** | Single offline HTML | `dashboard/TorqueTalk_Live.html` |
| **Hardware kit** (build-ready) | CadQuery specimens/molds/rig · C++ core (MSVC cross-check PASS) · ESP32 firmware (arduino-cli compile PASS) · HIL test | `hardware/BUILD_GUIDE.md` |

## Run
```bash
python run_validation.py
```
```bash
python build_dashboard.py
```
```bash
cd firmware_rs && cargo run --release --bin replay -- ../results/rust_check ../tyre_passport.json
```
```bash
cd fea && python run_study.py && python analyse.py
```
The FEA study is about 75 min on ANSYS Student, which runs one job at a time and uses 4 cores.

```bash
cd cad && .venv/Scripts/python build_tyre.py
```

## ANSYS results: what the FEA confirmed and what it changed
**Model:** a row of 3 tread blocks on a base layer, Mooney-Rivlin rubber (G ≈ 1.3 MPa), about 24k nodes, NLGEOM. A rigid road (μ 1.0, 0.3 MPa) is sheared ±0.3 mm. 46 solves in total.

| Question | Result |
|---|---|
| Directional block (5°/20° walls): regen vs drive stiffness | **0.80**: real regen weakness, confirmed |
| + double chamfers / + tie-bars | still **0.80**: they **don't** fix it |
| Wall-draft sweep 8/16 · 10/14 · 12.5/12.5 | **0.89 · 0.94 · 1.00**: **symmetric walls are the fix** |
| Sipes, hidden sipe, tie-bars, emerging groove as wear "code steps" | **< 1% effect or smooth**: designed steps **disproved** |
| Stiffness vs wear | Tread-block stiffness rises **2.6×** new → worn, so tyre slip stiffness **~1.5×**. This is the wear signature TorqueTalk now reads |

## Validation (simulation, using the ANSYS curve)
- **Grip-Aware Regen, wet marking (μ 0.25), Sport regen at 50 km/h:**
  - Without TorqueTalk the rear wheel **locks**.
  - With TorqueTalk: detected in **36 ms**, peak slip 7.7%.
  - Across 20 surface × regen cases: wheel locks **7 → 0**, with **0** dry-road false triggers.
- **Wear, 6 independent 500-ride lives (18–40 °C, noisy sensors):**
  - Wear error **1.6–5.0%**.
  - Stage 1 read at 50–54% wear, Stage 2 at 75–79%.
  - **0** false stages and **0** false pressure alarms.
- **Slow puncture (100% → 70%):** alert at **16.9%** true loss (15.4% estimated), 49 s before the −20% mark.
- **Rust firmware:** all cross-checks pass. Its outputs are identical to the Python reference.

## Honest limits
- **The FEA is block-level, not a rolling tyre.** A full rolling-tyre model (Abaqus is the industry standard for that) is still to do.
- **Uniform road shear** under-represents the heel-and-toe differences between blocks inside a real contact patch.
- **The tread's share of total compliance** (0.5 assumed; 0.35–0.65 plausible) scales the wear curve. It must be measured per SKU on a force & moment rig.
- **Material constants** are typical values, not measured on Eurogrip compounds.
- **The live dashboard** uses a fast-forgetting estimator for demo speed. It reads about 5% low at high wear (Stage 2 shows above ~90% on the slider). The vehicle-mode estimator validated above doesn't have this lag.
- **No ARM build here.** The Rust core is `no_std`, but it hasn't been compiled for a microcontroller on this machine, because the target isn't installed. With rustup:
  ```bash
  rustup target add thumbv7em-none-eabihf
  ```
- **CAD detail:** the model still shows the original tie-bars, which ANSYS found make no difference. Its groove walls are vertical; the production design should use the symmetric 12.5° drafts.

# Equa: mechanical engineering evidence

The mechanical side of the project: a full-tyre FEA chain (A), plant engineering (B), vehicle dynamics (C) and a test machine (D). Every number here was computed in this repo, and the **claims audit** at the end says plainly which of our earlier claims held, which were corrected, and what still needs a lab.

> **Data caveat.** Rubber properties are literature-typical values for scooter-tyre compounds, not lab tests of our compounds. Cord stiffness is computed from dtex, ends per dm and cord modulus. The method and the baseline-vs-Equa comparison are the point. Absolute values need DMA, tensile and rheometer data.

## A. Full-tyre FEA chain ([`tyre_fea/`](tyre_fea))

A 3D 90/90-12 model is generated in Python and solved by **ANSYS Mechanical APDL** (Student 2026 R1) in batch:
- **Rubber:** SOLID185 with mixed u-P, Mooney-Rivlin, large deformation.
- **Cord plies:** SHELL181 membranes on the carcass and breaker surfaces, layered ±α, with the bias angle following the pantograph law (55° at the crown to 40° at the bead).
- **Bead:** clamped to the rim.
- **Road:** rigid, CONTA174/TARGE170 with μ = 1.
- **Load steps:** inflate → load → shear → unload shear → rated load.
- **Mesh and runtime:** half model, 5,980 nodes, 4,576 solids + 1,612 cord membranes, about 7.5 min per tyre.

![Full-tyre FEA](tyre_fea/out/A_full_tyre.png)

| | ICE baseline 54J (2 nylon plies) | **Equa 58J (Spine: + 2 aramid breaker plies)** |
|---|---|---|
| A1 cord ply EA | nylon 946 N/mm per ply | + aramid 7,422 N/mm per ply |
| A2 inflation (2.25 bar) | crown +1.82 mm, section width +0.82 mm | crown −0.24 mm (breaker holds the crown), width +1.82 mm |
| A3 vertical stiffness | 163 N/mm | **207 N/mm** |
| A3 deflection at working load 1305 N | 10.8 mm | 8.8 mm |
| A3 deflection at rated load | 15.4 mm at 2080 N (19.0 % of section height) | **14.0 mm at 2315 N (17.3 %)**¹ |
| A3 footprint at 1305 N | 116 × 47 mm, mean 0.26 MPa | 101 × 47 mm, mean 0.27 MPa |
| A3 max cord tension at rated load | carcass 13.6 N/cord (static SF 17) | carcass 15.5 N (SF 15), breaker 10.0 N (SF 56) |
| A4 rolling-resistance coefficient | 3.91 kg/t | **2.25 kg/t (−43 %)**; Spine alone −12 % |
| A5 crown temperature, EV hub motor, 50 km/h | 61 °C | **51 °C (−10 °C)** |
| A6 slip stiffness C_κ/F_z, drive / regen | 10.5 / 9.6 (regen ÷ drive 0.92) | 12.5 / 12.5 (**1.00**) |
| A7 tread life (EV duty, 50 % regen work) | 1.00 | **1.14×** |

¹ Equa's run reached 2,298 N; the last 0.7 % to 2,315 N is linear extrapolation.

**Checks:**
- The pressure integrated over the footprint matches the applied load within 2–3 %.
- Mean contact pressure (0.26–0.27 MPa) is close to the inflation pressure, as membrane theory predicts.

**How each result is computed:**
- **A4 (rolling resistance):** strain-amplitude method. Each element ring's deviatoric strain cycle in a co-rotating frame gives a loss of π·tanδ·G·|Δε|²·V per revolution. Tread and base carry about 75 % of the modelled loss. The absolute RRC is **low** (real scooter tyres are about 10–15 kg/t) because the smeared tread, groove edges, micro-slip and cord–rubber interfaces are not modelled. **Use the relative change.**
- **A5 (temperature):** axisymmetric ANSYS PLANE55 thermal model. Heat comes from the A4 losses at 50 km/h. The outside sees forced convection in 35 °C air, the inside air balances against the rim, and tanδ(T) and temperature are iterated to a fixed point. The hub motor's 75 °C rim visibly heats the bead (see `tyre_fea/out/A_thermal.png`).
- **A6 (force–slip):** the FE static longitudinal stiffness combined in series with the real block stiffness from the tread-block study, then the brush model C_κ = K_x·a and a Fiala force curve. The directional pattern's 0.80 block-level regen/drive ratio dilutes to **0.92** at full-tyre level, because the carcass is in series. C_κ/F_z is **mesh-sensitive**: 10–15 across our meshes, against the 14.0 assumed by Equa Sense. The Equa Lab rig measures it.
- **A7 (wear):** Archard / frictional energy (Fx²/C_κ per direction) times the most-loaded rib's pressure. Equa saves 25 % friction energy, but its crown-centred footprint raises the peak rib pressure from 1.26 to 1.38 of the mean, so the net gain is **+14 %**.

## B. Manufacturing ([`manufacturing/`](manufacturing/MANUFACTURING.md))

- **Signature vs mold accuracy:** groove-position error is not a limit; it reads even at σ = 3 mm. **Uneven shrinkage is the limit:** at 2 % with large groove errors it accepted 3 wrong wear stages, and at 4 % it refuses to read. **Spec: pitch ±0.5 mm and shrink non-uniformity ≤ 1 %**, which is normal practice at no extra cost.
- **Cure:** Equa needs **9.4 vs 8.3 min** in the press (slower silica cure, bead governs), so **−10 % press capacity**, about ₹8–10 per tyre. The surface reaches 3.7× t90, which is an overcure risk, so a cure package or mold-temperature trial is needed.

## C. Vehicle dynamics ([`vehicle/`](vehicle))

![Ride](vehicle/out/dynamics.png)

- **Wet regen:** at 0.15 g regen on a wet painted line, rear slip is **3.18 % → 2.43 % (−24 %)**. This is the Balance Tread benefit at full-tyre level.
- **Ride trade-off, mostly solved by pressure:** at 2.25 bar, Spine's stiffer carcass raises the dynamic tyre load on an ISO 8608 class C road from 0.31 to 0.37 of static (+18 %). An inflation-pressure sweep ([`tyre_fea/pressure_sweep.py`](tyre_fea/pressure_sweep.py), three more ANSYS solves) gives a **recommended rear pressure of 2.0 bar**:

  | Equa rear pressure | 2.25 bar | **2.0 bar** | 1.9 bar | 1.75 bar |
  |---|---|---|---|---|
  | Dynamic tyre load (baseline 0.309) | 0.365 (+18 %) | **0.328 (+6 %)** | 0.329 | 0.324 |
  | Deflection at 2315 N (limit = baseline's 15.4 mm at 2080 N) | 14.0 | **14.3 ✓** | 14.8 ✓ | 15.5 ✗ |
  | Rolling resistance vs baseline | −43 % | **−33 %** | −31 % | −25 % |
  | Crown temperature, hub motor | 51 °C | **54 °C** | 55 °C | 56 °C |

  Below 2.0 bar the vertical stiffness stops falling (174–178 N/mm), because the breaker structure sets the floor.

- **Structure sweep at 2.0 bar** ([`tyre_fea/breaker_sweep.py`](tyre_fea/breaker_sweep.py), four more ANSYS solves): neither structural lever closes the last 6 %.
  - A **narrower breaker** (58 or 47 mm instead of 67 mm) makes the ride *worse* (+11 %, +12 %). The crown gets rounder and stiffer near the working load, and load capacity drops.
  - A **25 % softer sidewall compound** changes vertical stiffness by only about 1.5 % (chord stiffness 186 → 183 N/mm). At a 75 °C hub-motor rim, the cords and the air carry the load, not the sidewall rubber.
  - **Verdict: keep the 67 mm breaker.** The remaining +6 % is the price of the aramid breaker carrying load index 58.

  ![Structure sweep](tyre_fea/out/breaker_sweep.png)

- **Vehicle-level closure** ([`vehicle/ride_closure.py`](vehicle/ride_closure.py)):
  - A **rear-shock retune can't close it:** the best spring/damper (20 kN/m, 1400 Ns/m) reaches 0.327 vs 0.309, though it brings comfort to within 1.5 % of the baseline.
  - **Unsprung mass is the real lever:** cutting **2.8 kg** from the hub-motor wheel (16 → 13.2 kg) matches the baseline exactly. That's a target for the OEM's motor and rim, not for the tyre.
  - **Perspective:** an EV on Equa at 2.0 bar (0.328) already holds rough roads **better than a petrol scooter on its normal tyre (0.343)**, whose engine is part of the swinging arm.

  ![Pressure sweep](tyre_fea/out/pressure_sweep.png)
- **Hub motors are not the worst case:** a petrol scooter's engine-swingarm unit (22 kg unsprung) is heavier than a hub-motor wheel (16 kg).
- **Stopping distances:** unchanged (25 m rear-only dry from 50 km/h, 3.8 m/s² MFDD), because they are grip-limited.
- **Not done:** weave and wobble need a multibody motorcycle model.

## D. Equa Drum: endurance tester ([`machine/`](machine/EQUA_DRUM.md))

![Equa Drum](machine/out/equa_drum_render.png)

- **Machine:** Ø1700 mm drum, 0–130 km/h, 0–3 kN, 11 kW drive.
- **Sizing:** 7.5 kW was found too small. The shaft is Ø60 C45 (ASME code). The UCP212 bearings last about 220,000 h, and the first critical speed is 5.3× the maximum speed.
- **Deliverables:** STEP assembly plus calculation sheet.

## E. Real data and the virtual rig

- **Real motor current** ([`realdata/`](realdata/README.md)): on Paderborn University's PMSM rig (real outer-ring bearing damage vs healthy, 160 files, train/test split by file), the vibration sensor separates the classes at **99 %**, motor current alone at **76 %**. Current reaches 85–90 % under load and is near chance unloaded. Consequence: the accelerometer is the primary Signature path, and motor-only Signature stays experimental.
- **Virtual Equa Lab** ([`hardware/virtual_lab/`](hardware/virtual_lab/README.md)): a firmware-in-the-loop twin of the rig that runs the real headers.
  - Signature reads a worn tyre in 2 s.
  - The rig's ping table is calibrated virtually, using the rig's own procedure.
  - Feel's wet grip error is 0.07.
  - The twin found that a single noisy ping could allow full regen on wet. The fix is the "quick to fear, slow to trust" filter in `gripping.h`/`gripping.py`; cross-check still passing.
  - Hard wet regen now peaks at **3.2 % slip vs 7.25 %** without Feel.

## Claims audit

| Earlier claim | Status | Evidence |
|---|---|---|
| Rolling resistance −18 % | **Supported, conservative** | FE hysteresis −43 % (tread and base dominated); unmodelled losses dilute it |
| Crown −10 °C | **Confirmed** | 61 → 51 °C on an EV hub motor at 2.25 bar; −7 °C at the recommended 2.0 bar (quoted on the slide) |
| Load index 54 → 58 | **Supported** | Less deflection (14.0 vs 15.4 mm) at 11 % more load; cord static SF ≥ 15 |
| Regen ÷ drive stiffness 0.80 → 1.00 | **Corrected** | 0.80 is block level; full tyre **0.92 → 1.00** |
| Tread life +20 % | **Corrected to +14 %** | Friction energy −25 %, but a higher peak rib pressure |
| ₹920 ex-factory (+12 %) | **Updated to ₹930 (+13.4 %)** | Cure −10 % press capacity; still under the 15 % guardrail |
| (new) ride | **Mostly solved** | +18 % at 2.25 bar → **+6 % at the recommended 2.0 bar**, keeping LI 58, RR −33 %, crown −7 °C. Breaker width and sidewall can't close the last 6 % (swept); 2.8 kg less hub-motor unsprung mass would. Already better than a petrol scooter's 0.343. |

## Reproduce

```bash
cd torquetalk_prototype
python -m tyre_fea.materials
python -m tyre_fea.run_all
python -m tyre_fea.pressure_sweep
python -m tyre_fea.breaker_sweep
python vehicle/ride_closure.py
python manufacturing/signature_tolerance.py
python manufacturing/cure.py
python vehicle/dynamics.py
cad/.venv/Scripts/python.exe machine/drum_tester.py
```

`tyre_fea.run_all` needs ANSYS Student 2026 R1, and solves only missing runs unless given `--force`.

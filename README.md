<div align="center">

<img src="torquetalk_prototype/docs/media/turntable.gif" alt="E-TORQ BiDi 90/90-12 turntable" width="760">

# E-TORQ BiDi&nbsp;+&nbsp;TorqueTalk™

### The first EV two-wheeler tyre built for launch **and** regen — and read by the scooter's own motor.

*Eurogrip TORQ Challenge 4.0 · Case Study 2 · Next-gen tyre technology for electric two-wheelers*

![License](https://img.shields.io/badge/license-MIT-FFC20E?style=flat-square&labelColor=0E1013)
![ANSYS](https://img.shields.io/badge/FEA-ANSYS%20MAPDL%202026%20R1-22C7E8?style=flat-square&labelColor=0E1013)
![Rust](https://img.shields.io/badge/firmware-Rust%20no__std-FFC20E?style=flat-square&labelColor=0E1013)
![ESP32](https://img.shields.io/badge/device-ESP32%20C%2B%2B-22C7E8?style=flat-square&labelColor=0E1013)
![CAD](https://img.shields.io/badge/CAD-CadQuery%20%E2%86%92%20STEP-FFC20E?style=flat-square&labelColor=0E1013)
![Status](https://img.shields.io/badge/status-validated%20in%20simulation-7A8491?style=flat-square&labelColor=0E1013)

</div>

---

## ⚡ The idea in 20 seconds

EV scooters hit their tyres in **both directions**: instant launch torque forwards, regenerative braking backwards, 2–4 times every kilometre, on the rear wheel only. Petrol-era tyres are designed for one direction. And every EV already carries a precision tyre sensor that nobody uses: **the motor**. It knows torque and wheel speed thousands of times a second.

| | Pillar | What it does | Evidence |
|---|---|---|---|
| ① | **CoolCore compound** | f-SSBR / NR / BR + 55 phr silica (½ from Indian rice husk), low-hysteresis base | −18% rolling resistance, ≈ +6% range (model) |
| ② | **BiDi Block tread** | Symmetric 12.5° block walls equalise launch and regen stiffness | **ANSYS: regen/drive 0.80 → 1.00** |
| ③ | **LoadLock carcass** | Nylon 6,6 + aramid-hybrid breaker | Load index 54 → 58 (+11%) |
| ④ | **TorqueTalk™** | The motor reads the tyre's slip-stiffness signature: wear, pressure, grip. **Zero sensors in the tyre** | **ANSYS: stiffness rises 1.5× with wear** · wear read to ±5% |

<div align="center">
<img src="torquetalk_prototype/docs/media/wet_regen.gif" alt="Wet-regen comparison animation" width="760">
<br><sub>Real simulation output: same wet painted marking, same Sport regen. Without TorqueTalk the rear wheel locks; with it, low grip is caught in ~36 ms and regen is eased.</sub>
</div>

---

## 🧭 How it fits together

```mermaid
flowchart LR
    subgraph TYRE["🛞 E-TORQ BiDi tyre (CAD + ANSYS)"]
        A["Symmetric-wall<br/>BiDi blocks"] --> B["Slip stiffness<br/>rises 1.5× with wear"]
    end
    subgraph EV["⚡ Existing EV sensors"]
        C["Motor torque"]
        D["Rear speed<br/>(hub hall)"]
        E["Front speed<br/>(ABS / hall)"]
    end
    B -. physics .-> F
    C --> F
    D --> F
    E --> F
    F["TorqueTalk core<br/>RLS slip-signature estimator<br/>Rust no_std · C++ ESP32"] --> G["Grip-Aware Regen<br/>(1 kHz)"]
    F --> H["Wear stage<br/>(per ride)"]
    F --> I["Pressure alert<br/>(no TPMS)"]
    J["📇 Tyre passport (QR)<br/>ANSYS stiffness curve"] --> F
    style TYRE fill:#171B21,stroke:#FFC20E,color:#F1F3F6
    style EV fill:#171B21,stroke:#7A8491,color:#F1F3F6
    style F fill:#0E1013,stroke:#22C7E8,color:#22C7E8
    style J fill:#171B21,stroke:#FFC20E,color:#FFC20E
```

---

## 📊 Results

<table>
<tr><td width="50%">

**ANSYS tread-block FEA** (our ANSYS Student 2026 R1, 46 nonlinear contact solves)

| Question | Answer |
|---|---|
| Directional block: regen vs drive | **0.80**: real weakness |
| + chamfers / + tie-bars | still 0.80: **no fix** |
| Symmetric 12.5° walls | **1.00** ✅ |
| Designed "wear-code steps" | **< 1% effect**: disproved, dropped |
| Stiffness vs wear | **2.6×** tread → **1.5×** tyre: the signature |

</td><td width="50%">

**TorqueTalk validation** (simulation, on the ANSYS curve)

| Test | Result |
|---|---|
| Wet regen, 20 surface × regen cases | wheel locks **7 → 0** |
| Dry-road false triggers | **0** |
| Wear reading, 6 × 500-ride lives | **1.6–5.0%** error |
| Stage 1 / Stage 2 read at | 50–54% / 75–79% wear |
| Slow puncture alert | at **17%** loss, no TPMS |
| Rust & C++ firmware vs Python | **bit-for-bit decisions ✅** |

</td></tr>
</table>

> **Honesty first:** ANSYS disproved our original "coded steps" idea. We published that, changed the design, and built TorqueTalk on what the FEA *did* find. See [the ANSYS evidence](Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md#section-4b-ansys-evidence-run-on-our-own-ansys-student-2026-r1).

---

## 🖼️ Gallery

<table>
<tr>
<td><img src="Eurogrip_ETORQ_BiDi_TorqueTalk_Slide.png" alt="Round 1 slide"><br><sub><b>Round 1 one-slide summary</b> (PowerPoint, 170 words)</sub></td>
<td><img src="torquetalk_prototype/cad/out/render_tread.png" alt="Tread close-up"><br><sub><b>Tread CAD render</b>: 34-pitch variable sequence, closed shoulders</sub></td>
</tr>
<tr>
<td><img src="torquetalk_prototype/fea/fea_D_wall_sweep.png" alt="Wall sweep"><br><sub><b>ANSYS</b>: symmetric walls equalise launch and regen</sub></td>
<td><img src="torquetalk_prototype/fea/fea_B_wear_code.png" alt="Wear signature"><br><sub><b>ANSYS</b>: tread stiffness vs wear, the signature the motor reads</sub></td>
</tr>
<tr>
<td><img src="torquetalk_prototype/results/2_tyre_life_wear_code.png" alt="Tyre life"><br><sub><b>500-ride tyre life</b>: motor's estimate vs the ANSYS signature</sub></td>
<td><img src="torquetalk_prototype/hardware/wiring_diagram.png" alt="Wiring"><br><sub><b>TorqueTalk box</b>: ESP32 wiring on an e-scooter</sub></td>
</tr>
</table>

---

## 🗂️ What's inside

| Folder / file | Contents |
|---|---|
| [`Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md`](Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md) | Full Round 1 package: brainstorm, engineering, cost (₹920 ex-factory, +12%), compliance (ECE R75, FMVSS 119, IS 15627, ISO 18164), ANSYS evidence, judge Q&A |
| `Eurogrip_ETORQ_BiDi_TorqueTalk_Slide.pptx` · `Video_Script_TorqueTalk.txt` | Round 1 deliverables: one slide (170 words) and a 2-min video script (254 words) |
| [`torquetalk_prototype/cad/`](torquetalk_prototype/cad) | Parametric tyre CAD (CadQuery → **STEP** for SolidWorks / Fusion), Blender renders and turntable |
| [`torquetalk_prototype/fea/`](torquetalk_prototype/fea) | ANSYS MAPDL model generator, study scripts, results and charts |
| [`torquetalk_prototype/torquetalk/`](torquetalk_prototype/torquetalk) | Physics simulator + firmware reference (Python) |
| [`torquetalk_prototype/firmware_rs/`](torquetalk_prototype/firmware_rs) | On-device firmware core in **Rust `no_std`** + cross-check |
| [`torquetalk_prototype/hardware/`](torquetalk_prototype/hardware) | **Build-ready hardware kit**: tread-block specimens, molds and rig (STL/STEP), **ESP32 firmware** (compiles), HIL test, wiring, parts lists → [BUILD_GUIDE](torquetalk_prototype/hardware/BUILD_GUIDE.md) |
| [`torquetalk_prototype/dashboard/TorqueTalk_Live.html`](torquetalk_prototype/dashboard/TorqueTalk_Live.html) | Interactive live demo: open offline in any browser |
| `make_background.py` · `build_slide_torquetalk.js` | Slide background and slide generator |

---

## 🚀 Quick start

```bash
# 1  validation suite (wet regen · tyre life · slow puncture) -> torquetalk_prototype/results/
cd torquetalk_prototype && python run_validation.py

# 2  live dashboard (then open dashboard/TorqueTalk_Live.html)
python build_dashboard.py

# 3  Rust no_std firmware cross-check
cd firmware_rs && cargo run --release --bin replay -- ../results/rust_check ../tyre_passport.json

# 4  ESP32 firmware (arduino-cli + esp32 core)
cd ../hardware && python make_passport_header.py
arduino-cli compile --fqbn esp32:esp32:esp32 firmware_esp32/TorqueTalk

# 5  ANSYS study (ANSYS Student, ~75 min) and tyre CAD
cd ../fea && python run_study.py && python analyse.py
cd ../cad && python build_tyre.py      # needs: pip install cadquery
```

---

## 🧪 Status

| Done ✅ | Not yet ⏳ |
|---|---|
| Concept, cost model, compliance mapping | Physical build of the specimens and the ESP32 box (kit is ready) |
| Tyre CAD (STEP) + renders + turntable | Rolling-tyre FEA (Abaqus-class) |
| ANSYS tread-block study (46 solves) | Tread-share-of-compliance measurement on a force & moment rig |
| Simulator + firmware (Python, Rust, C++) cross-checked | Prior-art search before any novelty / patent claim |
| ESP32 firmware compiles; HIL script self-tested | Testing on a real scooter (closed course only) |

---

<div align="center">

**MIT License**: see [LICENSE](LICENSE) · trademark notice in [NOTICE](NOTICE).
*Eurogrip is a trademark of TVS Srichakra Ltd. This is an independent student competition entry, not affiliated with or endorsed by TVS Srichakra.*

<sub>Built with Python · ANSYS MAPDL · CadQuery · Blender · Rust · C++ · ESP32 · PptxGenJS</sub>

</div>

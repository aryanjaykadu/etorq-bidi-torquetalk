<div align="center">

<img src="torquetalk_prototype/docs/media/turntable.gif" alt="E-TORQ BiDi 90/90-12 turntable" width="760">

# E-TORQ BiDi&nbsp;+&nbsp;TorqueTalk™

### The tyre talks. The motor listens.

*A two-wheeler EV tyre whose tread is a molded barcode the scooter's motor reads, and whose grip the motor measures with an imperceptible torque ping before the rider brakes. Zero electronics in the tyre.*

*Eurogrip TORQ Challenge 4.0 · Case Study 2*

![License](https://img.shields.io/badge/license-MIT-FFC20E?style=flat-square&labelColor=0E1013)
![ANSYS](https://img.shields.io/badge/FEA-ANSYS%20MAPDL%202026%20R1-22C7E8?style=flat-square&labelColor=0E1013)
![On-device](https://img.shields.io/badge/on--device-ESP32%20%C2%B7%20SimpleFOC%20%C2%B7%20Rust%20no__std-FFC20E?style=flat-square&labelColor=0E1013)
![CAD](https://img.shields.io/badge/CAD-CadQuery%20%E2%86%92%20STEP-22C7E8?style=flat-square&labelColor=0E1013)
![Status](https://img.shields.io/badge/status-validated%20in%20simulation%20%C2%B7%20rig%20ready%20to%20build-7A8491?style=flat-square&labelColor=0E1013)

</div>

---

## ⚡ The idea in 20 seconds

EV scooters brake through the **rear tyre** with regen, in **both directions** of torque, and on a wet painted line that tyre can lock without warning. Yet every EV already carries a precision instrument nobody uses for the tyre: **the motor**, which knows torque and wheel angle a thousand times a second.

| | Innovation | One line | Evidence |
|---|---|---|---|
| 🟡 | **TreadCode™** | The tread's noise-cancelling pitch sequence **is a barcode**. The motor reads the tyre's **identity and wear stage** from groove impacts, averaged by wheel angle. Hidden grooves open at 50% wear and **change the code**. | **0 wrong IDs** · 16/16 counterfeits rejected · 100% read in 8 s |
| 🔵 | **GripPing™** | While cruising, the motor fires an **imperceptible torque ping** and measures how the tyre slips, so it **knows the grip before you brake**. | μ ±0.04 on wet · wet-regen slip **7.7% → 2.0%** |
| ① | CoolCore compound | Silica / f-SSBR, half the silica from Indian rice husk | −18% rolling resistance |
| ② | BiDi Block tread | **Symmetric 12.5° block walls** | **ANSYS: regen/drive 0.80 → 1.00** |
| ③ | LoadLock carcass | Nylon 6,6 + aramid-hybrid breaker | LI 54 → 58 |
| 🛠️ | **TyreLab** | Desktop rig: a cast TreadCode wheel on a motorised drum, run by an ESP32 (FOC + TreadCode + GripPing) | Firmware compiles · CAD + molds ready |

<div align="center">
<img src="torquetalk_prototype/docs/media/treadcode.gif" alt="TreadCode being read" width="760">
<br><sub><b>TreadCode, read live</b> (real decoder, simulated stream with road noise and hub-motor hall sensors): as revolutions add up, tyre #3's barcode emerges from the noise and wins.</sub>
<br><br>
<img src="torquetalk_prototype/docs/media/wet_regen.gif" alt="Wet-regen comparison" width="760">
<br><sub><b>Wet painted marking + strong regen</b>: without protection the rear wheel locks; TorqueTalk keeps it rolling.</sub>
</div>

---

## 🧭 How it fits together

```mermaid
flowchart LR
    subgraph TYRE["🛞 E-TORQ BiDi tyre — no electronics"]
        A["TreadCode pitch sequence<br/>(molded barcode)"]
        B["Emerging grooves<br/>(code changes at 50% wear)"]
        C["Symmetric BiDi blocks<br/>(ANSYS-verified)"]
    end
    subgraph SENSE["⚡ Already on every EV"]
        M["Hub motor:<br/>torque + wheel angle"]
        V["Accelerometer /<br/>motor current"]
    end
    A --> V
    B --> V
    C -. grip .-> M
    V --> D["TreadCode decoder<br/>angle-domain averaging<br/>+ codebook match"]
    M --> P["GripPing<br/>torque ping → μ"]
    D --> O1["Tyre ID · genuine? · wear stage"]
    P --> O2["Regen starts inside<br/>the measured grip"]
    style TYRE fill:#171B21,stroke:#FFC20E,color:#F1F3F6
    style SENSE fill:#171B21,stroke:#7A8491,color:#F1F3F6
    style D fill:#0E1013,stroke:#FFC20E,color:#FFC20E
    style P fill:#0E1013,stroke:#22C7E8,color:#22C7E8
```

All of it runs **on-device** on an ESP32: C++ ports cross-checked against the Python reference, and a Rust `no_std` core for the motor-controller path.

---

## 🛠️ TyreLab: the desk rig

<div align="center"><img src="torquetalk_prototype/hardware/tyrelab/out/tyrelab_render.png" alt="TyreLab rig" width="760"></div>

The rig is a GBM5208 BLDC on SimpleFOC current control with an AS5600 angle sensor, driving a **cast TreadCode wheel** on a motor-driven drum with swappable dry / wet / PTFE surfaces. An ADXL345 reads at 3.2 kHz, and an ESP32 does everything else and serves a phone dashboard. Three split casting molds give the demo: **tyre #3 new · tyre #3 50% worn · tyre #7**. → [Build guide](torquetalk_prototype/hardware/tyrelab/TYRELAB_BUILD.md)

---

## 📊 Results

<table>
<tr><td width="50%">

**TreadCode / GripPing** (simulation, on-device verified)

| Test | Result |
|---|---|
| ID + wear stage, normal road, 8 s | **100%** |
| Wrong tyre IDs accepted | **0** |
| Counterfeit / unknown treads | **16/16 rejected** |
| Grip estimate on wet, unseen speeds | **±0.04** |
| Wet-regen peak slip | lock → 7.7% → **2.0%** |
| C++ vs Python (scores / torque) | ≤ 0.0004 / 5×10⁻⁶ N·m |

</td><td width="50%">

**ANSYS + TorqueTalk core**

| Test | Result |
|---|---|
| Directional block, regen vs drive | **0.80** |
| Symmetric 12.5° walls | **1.00** ✅ |
| Tread stiffness, new → worn | 2.6× (tyre ≈ 1.5×) |
| Wear reading, 6 × 500-ride lives | **1.6–5.0%** error |
| Wet regen, 20 cases | locks **7 → 0** |
| Slow puncture alert | at **17%** loss, no TPMS |

</td></tr>
</table>

> **Honesty first:** ANSYS **disproved** our first wear-code idea (stiffness steps under 1%). We kept that result, redesigned around it, and TreadCode now uses impact *geometry* instead. Everything here is **validated in simulation**; the TyreLab rig exists to measure it on real rubber.

---

## 🖼️ Gallery

<table>
<tr>
<td><img src="Eurogrip_ETORQ_BiDi_TorqueTalk_Slide.png" alt="Round 1 slide"><br><sub><b>Round 1 one-slide summary</b> (PowerPoint, 165 words)</sub></td>
<td><img src="torquetalk_prototype/results/4_treadcode.png" alt="TreadCode validation"><br><sub><b>TreadCode</b>: barcode, accuracy vs noise and read time, counterfeit rejection</sub></td>
</tr>
<tr>
<td><img src="torquetalk_prototype/results/5_gripping.png" alt="GripPing validation"><br><sub><b>GripPing</b>: grip measured before braking, peak slip vs timing</sub></td>
<td><img src="torquetalk_prototype/fea/fea_D_wall_sweep.png" alt="Wall sweep"><br><sub><b>ANSYS</b>: symmetric walls equalise launch and regen</sub></td>
</tr>
<tr>
<td><img src="torquetalk_prototype/cad/out/render_tread.png" alt="Tread"><br><sub><b>Tyre CAD</b>: 34-pitch tread (STEP for SolidWorks / Fusion)</sub></td>
<td><img src="torquetalk_prototype/hardware/wiring_diagram.png" alt="Wiring"><br><sub><b>Scooter box</b>: ESP32 wiring</sub></td>
</tr>
</table>

---

## 🗂️ What's inside

| Path | Contents |
|---|---|
| [`Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md`](Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md) | Full package: brainstorm, flagship (Section 0B), engineering, cost (₹920, +12%), compliance, ANSYS evidence, judge Q&A |
| `Eurogrip_ETORQ_BiDi_TorqueTalk_Slide.pptx` · `Video_Script_TorqueTalk.txt` | One slide (165 words) and the 2-min script (260 words) |
| [`torquetalk_prototype/torquetalk/`](torquetalk_prototype/torquetalk) | Python reference: physics, TorqueTalk core, **treadcode.py**, **gripping.py** |
| `torquetalk_prototype/validate_*.py`, `run_validation.py` | Validation suites → `results/` |
| [`torquetalk_prototype/fea/`](torquetalk_prototype/fea) | ANSYS MAPDL tread-block study (46 solves) |
| [`torquetalk_prototype/cad/`](torquetalk_prototype/cad) | Tyre CAD (STEP) + Blender renders |
| [`torquetalk_prototype/hardware/firmware_esp32/TyreLab/`](torquetalk_prototype/hardware/firmware_esp32/TyreLab) | **Rig firmware**: SimpleFOC + TreadCode + GripPing + phone dashboard (compiles) |
| [`torquetalk_prototype/hardware/tyrelab/`](torquetalk_prototype/hardware/tyrelab) | **Rig CAD**, printable parts, **casting molds**, build guide |
| `torquetalk_prototype/hardware/{firmware_esp32/TorqueTalk, pc_check, hil, specimens}` | Scooter box firmware, C++ cross-checks, HIL test, tread-block test kit |
| [`torquetalk_prototype/firmware_rs/`](torquetalk_prototype/firmware_rs) | Rust `no_std` TorqueTalk core |
| [`torquetalk_prototype/dashboard/TorqueTalk_Live.html`](torquetalk_prototype/dashboard/TorqueTalk_Live.html) | Interactive offline demo |

---

## 🚀 Quick start

```bash
cd torquetalk_prototype
python validate_treadcode.py
python validate_gripping.py
python run_validation.py

cd hardware && python make_passport_header.py
arduino-cli lib install "Simple FOC"
arduino-cli compile --fqbn esp32:esp32:esp32 firmware_esp32/TyreLab

cd pc_check && python export_flagship_check.py
cl /O2 /EHsc /std:c++17 replay_flagship.cpp && replay_flagship
```

- The first three commands are the TreadCode, GripPing and TorqueTalk simulations.
- `make_passport_header.py` regenerates the codebook, ping-table and passport headers.
- The last block is the on-device C++ vs Python cross-check, built with MSVC.

---

## 🧪 Status

| Done ✅ | Not yet ⏳ |
|---|---|
| TreadCode + GripPing: designed, simulated, on-device C++ verified | **Building TyreLab** and measuring on real rubber |
| TyreLab firmware compiles; CAD, molds and build guide ready | Calibrating the ping table on the rig, then per SKU |
| ANSYS study (46 solves) and redesign from it | Rolling-tyre FEA; GripPing rider-perception tuning |
| Tyre CAD, renders, animations, Round 1 slide + script | Prior-art search before any novelty / patent claim |

---

<div align="center">

**MIT License**: see [LICENSE](LICENSE) · trademark notice in [NOTICE](NOTICE).
*Eurogrip is a trademark of TVS Srichakra Ltd. This is an independent student competition entry, not affiliated with or endorsed by TVS Srichakra.*

</div>

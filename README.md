<div align="center">

<img src="torquetalk_prototype/docs/media/turntable.gif" alt="Eurogrip Equa 90/90-12 turntable" width="760">

# Eurogrip Equa

### Equal both ways. Feel the road before you brake.

*An EV two-wheeler tyre whose tread is a molded barcode the scooter's motor reads, and whose grip the motor measures with an imperceptible torque ping before the rider brakes. Zero electronics in the tyre.*

*Eurogrip TORQ Challenge 4.0 · Case Study 2* · **[📦 Submission pack](SUBMISSION/README.md)** · naming: [BRAND.md](BRAND.md) · what's next: [ROADMAP.md](ROADMAP.md)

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
| 🟣 | **Signature** <sub>(TreadCode)</sub> | The tread's noise-cancelling pitch sequence **is a barcode**. The motor reads the tyre's **identity and wear stage** from groove impacts, averaged by wheel angle. Hidden grooves open at 50% wear and **change the code**. | **0 wrong IDs** · 16/16 counterfeits rejected · 100% read in 8 s |
| 🩷 | **Feel** <sub>(GripPing)</sub> | While cruising, the motor fires an **imperceptible torque ping** and measures how the tyre slips, so it **knows the grip before you brake**. | μ ±0.04 on wet · wet-regen slip **7.7% → 2.0%** |
| 🍑 | **CoolCore** compound | Silica / f-SSBR, half the silica from Indian rice husk | −18% rolling resistance |
| 🌿 | **Balance Tread** <sub>(BiDi Block)</sub> | **Symmetric 12.5° block walls** | **ANSYS: regen/drive 0.80 → 1.00** (block); full tyre 0.92 → 1.00 |
| 🩵 | **Spine** <sub>(LoadLock carcass)</sub> | Nylon 6,6 + aramid-hybrid breaker | LI 54 → 58 |
| 🛠️ | **Equa Lab** <sub>(TyreLab)</sub> | Desktop rig: a cast Signature wheel on a motorised drum, run by an ESP32 (FOC + Signature + Feel) | Firmware compiles · CAD + molds ready |

<div align="center">
<img src="torquetalk_prototype/docs/media/treadcode.gif" alt="Signature being read" width="760">
<br><sub><b>Signature, read live</b> (real decoder, simulated stream with road noise and hub-motor hall sensors): as revolutions add up, tyre #3's barcode emerges from the noise and wins.</sub>
<br><br>
<img src="torquetalk_prototype/docs/media/wet_regen.gif" alt="Wet-regen comparison" width="760">
<br><sub><b>Wet painted marking + strong regen</b>: without protection the rear wheel locks; Equa Sense keeps it rolling.</sub>
</div>

---

## 🧭 How it fits together

```mermaid
flowchart LR
    subgraph TYRE["🛞 Eurogrip Equa tyre — no electronics"]
        A["Signature pitch sequence<br/>(molded barcode)"]
        B["Emerging grooves<br/>(code changes at 50% wear)"]
        C["Balance Tread<br/>(ANSYS-verified)"]
    end
    subgraph SENSE["⚡ Already on every EV"]
        M["Hub motor:<br/>torque + wheel angle"]
        V["Accelerometer /<br/>motor current"]
    end
    A --> V
    B --> V
    C -. grip .-> M
    V --> D["Signature decoder<br/>angle-domain averaging<br/>+ codebook match"]
    M --> P["Feel<br/>torque ping → μ"]
    D --> O1["Tyre ID · genuine? · wear stage"]
    P --> O2["Regen starts inside<br/>the measured grip"]
    style TYRE fill:#F8F5FF,stroke:#6C5CE7,color:#1D1D1F
    style SENSE fill:#F5F5F7,stroke:#8E8E93,color:#1D1D1F
    style D fill:#EFEBFF,stroke:#6C5CE7,color:#4B3CC4
    style P fill:#FFEAF3,stroke:#FF5FA2,color:#C2185B
```

All of it runs **on-device** on an ESP32: C++ ports cross-checked against the Python reference, and a Rust `no_std` core for the motor-controller path.

---

## 🧲 Zero added hardware: reading the tyre from the motor itself

The accelerometer was the last piece of added hardware. **Sensorless Signature** removes it. In a hub motor the tyre sits on the rotor, so every groove edge that hits the road nudges the rotor and ripples the back-EMF. The FOC current loop cancels that ripple by moving its voltage command **v_q**, which turns v_q into a built-in vibration sensor. The idea comes from motor-current signature analysis (MCSA), the standard way industrial drives detect bearing faults.

| | Result (simulation, [`validate_sensorless.py`](torquetalk_prototype/validate_sensorless.py)) |
|---|---|
| Input | FOC voltage command only, hub-motor halls for angle, with back-EMF, EMF harmonics and throttle transients |
| Chain | 2-stage band-pass → adaptive canceller for EMF harmonics → envelope → 30 ms gate after current steps → angle bins → notch all 23k orders → match |
| Read rate | **100 %** ID at ≥ −10 dB electrical SNR (16 s); ID at −15 dB in 64 s |
| Safety | **0 wrong reads accepted** · 12/12 counterfeits rejected |
| On-device | C++ `useMotorSignal()` in `treadcode.h`, matches Python ([cross-check](torquetalk_prototype/hardware/pc_check/replay_flagship.cpp)) |

**The open question is physical.** Our rough estimate puts a real hub motor at −15 to −30 dB, so the motor-only read is plausible but unproven. Equa Lab now runs both readers side by side (accelerometer and motor-only) to measure it.

<div align="center"><img src="torquetalk_prototype/results/6_sensorless.png" alt="Sensorless Signature validation" width="760"></div>

## 📱 Signature Clip + Equa app

For scooters whose controller we can't touch, the **Signature Clip** reads the tyre from outside: an ADXL345 and an XIAO ESP32-S3 on the swing-arm, plus one magnet on the rim for wheel angle, for about ₹1,375. It locks after two identical reads and sends the result over Bluetooth to the **Equa app**, a single-page phone web app (pastel glass, Web Bluetooth, dark mode) that shows the tyre's ID, wear stage and Passport, or "Not a genuine Equa tread". The app also replays real decoder runs, so it can be demoed without hardware.

- Clip firmware: [`firmware_esp32/SignatureClip/`](torquetalk_prototype/hardware/firmware_esp32/SignatureClip), which compiles for `XIAO_ESP32S3` · enclosure CAD + build guide: [`hardware/signature_clip/`](torquetalk_prototype/hardware/signature_clip/CLIP_BUILD.md)
- App: [`torquetalk_prototype/app/`](torquetalk_prototype/app); to run it: `python -m http.server 8765 --directory torquetalk_prototype/app`
- Validation ([`validate_clip.py`](torquetalk_prototype/validate_clip.py)): **100 %** ID + wear in 8 s at normal road noise, **0** wrong reads

## 🛠️ Equa Lab: the desk rig

<div align="center"><img src="torquetalk_prototype/hardware/tyrelab/out/tyrelab_render.png" alt="Equa Lab rig" width="760"></div>

The rig is a GBM5208 BLDC on SimpleFOC current control with an AS5600 angle sensor, driving a **cast Signature wheel** on a motor-driven drum with swappable dry / wet / PTFE surfaces. An ADXL345 reads at 3.2 kHz, and an ESP32 does everything else and serves a phone dashboard. Three split casting molds give the demo: **tyre #3 new · tyre #3 50% worn · tyre #7**. → [Build guide](torquetalk_prototype/hardware/tyrelab/TYRELAB_BUILD.md)

---

## 📊 Results

<table>
<tr><td width="50%">

**Signature · Feel** (simulation, on-device verified)

| Test | Result |
|---|---|
| ID + wear stage, normal road, 8 s | **100%** |
| Wrong tyre IDs accepted | **0** |
| Counterfeit / unknown treads | **16/16 rejected** |
| Grip estimate on wet, unseen speeds | **±0.04** |
| Wet-regen peak slip | lock → 7.7% → **2.0%** |
| C++ vs Python (scores / torque) | ≤ 0.0004 / 5×10⁻⁶ N·m |

</td><td width="50%">

**ANSYS + Equa Sense core**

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

> **Honesty first:** ANSYS **disproved** our first wear-code idea (stiffness steps under 1%). We kept that result, redesigned around it, and Signature now uses impact *geometry* instead. Everything here is **validated in simulation**; the Equa Lab rig exists to measure it on real rubber.

---

## ⚙️ Mechanical engineering: full-tyre FEA, plant, vehicle, test machine

A full 3D 90/90-12 model in **ANSYS MAPDL**: rubber solids, embedded bias cord plies with the pantograph angle, road contact, and the load sequence inflate → load → shear → rated load. It runs for the ICE baseline and for Equa, then feeds rolling resistance, an axisymmetric thermal model, the force–slip curves and wear. It also checks every earlier claim. → [ENGINEERING.md](torquetalk_prototype/ENGINEERING.md)

| Claim | Full-tyre result | Verdict |
|---|---|---|
| Rolling resistance −18 % | −43 % hysteresis (tread + base) | ✅ conservative |
| Crown −10 °C on a hub motor | 61 → 51 °C (2.25 bar); **−7 °C at the recommended 2.0 bar** | ✅ confirmed |
| Load index 54 → 58 | 14.0 mm at 2315 N vs 15.4 mm at 2080 N | ✅ supported |
| Regen ÷ drive 0.80 → 1.00 | full tyre **0.92** → 1.00 | ✏️ corrected |
| Tread life +20 % | **+14 %** | ✏️ corrected |
| Ride (new) | stiffer carcass: +18 % dynamic tyre load at 2.25 bar → **+6 % at the recommended 2.0 bar** (LI 58 kept, RR −33 %); breaker/sidewall swept, the rest is hub-motor mass; still better than a petrol scooter | ✅ mostly solved |

<div align="center"><img src="torquetalk_prototype/tyre_fea/out/A_full_tyre.png" alt="Full-tyre FEA" width="760"><br>
<img src="torquetalk_prototype/tyre_fea/out/A_thermal.png" alt="Thermal" width="760"></div>

**Also built:**
- **Mold spec for Signature:** pitch ±0.5 mm, shrink non-uniformity ≤ 1 %.
- **Press-cure simulation:** Equa costs 10 % press capacity.
- **Quarter-car and braking studies:** wet-regen slip −24 %.
- **Equa Drum:** an endurance tester design (Ø1.7 m drum, 130 km/h, 3 kN, 11 kW) with calculations, STEP and a render.

---

## 🔬 Real-world data and a virtual rig

**Real motor data.** Can a drive "feel" mechanical impacts through its own current? We tested the idea on real recordings from Paderborn University's PMSM test rig (bearing with genuine outer-ring damage vs healthy, 160 files, phase currents and vibration at 64 kHz), training on half the files and testing on the other half.

| Signal | Test accuracy | Verdict |
|---|---|---|
| Vibration sensor | **99 %** | impacts obvious |
| Motor current only | **76 %** (85–90 % under load, ~55 % unloaded) | weak, load-dependent |

→ The accelerometer stays the primary Signature path (Equa Box, Signature Clip). Motor-only Signature is an experimental mode until Equa Lab measures it on a real tyre. [realdata/](torquetalk_prototype/realdata/README.md)

**Virtual Equa Lab.** The rig's real firmware headers run in closed loop with simulated wheel, drum, FEA tyre and accelerometer physics. It reads worn tyre #3 in 2 s and calibrates Feel's grip table using the rig's own procedure. It also **found a real firmware bug**: one optimistic ping could allow full regen on a wet surface. Feel is now "quick to fear, slow to trust", and hard wet regen peaks at **3.2 % slip vs 7.25 %** without Feel. [hardware/virtual_lab/](torquetalk_prototype/hardware/virtual_lab/README.md)

<div align="center"><img src="torquetalk_prototype/realdata/out/mcsa_paderborn.png" alt="Real motor-current study" width="760"></div>

---

## 🖼️ Gallery

<table>
<tr>
<td><img src="Eurogrip_Equa_Slide.png" alt="Round 1 slide"><br><sub><b>Round 1 one-slide summary</b>: engineering one-pager, figure drawn from the FEA geometry (179 words)</sub></td>
<td><img src="torquetalk_prototype/results/4_treadcode.png" alt="TreadCode validation"><br><sub><b>Signature</b>: barcode, accuracy vs noise and read time, counterfeit rejection</sub></td>
</tr>
<tr>
<td><img src="torquetalk_prototype/results/5_gripping.png" alt="GripPing validation"><br><sub><b>Feel</b>: grip measured before braking, peak slip vs timing</sub></td>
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
| [`Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md`](Eurogrip_ETORQ_BiDi_TorqueTalk_Round1_Package.md) | Full package: brainstorm, flagship (Section 0B), engineering, cost (₹930, +13.4%), compliance, ANSYS evidence, judge Q&A |
| `Eurogrip_Equa_Slide.pptx` · `Video_Script_Equa.txt` | One slide (179 words, engineering one-pager) and the 2-min script (268 words) |
| [`torquetalk_prototype/ENGINEERING.md`](torquetalk_prototype/ENGINEERING.md) · `tyre_fea/` · `manufacturing/` · `vehicle/` · `machine/` | **Full-tyre ANSYS FEA**, mold tolerance + cure simulation, ride/braking dynamics, Equa Drum tester design |
| [`BRAND.md`](BRAND.md) · [`ROADMAP.md`](ROADMAP.md) | Naming system and palette · everything left for the ultimate version, incl. new hardware |
| [`torquetalk_prototype/torquetalk/`](torquetalk_prototype/torquetalk) | Python reference: physics, TorqueTalk core, **treadcode.py**, **gripping.py** |
| `torquetalk_prototype/validate_*.py`, `run_validation.py` | Validation suites → `results/` |
| [`torquetalk_prototype/fea/`](torquetalk_prototype/fea) | ANSYS MAPDL tread-block study (46 solves) |
| [`torquetalk_prototype/cad/`](torquetalk_prototype/cad) | Tyre CAD (STEP) + Blender renders |
| [`torquetalk_prototype/hardware/firmware_esp32/TyreLab/`](torquetalk_prototype/hardware/firmware_esp32/TyreLab) | **Rig firmware**: SimpleFOC + TreadCode + GripPing + phone dashboard (compiles) |
| [`torquetalk_prototype/hardware/tyrelab/`](torquetalk_prototype/hardware/tyrelab) | **Rig CAD**, printable parts, **casting molds**, build guide |
| `torquetalk_prototype/hardware/{firmware_esp32/TorqueTalk, pc_check, hil, specimens}` | Scooter box firmware, C++ cross-checks, HIL test, tread-block test kit |
| [`torquetalk_prototype/firmware_rs/`](torquetalk_prototype/firmware_rs) | Rust `no_std` TorqueTalk core |
| [`torquetalk_prototype/dashboard/TorqueTalk_Live.html`](torquetalk_prototype/dashboard/TorqueTalk_Live.html) | Interactive offline demo |
| [`torquetalk_prototype/torquetalk/sensorless.py`](torquetalk_prototype/torquetalk/sensorless.py) · `validate_sensorless.py` | **Sensorless Signature**: tyre read from the motor's v_q |
| [`torquetalk_prototype/hardware/firmware_esp32/SignatureClip/`](torquetalk_prototype/hardware/firmware_esp32/SignatureClip) · [`hardware/signature_clip/`](torquetalk_prototype/hardware/signature_clip) | **Signature Clip**: BLE reader firmware, enclosure CAD, build guide |
| [`torquetalk_prototype/app/`](torquetalk_prototype/app) | **Equa app**: liquid-glass Web Bluetooth phone app (Read · Passport · Feel · Clip), real-decoder demo replays |
| [`torquetalk_prototype/realdata/`](torquetalk_prototype/realdata) · [`hardware/virtual_lab/`](torquetalk_prototype/hardware/virtual_lab) | **Real motor-current study** (Paderborn data) · **Virtual Equa Lab** firmware-in-the-loop twin |

---

## 🚀 Quick start

```bash
cd torquetalk_prototype
python validate_treadcode.py
python validate_gripping.py
python run_validation.py
python validate_sensorless.py
python validate_clip.py

cd hardware && python make_passport_header.py
arduino-cli lib install "Simple FOC"
arduino-cli compile --fqbn esp32:esp32:esp32 firmware_esp32/TyreLab

cd pc_check && python export_flagship_check.py
cl /O2 /EHsc /std:c++17 replay_flagship.cpp && replay_flagship
```

- The first three commands are the Signature (TreadCode), Feel (GripPing) and Equa Sense (TorqueTalk) simulations. Code keeps its engineering names.
- `make_passport_header.py` regenerates the codebook, ping-table and passport headers.
- The last block is the on-device C++ vs Python cross-check, built with MSVC.

---

## 🧪 Status

| Done ✅ | Not yet ⏳ |
|---|---|
| Signature + Feel: designed, simulated, on-device C++ verified | **Building Equa Lab** and measuring on real rubber |
| Equa Lab firmware compiles; CAD, molds and build guide ready | Calibrating the ping table on the rig, then per SKU |
| ANSYS tread-block study (46 solves) + **full-tyre FEA chain** (inflation, footprint, RR, thermal, force–slip, wear) | Real compound data (DMA, rheometer); steady-state rolling FEA; Feel rider-perception tuning |
| Sensorless Signature (sim + C++), Signature Clip (firmware compiles, CAD), Equa app | Measuring the real v_q signal-to-noise on Equa Lab |
| Tyre CAD, renders, animations, Round 1 slide + script | Prior-art search + trademark clearance → full plan in [ROADMAP.md](ROADMAP.md) |

---

<div align="center">

**MIT License**: see [LICENSE](LICENSE) · trademark notice in [NOTICE](NOTICE).
*Eurogrip is a trademark of TVS Srichakra Ltd. This is an independent student competition entry, not affiliated with or endorsed by TVS Srichakra.*

</div>

# Eurogrip Equa — Round 1 Submission Package
*Engineering names: E-TORQ BiDi tyre + TorqueTalk. Product names follow [BRAND.md](BRAND.md): Equa, Equa Sense, Signature (TreadCode), Feel (GripPing), Balance Tread, Spine, Equa Lab.*
**Eurogrip TORQ Challenge 4.0 · Case Study 2: Winning the EV Two-Wheeler Opportunity Through Next-Gen Tyre Technology**

> **One-line pitch:** *Equal both ways. Feel the road before you brake.* An EV two-wheeler tyre built for torque in both directions (launch and regen), whose tread is a molded barcode the scooter's own motor reads (identity and wear), and whose grip the motor measures with an imperceptible torque ping before the rider brakes. Zero electronics in the tyre.

---

## SECTION 0: Brainstorm & Concept Selection

### The question we asked
Every competitor will optimise compound, tread and carcass. Those are necessary but not winning. What does an EV have that a petrol scooter never had, and how can a tyre use it?

**Answer: the motor.** An EV's motor controller measures wheel torque and wheel speed with high precision, thousands of times a second, for free. A petrol scooter's CVT and engine cannot do this. So the EV already carries a precision tyre sensor; the tyre just has nothing to say to it. That gap is our breakthrough.

### 13 concepts, scored (1 = poor, 5 = excellent)

| # | Concept | EV-specific | Novelty | Usefulness | Cost fit | Existing-plant fit | Total | Verdict |
|---|---|---|---|---|---|---|---|---|
| 1 | **TorqueTalk: tread geometry coded so the motor can read wear, pressure and grip** | 5 | 5 | 5 | 5 | 5 | **25** | **Adopted: hero pillar** |
| 2 | BiDi Block tread (symmetric wall drafts for two-way shear; ANSYS-verified) | 5 | 4 | 5 | 5 | 5 | 24 | Adopted |
| 3 | CoolCore silica/f-SSBR cap + low-hysteresis base | 4 | 3 | 5 | 4 | 5 | 21 | Adopted |
| 4 | Rice-husk-ash (RHA) silica for half the silica | 3 | 4 | 4 | 5 | 5 | 21 | Adopted (inside CoolCore) |
| 5 | LoadLock bias-belted carcass (nylon 6,6 + aramid-hybrid breaker) | 5 | 3 | 5 | 4 | 5 | 22 | Adopted |
| 6 | Fleet "tyre-as-a-service" business model | 4 | 3 | 4 | 5 | 5 | 21 | Adopted (enabled by #1) |
| 7 | Zoned centre/shoulder cap (triplex extrusion) | 4 | 2 | 4 | 3 | 4 | 17 | Phase 2, e-motorcycle SKUs |
| 8 | Helmholtz resonator pockets in grooves | 3 | 3 | 3 | 4 | 4 | 17 | Deferred: 2W treads have few long circumferential grooves |
| 9 | Embedded RFID/MEMS sensor ("smart tyre") | 4 | 2 | 4 | 1 | 1 | 12 | Rejected: +₹150–400 and a new insertion step |
| 10 | Phase-change microcapsules as a heat buffer | 4 | 4 | 2 | 2 | 1 | 13 | Rejected: capsules don't survive 150 °C mixing |
| 11 | Piezo energy-harvesting tread | 3 | 4 | 1 | 1 | 1 | 10 | Rejected: microwatt output, no use case |
| 12 | Airless / non-pneumatic 2W tyre | 3 | 3 | 2 | 1 | 1 | 10 | Rejected: new process, heat, ride comfort |
| 13 | Thermochromic overheat marker on the sidewall | 3 | 3 | 2 | 4 | 3 | 15 | Rejected: ozone/UV durability, gimmick |

### Why TorqueTalk wins
- **Never done on a 2W tyre, to our knowledge.** Indirect TPMS (rolling-radius comparison) exists in cars. Slip-slope friction estimation is published research (Gustafsson, *Automatica*, 1997). Visual wear bars exist. What we have not found anywhere is a tyre **whose measured stiffness-vs-wear signature (from FEA, later from a rig) is published as a parameter file**, so an **EV drive motor** can read it. *Before Round 2, run a proper prior-art search; if it is clean, consider an Indian provisional patent before any further public disclosure.*
- **It costs ₹0 in hardware.** It uses the tread's own ANSYS-measured stiffening plus a molded code. It needs no sensor, battery, antenna or new plant step.
- **It solves a real EV safety gap.** Most e-scooters apply regen braking to the **rear wheel only**, often without any regen anti-skid logic. On a wet road a strong regen pulse can lock or slide the rear tyre. TorqueTalk lets the controller see grip falling *before* the skid.
- **It changes the business model.** Eurogrip moves from "selling rubber" to "being part of the vehicle's control loop". That is sticky for OEM fitment and pulls riders back for replacement.

---

## SECTION 0B: The Flagship Upgrade: TreadCode + GripPing + TyreLab

**Why:** the first version was a good tyre plus clever software. The flagship turns it into a **mechanical idea you can see working on a desk**, with every algorithm running **on the device**.

| | What it is | How it works | Evidence (simulation, cross-checked on-device) |
|---|---|---|---|
| **TreadCode** | The tread's low-noise pitch sequence (34 pitches of 0.85 / 1.00 / 1.15) **is also a barcode** | Each groove edge gives the wheel a tiny impact. The motor already knows the wheel angle, so the firmware averages vibration **by angle** over many revolutions (synchronous averaging: road noise cancels, the tread pattern adds up), notches out motor cogging, and matches 16 codes at every rotation. **Emerging grooves molded 2.75 mm deep open at 50% wear and change the barcode**, so wear becomes a discrete, readable event. | **100%** correct ID + wear stage after 8 s at normal road noise; rougher roads just take longer; **0 wrong IDs ever accepted**; **16/16 counterfeit treads rejected**; every code keeps a 4–7 dB tonal-noise reduction |
| **GripPing** | The motor "knocks" on the road to measure grip **before** you brake | While cruising, a ±0.15·Fz torque doublet (60 ms + 60 ms, every 0.5 s; 0.09 g, 0.19 km/h ripple) probes slip. On low grip the slip response is disproportionate. A per-SKU **ping table (grip × speed)** in the tyre passport converts it to μ, and regen then starts inside the measured grip. | μ estimated to **±0.04 on wet surfaces** at unseen speeds; wet-marking stop: peak slip **2.0%** vs 7.7% reactive only vs **wheel lock** with no protection; 94% of the braking force kept; no cost on dry roads |
| **TyreLab** | A desktop rig that proves both on real rubber | A GBM5208 BLDC (SimpleFOC current control, AS5600 angle) drives a **cast TreadCode wheel** on a motor-driven drum with swappable dry / wet / PTFE surfaces. An ADXL345 reads vibration at 3.2 kHz. An ESP32 runs FOC + TreadCode + GripPing + regen and serves a phone dashboard | Firmware **compiles** (78% flash); TreadCode / GripPing C++ reproduce the Python reference (scores within 0.0004, torque within 5×10⁻⁶ N·m); CAD, split casting molds for three demo wheels, and a build guide are ready. **Not yet built.** |

**Why this is credible:**
- **ANSYS disproved our first wear-code idea** (stiffness steps under 1%). TreadCode uses a different physical channel, the *geometry of the impacts*, which a change-point in stiffness can't provide.
- **Zero cost per tyre:** the barcode lives in the pitch sequence the tread needs anyway for noise.
- **No new plant:** the emerging grooves are 3D-printed mold-blade inserts, already used in car tyres.

**Novelty (to our knowledge, pending a prior-art search):**
- **Already known:** tyre noise signatures, synchronous averaging (from gearbox diagnostics), and active grip estimation using electric motors on cars.
- **Our claim:** encoding tyre **identity and wear stage** into the noise-pitch sequence, decoding it from the drive motor's angle on a two-wheeler, and using a per-SKU ping table to pre-limit regen.

Files: `torquetalk_prototype/torquetalk/{treadcode,gripping}.py` · `validate_treadcode.py` · `validate_gripping.py` · `hardware/firmware_esp32/TyreLab/` · `hardware/tyrelab/` (CAD, molds, [TYRELAB_BUILD.md](torquetalk_prototype/hardware/tyrelab/TYRELAB_BUILD.md)).

---

## SECTION 1: Core Engineering Thesis & Technical Architecture

### The thesis
An EV loads its tyres in ways a petrol scooter never did:

| EV stressor | Effect on the tyre |
|---|---|
| Full torque from 0 rpm (100–200 N·m at the wheel, reaching peak in under 100 ms) | Sharp shear in the drive direction |
| Regen braking at 0.1–0.15 g, 2–4 times per km in city riding, on the **rear tyre only** | Reverse shear; heel-and-toe wear; wet-skid risk |
| +10–20 kg battery mass, rear-biased; hub-motor unsprung mass | Rear axle carries 60–65% of the load |
| No engine noise to mask the tyre | Tyre noise becomes the main noise source |
| Continuous hysteresis cycles, plus hub-motor heat soaking into the rim | Hot crown and heat-aged beads |

**Key geometric insight:** an EV launches and regens almost entirely **upright**, on the **centre ~20 mm** of the contact patch, while cornering grip lives on the shoulders. So the centre is made torque-proof (and, with TorqueTalk, "talkative"), and the shoulders stay open for grip.

**Hero SKU:** 90/90-12 rear for mass e-scooters. The architecture scales to 100/80-12, 110/70-12 and 120/80-17 (e-motorcycle).

**Architecture:** 3 physical pillars plus 1 information pillar:
1. ① **CoolCore** (compound + thermal)
2. ② **BiDi Block** (tread, NVH, regen wear)
3. ③ **LoadLock** (load, puncture, stability)
4. ④ **TorqueTalk** (the tyre becomes readable by the motor)

---

### Area 1: Construct — rolling resistance vs grip vs wear → ① CoolCore Dual-Compound
Cap and base are co-extruded, split 65% cap / 35% base by tread volume.

**Cap compound (phr):**

| Ingredient | phr | Why |
|---|---|---|
| f-SSBR (end-functionalised; styrene ~21%, vinyl ~60%, Tg ≈ −25 °C) | 45 | Bonds chemically to silica; low tan δ at 60 °C; wet grip |
| NR (ISNR 20 / RSS-4) | 35 | Cut/chip/tear resistance on Indian roads; building tack |
| High-cis Nd-BR | 20 | Abrasion resistance; low rolling resistance |
| **HDS silica, 50% conventional + 50% rice-husk-ash (RHA) route** (CTAB ~160 m²/g) | 55 (27.5 + 27.5) | Breaks the rolling resistance / wet grip trade-off. RHA silica comes from Indian agricultural waste, has a lower-energy production route than sand/soda-ash, and is cost-neutral to slightly cheaper. It is proven in passenger-car tyres and new to 2W. |
| N234 carbon black | 10 | UV protection, reinforcement |
| TESPT (Si-69) | 4.4 (8% of silica) | Silica-rubber coupling |
| TDAE oil | 15 | Low-PAH, REACH-compliant |
| Hydrocarbon traction resin (Tg ~+45 °C) | 6 | Raises tan δ at 0 °C, improving wet grip |
| ZnO / stearic acid / 6PPD / TMQ / wax | 2.5 / 2 / 2 / 1 / 1.5 | Activation and protection |
| S / CBS / DPG | 1.6 / 1.8 / 1.5 | Cure system |

**Cool-Base:** NR/BR 70/30 with 35 phr N660, semi-EV cure; tan δ at 60 °C ≈ 0.06.

**Conductive chimney:** a 2 mm carbon-black strip co-extruded through the cap, keeping electrical resistance below 10⁸ Ω.

**Targets:**

| Metric | Target |
|---|---|
| Cap tan δ at 60 °C | ≤ 0.12 (−35%) |
| Cap tan δ at 0 °C | +15% |
| DIN abrasion (ISO 4649) | ≤ 110 mm³ |
| Rolling resistance coefficient | **−18%** (11.5 → 9.4 kg/t) |
| Wet braking distance | **−8%** |
| Tread life under EV duty | **+14%** (full-tyre FEA, Section 4C; was estimated +20%) |

**Range math:** at 200 kg gross weight and 35 km/h, rolling resistance is about 23 N against about 31 N of aero drag, so tyres account for roughly 30–40% of urban tractive energy. An 18% RRC reduction therefore gives about **+5–6% range** (modelled on the IDC cycle).

### Area 2: Tread pattern — NVH + regen wear → ② BiDi Block

| Problem | Geometric fix |
|---|---|
| Directional patterns use unequal wall drafts (e.g. 5° leading / 20° trailing). **ANSYS (our tread-block FEA): regen stiffness is only 0.80 of drive stiffness**, so blocks heel-and-toe under regen | **Symmetric wall drafts, 12.5° / 12.5°** on every block. **ANSYS: regen/drive = 1.00.** The sweep shows 8°/16° → 0.89 and 10°/14° → 0.94, so walls must be within ~4° of each other. Water evacuation stays directional through the 20° plan-view V-angle of the grooves, which doesn't affect block stiffness. |
| Edge lift and step wear in both directions | **Symmetric double chamfers**, 0.8 mm × 45°, on both block edges, for edge lift only. ANSYS showed chamfers and tie-bars do **not** fix the stiffness asymmetry (0.80 with or without them). |
| Torque squirm at the centre | **Continuous centre rib** carrying **interlocking 3D zig-zag sipes** (0.4 mm wide, 2.75 mm deep). They lock under shear in both directions and add wet edge-wiping exactly where wet regen braking happens. |
| Groove-base cracking under reversing flex | Groove-bottom radius increased to 1.0 mm |

**Wear target:** heel-toe step < 0.3 mm at 5,000 km (an ICE pattern on an EV reaches about 0.8 mm).

**NVH package:**
- 34 pitches using 3 lengths in the ratio **0.85 : 1.00 : 1.15**, with an FFT-optimised sequence (no more than 3 identical pitches in a row)
- Closed-end shoulder grooves (stop 2 mm short of the edge) to reduce air pumping
- Grooves at 20° to the meridian so blocks meet the road gradually
- Groove walls drafted at 12–15°
- **Targets:** tonal peak −4 dB; coast-by **−2 dB(A)**

### Area 3: Vital performance needs

| Need | Mechanism | Target |
|---|---|---|
| Wet grip | Silica, f-SSBR and resin; centre 3D sipes; 28% shoulder void | Wet braking −8% |
| Dry grip | NR/f-SSBR hysteresis; full shoulder contact at lean | ≥ baseline |
| High-speed stability | Crown angle 37° → 34°; breaker raises standing-wave onset speed | ECE R75 J (100 km/h); validated to L (120 km/h) for e-motorcycle SKUs |
| Puncture / cut resistance | Aramid-hybrid breaker; 35 phr NR in the cap | Plunger breaking energy **+35%** |
| Tread life | Nd-BR/silica network; even BiDi wear | **+14%** (FEA) |
| **Wet-regen stability (new EV need)** | TorqueTalk Grip-Aware Regen (Area 6) | Rear slip held below 8% during wet regen |

### Area 4: Load rating → ③ LoadLock Carcass
- **Load index:** 90/90-12 rear goes from **54J (212 kg) to 58J REINF (236 kg)**, **+11%**, at the same size and rim.
- **Carcass:** 2 plies of nylon 6,6 at 1400 dtex/2 (replacing nylon 6 at 940/2); crown angle 34°.
- **Breaker:** 1 aramid/nylon hybrid cut strip (1100 + 940 dtex, 22 EPI, 60 mm wide, at 25°), laid from the existing TBM servicer. No spiral winder is needed.
- **Bead:** 5×4 bronze-coated HT bead wire (+25% bead strength); lower, harder apex.
- **Handling protection:** sidewall gauge unchanged and apex lowered, so sidewall flex and camber thrust are kept. Vertical stiffness +8–10%; cornering stiffness within ±5%.
- **Axle strategy:** rear 58J REINF; front stays 54J (same compound and tread) for light, agile steering.

### Area 5: Thermal management
**Physics:** heat generated per cycle is Q ∝ π·E″·ε₀². Cutting strain amplitude ε₀ reduces heat quadratically; cutting loss modulus E″ reduces it linearly. We attack both:
- **Lower strain:** the continuous centre rib and symmetric walls reduce heel-and-toe block deformation under regen. The strain reduction still has to be quantified in a rolling-tyre FEA.
- **Lower E″:** cap tan δ −35%; Cool-Base at 0.06; low-hysteresis NR/BR + N550 sidewall.
- **Hub-motor heat soak:** rims can reach 70–90 °C. The bead/chafer compound adds **1 phr HTS** (hexamethylene-1,6-bis-thiosulfate, an anti-reversion hybrid crosslinker) with a semi-EV cure.

**Targets:** Goodrich heat build-up (ASTM D623) **−25%**; crown temperature **−7 to −10 °C** (full-tyre FEA on a 75 °C hub-motor rim: −10 °C at 2.25 bar, −7 °C at the recommended 2.0 bar); bead hardness drift < 3 Shore A after 168 h ageing at 100 °C.

### Area 6 (the breakthrough): ④ TorqueTalk — the tyre the motor can read

#### How it works
1. **The physics we exploit.** At small slip κ, longitudinal force follows Fx ≈ Cx·κ, where **Cx is the tyre's slip stiffness**.
   - Cx depends on tread-block shear stiffness (block shear stiffness ∝ G·A/h, so it rises as blocks wear shorter), on contact-patch length (pressure and load), and on road friction (Cx and the peak force collapse on low-μ surfaces).
   - The motor controller already knows **Fx**: motor torque × gear ratio, minus inertia and rolling losses, divided by r_eff.
   - It can compute **κ** from rear wheel speed (motor encoder) and vehicle speed (front wheel-speed / ABS sensor, now increasingly standard, or GPS + IMU fusion at lower accuracy).
   - A recursive least-squares slip-slope estimator (published method, Gustafsson 1997) runs on the existing controller.

2. **What the tyre gives the motor: an ANSYS-measured wear signature.** We first designed discrete "code steps" (sipes wearing out at 50%, tie-bars surfacing at 75%). **ANSYS disproved that**: surface sipes, subsurface sipes, tie-bars and an emerging groove all changed block stiffness by under 1% at the expected depths, or softened it smoothly with no step. What ANSYS did show is a strong, smooth signature: **tread-block stiffness rises 2.6× from new to worn**, so tyre slip stiffness rises about **1.5×** (assuming the tread carries half the tyre's longitudinal compliance). That curve is stored in the Tyre Parameter File, and the motor reads wear continuously against it.

   | Stage | Trigger | Meaning sent to rider |
   |---|---|---|
   | Stage 0 | New tyre; baseline Cx₀ learnt on the first rides | "Tyre registered" |
   | **Stage 1** | Reading crosses **50% wear** | "Past half life: plan replacement" |
   | **Stage 2** | Reading crosses **75% wear** | "Replace within ~1,000 km" |

   **Simulated validation** (500-ride lives, 18–40 °C, production-grade sensor noise, 6 independent lives): wear read with **1.6–5.0% mean error**; Stage 1 at 50–54% wear, Stage 2 at 75–79%; **0 false stages**.
   **Open item:** the tread's share of total tyre compliance (0.5 assumed; 0.35–0.65 plausible) scales the curve. It must be measured per SKU on a force & moment rig before production.

3. **Three functions, zero hardware**

   | Function | Signal | Target performance |
   |---|---|---|
   | **Grip-Aware Regen** | Slip during regen exceeds the tyre-file envelope for the measured regen force, or slip slope collapses by ≥ 30% | Rear regen torque cut 50% within **100 ms**, then ramped back; rear slip held < 8% on wet surfaces |
   | **Wear alerts** | Temperature-compensated slip stiffness vs the ANSYS curve | Wear within ±5% (simulated); Stage 1 / Stage 2 at 50% / 75% |
   | **Pressure alerts (indirect)** | Rear/front rolling-radius ratio plus a Cx shift | Detect 20% under-inflation within 10 min of riding (benchmarked against UN R141 indirect-TPMS logic) |

4. **Tyre Passport.** A **12 × 12 mm DataMatrix/QR code** is molded into the sidewall (0.5 mm relief, laser-engraved into the existing mold side-plate) and duplicated on the printed tread label. Scanning it with the OEM app loads that SKU's **Tyre Parameter File**: Cx₀, the stiffness-vs-wear curve, stage thresholds, pressure sensitivity, μ-envelope, LI/SI and RRC. Replacement tyres re-calibrate the vehicle automatically. The code also provides SKU authentication against counterfeits.

5. **Software deliverable.** Eurogrip supplies a **TorqueTalk SDK** (a few kB of C) and parameter files to OEMs **free**. The OEM integrates it into its existing motor controller / VCU and keeps homologation of the braking function (UN R78; ISO 26262-12 for the regen safety function).

#### Who gets what
| Who | Value |
|---|---|
| **Rider** | Safer wet regen; wear and pressure alerts; accurate range estimate |
| **OEM** | TPMS-like function without TPMS hardware; per-tyre regen calibration; a differentiating feature |
| **Fleets** (delivery, rental, battery-swap) | Predictive replacement and cost-per-km dashboards |
| **Eurogrip** | OE lock-in (vehicles calibrated to Eurogrip signatures); app-driven replacement pull-through; real-world wear data feeding back into R&D; a patentable platform |

**Graceful degradation:** without OEM integration, E-TORQ BiDi is still a complete, best-in-class EV tyre. TorqueTalk is upside, not a dependency.

---

## SECTION 2: Manufacturability, Cost Realism & Global Homologation

### Plant process compatibility (no new production lines)

| Stage | Existing asset | Change | CapEx |
|---|---|---|---|
| **Mixing** | Banbury | 3-stage silica recipe. NP1 silanization at 145–155 °C (hold ~2.5 min, PLC recipe change, kept below 160 °C). RHA silica is a drop-in raw material with the same handling. Ethanol goes through existing extraction. | ~0 |
| **Extrusion** | Duplex extruder head | Cap/base die plus conductive-chimney insert | Die set (≤ ₹40–60 lakh if a duplex head has to be added) |
| **Calendering** | 4-roll Z-calender + bias cutter | Nylon 6,6 and A/N hybrid fabrics; cutter angles reset to 34° and 25° | ~0 |
| **Building** | 2-stage TBM | Breaker cut strip from the existing servicer; 5×4 bead | Minor |
| **Curing** | Existing bladder presses, two-piece molds | **New tread molds** (routine for any SKU) containing the 3D sipe blades (standard laser-sintered inserts), symmetric-draft blocks, chamfers and spring vents. **The DataMatrix is engraved into the side-plate**, the same way DOT/BIS markings already are. | Molds only |
| **QA** | Uniformity, X-ray | Add RPA tan δ, resistance check, and a **per-batch Cx audit on the existing force & moment rig** | ~0 |
| **TorqueTalk** | R&D force & moment rig + fleet trial | Characterisation per SKU, plus SDK development | One-time R&D (~₹2–3 crore), amortised |

**Options rejected under the CapEx guardrail:** radial 0° spiral belt; built-in sealant layer; acoustic foam; graphene; e-beam pre-cure; embedded RFID/MEMS sensors; phase-change microcapsules; airless construction. Each is replaced by the drop-in alternative described above.

### Unit economics: 90/90-12 tubeless (~3.2 kg)

| Cost element | ICE baseline 54J | **E-TORQ BiDi + TorqueTalk 58J REINF** | Δ |
|---|---|---|---|
| Tread compound | ₹210 | ₹241 (silica cap with 50% RHA silica + Cool-Base) | +₹31 |
| Sidewall, BIIR liner, skim | ₹180 | ₹183 | +₹3 |
| Carcass fabric | ₹130 | ₹142 (nylon 6,6) | +₹12 |
| Aramid-hybrid breaker | — | ₹32 | +₹32 |
| Bead + apex | ₹45 | ₹50 | +₹5 |
| **Raw material subtotal** | **₹565** | **₹648** | **+₹83** |
| Conversion (incl. +₹10 for the slower silica cure: −10 % press capacity, Section 4C) | ₹165 | ₹187 | +₹22 |
| Overheads (incl. amortised TorqueTalk R&D and mold engraving, ~₹3) | ₹90 | ₹95 | +₹5 |
| **Ex-factory cost** | **₹820** | **₹930** | **+₹110 (+13.4%)** under the 15% guardrail |

- **Price build-up:** ₹930 ex-factory → margin/SG&A (~25%) → dealer margin (~18%) → GST 18% → **MRP ≈ ₹1,670–1,870** (inside the ₹1,500–2,400 band); OE supply price about ₹1,150.
- **TorqueTalk hardware cost per tyre: ₹0.** By comparison, an aftermarket 2W TPMS kit sells for roughly ₹1,500–3,000 retail.
- **Sensitivity:** ±15% NR/SBR price swing → ±₹15; ±20% silica price swing → ±₹8.

### Global compliance roadmap

| Market / domain | Standard | Tests | Hook |
|---|---|---|---|
| India (mandatory) | **IS 15627** + BIS QCO (CMVR Rule 95) | Dimensions, breaking energy, endurance | Breaker gives +35% plunger energy; REINF marking |
| India (voluntary) | **AIS-142** (R117 equivalent; scope C1–C3 today) | RR, wet grip, noise | Tested voluntarily so we're ready if scope extends to 2W |
| EU / global | **UNECE R75** (E-mark) | Load/speed endurance, dimensions, marking | J rating with margin to L |
| EU | **REACH Annex XVII entry 50** | PAH limits | TDAE oil |
| North America | **FMVSS 119** + **49 CFR 574** | Endurance, high-speed, strength, DOT TIN | Same carcass passes with margin |
| Rolling resistance | **ISO 18164** (covers motorcycle tyres), run on an **ISO 28580** drum with lab alignment | RRC | −18% |
| Wet / noise (voluntary) | **R117** Annex 5 / Annex 3 methods adapted; **ISO 362-2** vehicle pass-by | Relative indices | −8% wet braking; −2 dB(A) |
| **TorqueTalk functions (OEM side)** | **UN R78** (L-category braking incl. regen); **ISO 26262-12** (motorcycle functional safety, MSIL); UN R141 logic as a benchmark for indirect pressure detection; ISO/SAE 21434 for OTA parameter delivery | Vehicle-level homologation by the OEM | Eurogrip supplies parameters and the SDK; the OEM certifies |
| Future | UNECE GRBP tyre-abrasion method / Euro 7 | Abrasion mg/km | Nd-BR/silica advantage; TorqueTalk wear data |

**Timeline:**
- M0–3: compounds (incl. RHA qualification) and slip-signature FEA
- M3–6: molds, prototypes, Cx characterisation on the force & moment rig
- M6–9: homologation, plus an OEM pilot (firmware on 50 fleet scooters)
- M9–12: start of production and app launch

---

## SECTION 3: Deliverable A — 1-Slide Executive Summary
The 16:9 slide is `Eurogrip_Equa_Slide.pptx` (generator `build_slide.js`; the technical figure is drawn from the FEA geometry by `tools/slide_figure.py`), with the video script in its speaker notes.

**Design:** an engineering one-pager on a white page, with one navy, one orange accent and thin rules. It is organised as four numbered parts, read left to right then along the bottom. The figure shows the real tyre cross-section and the unrolled tread with tyre #3's Signature code. Every result names its evidence.

**Exact copy (179 words; under 180):**

- **Header:** TORQ CHALLENGE 4.0, CASE STUDY 2 / **Eurogrip Equa** / An EV tyre the scooter's own motor can read: identity, wear, grip. No electronics inside. / 90/90-12 58J tubeless, rear tyre, 2.0 bar
- **01 The problem:** Two-way torque (launch and regen) · Wet-paint regen (locks the rear) · Hub-motor heat (rim near 75 °C) · Battery mass (needs LI 58)
- **02 What we designed:** figure (a) cross-section, (b) unrolled tread and barcode; ① CoolCore (silica, half rice husk) · ② Balance Tread (equal grip both ways) · ③ Spine (aramid breaker) · ④ Signature (tread code: ID and wear). Equa Sense, software on the motor controller: Signature reads tyre ID, wear and fakes; Feel measures grip before braking, then caps regen
- **03 Results:** rolling resistance −18 % (FEA, up to −33 %) · crown temperature −7 °C (ANSYS thermal) · load index 54 → 58 (ANSYS load case) · wet-regen slip 7.7 → 2.0 % (vehicle simulation) · wrong tyre IDs 0 (decoder test) · ex-factory cost ₹930 (+13 %, existing plant)
- **04 Delivered:** full-tyre ANSYS FEA, verified firmware, rig and Signature Clip designs, Equa app · **Plant and standards:** existing lines, new molds only; ECE R75, FMVSS 119, IS 15627 · **Next:** build Equa Lab, test compounds, pilot mold

---

## SECTION 4: Deliverable B — 2-Minute Video Pitch Script (268 spoken words, ≈ 2:00)

**[0:00–0:20]** *[Visual Cue: full slide, then 01 The problem, point at "Wet-paint regen"]*
Electric scooters brake through the rear tyre with regen, and on a wet painted line that tyre can lock without warning. Yet every scooter already carries a precision instrument: its motor, which knows torque and wheel angle a thousand times a second. So we made the tyre talk to it.

**[0:20–0:45]** *[Visual Cue: 02, the cross-section figure: ① CoolCore → ③ Spine → ② Balance Tread]*
Meet Eurogrip Equa. Its CoolCore silica compound cuts rolling resistance eighteen percent and runs seven degrees cooler; its Spine carcass lifts the load index from fifty-four to fifty-eight. Its Balance Tread, proven in ANSYS, stays equally stiff under launch and regen, where normal blocks lose twenty percent.

**[0:45–1:22]** *[Visual Cue: Signature chip, then the barcode animation; Feel chip, then the wet-regen animation]*
Then Equa Sense, software on the scooter's own motor controller. First, Signature: the tread's noise-cancelling pitch sequence is also a barcode. The motor feels every groove, averages them by wheel angle, and reads the tyre's identity, with zero wrong reads and every counterfeit rejected. At half wear, hidden grooves open and the Signature changes. Second, Feel: while cruising, the motor sends an imperceptible torque pulse and measures how the tyre slips. On a wet line it knows the grip before you brake, cutting peak slip from seven point seven percent to two.

**[1:22–1:47]** *[Visual Cue: 03 ₹930, then cut to the Equa Lab render]*
All of this is geometry and code: existing mixers, extruders and presses, only the molds change, and ex-factory cost rises just thirteen percent, to about nine hundred thirty rupees. We also engineered the proof: Equa Lab, a desktop rig where an ESP32 runs motor control, Signature and Feel on cast rubber, firmware compiled.

**[1:47–2:00]** *[Visual Cue: 04 delivered band, then 03 results]*
It is engineered to ECE R75, FMVSS 119 and IS 15627. Eurogrip Equa: a tyre with a Signature, and a scooter that can Feel the road.

*Pacing:* the section counts are 50 / 47 / 92 / 53 / 26 words (268 total). At 135 WPM that is about 2:00; keep the opening at a calm 125 WPM and the Equa Sense section brisk.

---

## SECTION 4B: ANSYS Evidence (run on our own ANSYS Student 2026 R1)

**Model:** a row of 3 E-TORQ tread blocks on a base layer, hyperelastic rubber (Mooney-Rivlin, G ≈ 1.3 MPa), about 24k nodes, large deformation. A rigid road at 0.3 MPa contact pressure and μ = 1.0 is sheared 0.3 mm forward (launch) and backward (regen). 46 nonlinear contact solves in total, including 4 lab-pressure predictions. Files: `torquetalk_prototype/fea/`.

| Question | ANSYS answer |
|---|---|
| Is a directional block weaker under regen? | **Yes: regen/drive = 0.80** (5°/20° wall drafts) |
| Do chamfers or tie-bars fix it? | **No.** Still 0.80 |
| What fixes it? | **Symmetric drafts:** 10°/14° → 0.94; 12.5°/12.5° → **1.00** |
| Do sipes, tie-bars, a hidden sipe or an emerging groove create a wear "code step"? | **No.** Under 1% change at the expected depths (the emerging groove softens the block smoothly) |
| Does stiffness carry wear information? | **Yes.** Tread-block stiffness rises **2.6×** from new to worn, so tyre slip stiffness rises about **1.5×**. That is the signature TorqueTalk reads |

**What changed because of this:** pillar ② now relies on symmetric walls, not tie-bars or chamfers. TorqueTalk reads a continuous signature with Stage 1 / Stage 2 thresholds instead of designed steps. Re-validated in simulation: **wear error 1.6–5.0%**, stages read at 50–54% and 75–79% wear, 0 false stages, and the wet-regen and puncture results are unchanged.

**CAD:** a parametric 90/90-12 E-TORQ BiDi model (`cad/out/ETORQ_BiDi_90-90-12.step`), estimated rubber mass 3.46 kg, consistent with the ~3.2 kg BOM; photoreal renders in `cad/out/`.

---

## SECTION 4C: Full-tyre FEA, manufacturing, vehicle dynamics (claims audit)

A full 3D tyre model (ANSYS MAPDL: rubber solids, embedded bias cord plies, contact) was solved for the ICE baseline and for Equa. Details are in [ENGINEERING.md](torquetalk_prototype/ENGINEERING.md).

| Claim | FEA result | Verdict |
|---|---|---|
| Rolling resistance −18% | −43% hysteresis (tread and base dominated) | supported, conservative |
| Crown −10 °C | 61 → 51 °C at 2.25 bar; **−7 °C (61 → 54 °C) at the recommended 2.0 bar** | confirmed (−7 °C quoted) |
| LI 54 → 58 | 14.0 mm deflection at 2315 N vs 15.4 mm at 2080 N; cord static SF ≥ 15 | supported |
| Regen/drive 0.80 → 1.00 | full tyre 0.92 → 1.00 (carcass in series dilutes the block effect) | corrected |
| Tread life +20% | +14% | corrected |
| ₹920 ex-factory | silica cure slows the press 10% → +₹10 | **updated: ₹930 (+13.4%)**, still under 15% |
| Ride (new) | stiffer carcass: +18% dynamic tyre load at 2.25 bar → +6% at the recommended **2.0 bar** rear (LI 58 kept, RR −33%, crown −7 °C) | mostly solved |

Signature mold spec: pitch ±0.5 mm, shrink non-uniformity ≤ 1%. Endurance tester (Equa Drum) designed: Ø1.7 m drum, 130 km/h, 3 kN, 11 kW.

---

## SECTION 5: Self-Verification & Constraint Audit

**1. All 5 technical areas covered: Yes**
- Construct: Area 1 / ①
- Tread NVH + regen wear: Area 2 / ②
- Vital needs: Area 3
- Load: Area 4 / ③
- Thermal: Area 5
- Plus a sixth, EV-only area: wet-regen stability and readability (Area 6 / ④)

**2. All 3 constraints met: Yes, without contradiction**
- **Global:** every tyre standard is mapped with its scope stated; TorqueTalk functions map to UN R78 / ISO 26262-12 on the OEM side.
- **Cost:** ₹930 ex-factory (+13.4%, under the 15% guardrail, including the slower cure); MRP ₹1,670–1,870; Equa Sense adds ₹0 hardware.
- **Plant:** recipe, die, cutter-angle and mold changes only. TorqueTalk is mold geometry plus a molded code. Eight capital-heavy ideas were rejected with drop-in replacements.

**3. Script word count: 268 spoken words**, checked with a word counter (hyphenated words count as one; timestamps and cues excluded).

**4. Slide word count: 179 words** (counted with python-pptx over every text box, numbers included), so under 180.

**5. Questions a Round 2 judge is likely to ask, with defences**

| Likely question | Defence |
|---|---|
| "Can a scooter actually measure slip stiffness precisely enough?" | Slip-slope estimation is published and validated in cars, and an EV is better placed than a car because motor torque is known directly rather than inferred from an engine map. The ANSYS-measured signature is large (+50% over life) compared with per-ride estimator noise (~1–2%), and we average 12 rides with temperature compensation; simulated wear error is 1.6–5%. |
| "What if the scooter has no front wheel-speed sensor?" | Front ABS sensors are increasingly standard on mid-segment e-scooters, and India is moving to make ABS more widespread. Without one, GPS + IMU fusion still supports wear and pressure trends at lower resolution, and the tyre remains a complete product on its own. |
| "Your own FEA killed the coded steps. Why should we believe the rest?" | Because we ran it, published it and changed the design: ANSYS showed sipes and tie-bars give <1% stiffness change, so we dropped the step claim and read the 1.5× continuous signature ANSYS *did* find. The same model found the real regen fix (symmetric walls: 0.80 → 1.00), which shows it can tell good geometry from bad. |
| "Can a phone read a black-on-black molded code?" | Molded relief codes are read with angled light, and we duplicate the code on the printed tread label at sale. A short numeric SKU code beside it is the fallback, and the parameter file is per SKU, so one scan at fitment is enough. |
| "Can a motor really 'hear' groove impacts through a tyre?" | The impacts are tiny, but they are locked to wheel angle and the road noise isn't. Averaging over 30–60 revolutions (synchronous averaging, standard in gearbox diagnostics) raises the tread pattern above the noise. In simulation with motor cogging, road texture and hall-sensor interpolation, IDs read correctly with zero false accepts, and TyreLab is designed to measure it on real rubber. |
| "Won't the torque ping annoy the rider or upset the bike?" | It is a 60 ms + 60 ms doublet at 0.15·Fz with zero net impulse: about 0.09 g and 0.19 km/h of ripple, every 0.5 s and only while cruising. Amplitude and period are calibration parameters, to be tuned for perceptibility on the rig and in rider clinics. |
| "Isn't the ping table just your own simulation?" | Today, yes: we say so on the slide's source line and in the passport file. The TyreLab rig exists precisely to replace it with measured values per SKU, the same way ABS calibrations use measured tyre data. |
| "Isn't this just indirect TPMS?" | Indirect TPMS reads tyres passively. TorqueTalk **designs the tyre to be read**: a published, FEA/rig-measured stiffness-vs-wear signature per SKU, used to modulate **regen braking** — something no petrol vehicle has. That combination is our novelty claim, to be confirmed by a prior-art search. |
| "Who owns the safety liability for Grip-Aware Regen?" | The OEM homologates the braking function under UN R78 and ISO 26262-12, as it does for any controller logic. Eurogrip supplies characterised parameters and a reference SDK, which is the same split used today for tyre data in ABS calibration. |
| "ISO 28580 / R117 / AIS-142 don't cover motorcycle tyres." | Correct: we certify under ISO 18164, which includes motorcycle tyres, using the ISO 28580 drum method. We run the R117/AIS-142 methods voluntarily to be ready for any future 2W labelling. |
| "Is RHA silica consistent enough?" | RHA-derived precipitated silica is already used in commercial passenger tyres, and we qualify it on CTAB surface area, dispersion and moisture like any HDS grade. We start at 50% blending so supply or quality variation is buffered by conventional silica. |
| "Silica processing on 2W lines: scorch, ethanol, conductivity?" | The 3-stage mix holds silanization at 145–155 °C, below the scorch risk point, and the ethanol volume is small and handled by existing extraction. Conductivity is guaranteed by the chimney, checked at < 10⁸ Ω in QA. |
| "Doesn't 58J REINF stiffen ride and handling?" | Capacity comes from the breaker, nylon 6,6 and reinforced pressure while sidewall gauge stays the same, so vertical stiffness rises only 8–10% and cornering stiffness stays within ±5%. The front tyre stays at 54J for agility. |

**Verify before submission:**
- GST on tyres is 18% after the September 2025 rate change.
- AIS-142's scope is C1–C3.
- The current status of India's ABS mandate.
- All costs are engineering estimates based on typical 2024–26 Indian raw-material prices; present them that way.
- "First / never seen before" claims are "to our knowledge", pending a prior-art search.

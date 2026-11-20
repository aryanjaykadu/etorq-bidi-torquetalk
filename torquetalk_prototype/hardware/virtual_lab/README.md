# Virtual Equa Lab: firmware-in-the-loop digital twin

`virtual_lab.cpp` runs the rig's **real on-device headers** (`treadcode.h`, `gripping.h`, `codebook.h`) and its ported 1 kHz supervisory loop from `TyreLab.ino` in closed loop with simulated physics:
- **Wheel and motor:** FOC current loop modelled as a 0.5 ms lag, with a torque limit.
- **Drum:** runs at the set surface speed.
- **Tyre:** brush/Fiala force–slip curve with the full-tyre FEA slip stiffness (C_κ/F_z = 12.5) and a relaxation length.
- **Sensors:** accelerometer built from tread-edge impacts of the molded codebook through a 520 Hz resonance, plus AS5600 angle noise, wheel-speed filter and drum-encoder noise.

```
build.bat calibrate      (Windows, MSVC) virtual ping-table calibration, then the scenario
build.bat                scenario only
```

## Results

| | Feel on | Feel off |
|---|---|---|
| Signature: tyre #3, 50 % worn | **locked in 2 s, correct ID and wear** | same |
| Feel grip error on the wet surface (μ 0.45) | **0.07** | (no estimate) |
| Hard regen (0.55·F_z) on wet: peak slip | **3.2 %** | 7.25 % |

- **Virtual calibration:** `calibrate` runs the real rig's procedure on virtual surfaces: ~35 pings per point, trimmed mean, pool-adjacent-violators to keep R monotonic. It writes `pingtable_virtual.h`, replacing the placeholder until the physical rig is calibrated. Above μ ≈ 0.5 the table is flat: a 0.15·F_z ping can't tell high grip levels apart. Feel therefore reads dry roads low, which errs safe; its job is spotting low grip.
- **A bug the twin found, and its fix:** Feel used to set its grip estimate from a single ping. On the rig's noisy slip signal one optimistic ping (μ 0.83 on a 0.45 surface) let full regen through, and peak slip reached 7.25 %. The firmware now uses **"quick to fear, slow to trust"**: a single low-grip ping acts at once, while higher grip needs the median of the last three pings. The change is identical in `gripping.h` and `torquetalk/gripping.py`. The C++/Python cross-check still passes, and the scooter-level Feel result (2.0 % wet-regen slip) is unchanged.

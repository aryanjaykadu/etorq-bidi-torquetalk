# Virtual Equa Lab (firmware-in-the-loop)

`virtual_lab.cpp` runs the rig's real headers (`treadcode.h`, `gripping.h`) and its ported 1 kHz loop against simulated wheel, drum, tyre (FEA slip stiffness) and accelerometer physics.

- `virtual_lab calibrate` writes `pingtable_virtual.h` using the rig's own procedure (trimmed mean, monotonic).
- `virtual_lab scenario` runs a dry Signature read, Feel tracking and a hard wet regen.

**Status (work in progress)**
- **Signature:** reads tyre #3 at 50 % wear in 2 s.
- **Feel on wet:** grip error 0.09. On dry, the ping saturates above μ ≈ 0.5.
- **Open bug:** before the regen event, Feel's estimate goes stale (`mu_est` stuck at 0.83, ping torque 0), so the regen preset doesn't act: peak slip is 7.25 % with Feel on and off. The next step is to trace the ping state machine around the surface change at 22 s.

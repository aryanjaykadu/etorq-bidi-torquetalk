# Real-data study: impacts in motor current (Paderborn PMSM rig)

Data: Paderborn University Bearing DataCenter (Lessmeier et al., 2016). We use the Zenodo mirror 15845309 under CC BY 4.0: K001 (healthy) vs KA04 (real outer-ring damage), 160 files. Download it into `datasets/paderborn/` (git-ignored) and run `python realdata/mcsa_paderborn.py`.

| Signal | Test accuracy (train files 1-10, test files 11-20) | AUC |
|---|---|---|
| Vibration sensor | **99 %** | 0.98 |
| Motor current only (best feature) | **76 %** | 0.80 |
| Motor current, logistic model on 6 features | 75 % | 0.81 |

By load: current reaches 85–90 % when the motor is loaded (0.7 Nm) and is near chance (55 %) when it is almost unloaded (0.1 Nm).

**Conclusion:** mechanical impacts are only weakly visible in real motor current, and only under load. The accelerometer path (Equa Box / Signature Clip) stays primary. The motor-only Signature remains an experimental mode until Equa Lab measures it on a real tyre.

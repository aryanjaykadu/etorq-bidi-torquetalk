"""Record reference streams + Python outputs for the C++ cross-check of TreadCode and GripPing."""
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from torquetalk import gripping as G                                                   # noqa: E402
from torquetalk.physics import BiDiTyre, Scooter, load_passport, simulate_cruise_regen  # noqa: E402
from torquetalk.treadcode import TreadDecoder, VibrationScenario, synthesize             # noqa: E402

OUT = ROOT / "results" / "flagship_check"
OUT.mkdir(parents=True, exist_ok=True)
book = np.load(ROOT / "results" / "treadcode_codebook.npy")
ref = {"treadcode": []}
for k, (cid, wear, hall, noise) in enumerate(((3, 0, 138, 1.0), (7, 1, 138, 2.0), (11, 1, 0, 1.0))):
    sig = synthesize(VibrationScenario(seq=book[cid], wear_stage=wear, hall_edges_per_rev=hall, road_noise=noise,
                                       duration_s=10.0, seed=900 + k))
    d = TreadDecoder(book, sig["fs"])
    with open(OUT / f"treadcode_{k}.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["acc", "theta"])
        for a, th in zip(sig["acc"], sig["theta"]):
            d.push(a, th); w.writerow([f"{a:.9g}", f"{th:.9g}"])
    r = d.decode()
    ref["treadcode"].append({"file": f"treadcode_{k}.csv", "true_id": cid, "true_wear": wear, "fs": sig["fs"],
                             **{kk: float(v) for kk, v in r.items()}})
# GripPing: record the exact 1 kHz inputs/outputs seen during the wet-marking stop
rows = []
orig = G.GripPing.step


def spy(self, slip, a_hat, base, regen, v, dt):
    out = orig(self, slip, a_hat, base, regen, v, dt)
    rows.append((slip, a_hat, base, int(regen), v, dt, out, self.mu_est))
    return out


G.GripPing.step = spy
pp = load_passport()
simulate_cruise_regen(BiDiTyre(pp), Scooter(), "gripping", close_after_entry_s=0.7)
G.GripPing.step = orig
with open(OUT / "gripping.csv", "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["slip", "a_hat", "base", "regen", "v", "dt", "add", "mu_est"])
    w.writerows([[f"{x:.9g}" for x in r] for r in rows])
ref["gripping_rows"] = len(rows)
(OUT / "reference.json").write_text(json.dumps(ref, indent=1))
print(json.dumps(ref, indent=1))

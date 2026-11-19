"""Demo data for the Equa app: the real decoder's output every 2 s while reading three tyres through the
Signature Clip (1 pulse/rev angle). Writes app/demo_reads.js (inlined by the app, works offline)."""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from torquetalk.treadcode import TreadDecoder, VibrationScenario, synthesize, tonal_peak_db, valid_sequence  # noqa: E402
from validate_clip import one_pulse_angle  # noqa: E402

book = np.load(ROOT / "results" / "treadcode_codebook.npy")
rng = np.random.default_rng(11)
fake = None
while fake is None:
    s = rng.permutation(np.array([0] * 11 + [1] * 12 + [2] * 11))
    if valid_sequence(s) and tonal_peak_db(s) <= -4.0:
        fake = s
cases = {"tyre3_new": (book[3], 0), "tyre3_worn": (book[3], 1), "counterfeit": (fake, 0)}
out = {}
for name, (seq, wear) in cases.items():
    sig = synthesize(VibrationScenario(seq=seq, wear_stage=wear, stiffness_ratio=1 + 0.25 * wear, road_noise=1.5,
                                       duration_s=24.0, hall_edges_per_rev=0, seed=31 + wear))
    m, th = one_pulse_angle(sig["t"], sig["theta_true"], rng)
    t, acc = sig["t"][m], sig["acc"][m]
    d = TreadDecoder(book, sig["fs"])
    frames, next_t, agree, lock = [], t[0] + 2.0, 0, None
    v = np.gradient(sig["theta_true"], sig["t"])[m] * 0.2335 * 3.6
    for k in range(len(t)):
        d.push(acc[k], th[k])
        if t[k] >= next_t:
            r = d.decode()
            ok = r["margin"] >= 0.08 and r["wear_margin"] >= 0.03
            agree = agree + 1 if ok and lock == (r["id"], r["wear_stage"]) else (1 if ok else 0)
            lock = (r["id"], r["wear_stage"]) if ok else lock
            frames.append({"state": 2 if agree >= 2 else 1, "id": r["id"], "wear": r["wear_stage"], "accepted": int(ok),
                           "margin": round(r["margin"], 3), "wmargin": round(r["wear_margin"], 3),
                           "revs": round(r["revs"]), "kmh": round(float(v[k]), 1)})
            next_t += 2.0
    out[name] = frames
    print(name, [(f["accepted"], f["id"], f["wear"], f["margin"]) for f in frames])
out_all = {"reads": out, "codebook": book.tolist(), "hidden": [2, 8, 13, 19, 25, 30], "lengths": [0.85, 1.0, 1.15]}
(Path(__file__).parent / "demo_reads.js").write_text("window.EQUA_DEMO = " + json.dumps(out_all) + ";\n")

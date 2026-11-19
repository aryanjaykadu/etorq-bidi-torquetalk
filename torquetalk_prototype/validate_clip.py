"""Signature Clip validation: one rim magnet (1 pulse/rev) gives the wheel angle, linear interpolation between
pulses (exactly what SignatureClip.ino does), standard accelerometer decoder. Output: results/clip_summary.json."""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np

from torquetalk.treadcode import TreadDecoder, VibrationScenario, synthesize

OUT = Path(__file__).resolve().parent / "results"
MARGIN_MIN, WEAR_MIN = 0.08, 0.03


def one_pulse_angle(t, theta_true, rng, jitter_s=50e-6):
    """Angle the Clip reconstructs: hall pulse once per rev (with timing jitter), linear in between."""
    k = np.floor(theta_true / (2 * np.pi))
    idx = np.flatnonzero(np.diff(k)) + 1
    tp = t[idx] + rng.normal(0, jitter_s, len(idx))
    ap = k[idx] * 2 * np.pi
    m = (t >= tp[0]) & (t <= tp[-1])                 # samples before the first / after the last pulse wait
    return m, np.interp(t[m], tp, ap)


def main():
    t0 = time.time()
    book = np.load(OUT / "treadcode_codebook.npy")
    rng = np.random.default_rng(5)
    cells, wrong = {}, 0
    for noise in (1.0, 2.0):
        for dur in (8.0, 16.0, 32.0):
            ok = 0
            for k in range(10):
                i, w = (5 * k + 3) % 16, k % 2
                sig = synthesize(VibrationScenario(seq=book[i], wear_stage=w, stiffness_ratio=1 + 0.25 * w, road_noise=noise,
                                                   duration_s=dur, hall_edges_per_rev=0, seed=600 + k + int(dur)))
                m, th = one_pulse_angle(sig["t"], sig["theta_true"], rng)
                d = TreadDecoder(book, sig["fs"])
                for a, x in zip(sig["acc"][m], th):
                    d.push(a, x)
                r = d.decode()
                acc = r["margin"] >= MARGIN_MIN and r["wear_margin"] >= WEAR_MIN
                ok += acc and r["id"] == i and r["wear_stage"] == w
                wrong += acc and (r["id"] != i or r["wear_stage"] != w)
            cells[f"noise {noise:g}x, {dur:.0f} s"] = ok / 10
            print(f"noise {noise:g}x {dur:.0f}s: {ok}/10", flush=True)
    summary = {"angle_source": "one rim magnet + A3144 hall, 1 pulse/rev, 50 us jitter, linear interpolation",
               "correct_id_and_wear": cells, "wrong_reads_accepted": int(wrong),
               "note": "undecided reads keep reading; the Clip locks after two identical accepted answers",
               "runtime_s": round(time.time() - t0, 1)}
    (OUT / "clip_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()

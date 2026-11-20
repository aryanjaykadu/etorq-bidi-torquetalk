"""B1 — how accurate must the mold be for Signature to read? (mold spec from the decoder)

Uniform shrinkage (~1.5 % after cure) scales every pitch equally, and Signature works in wheel angle, so it
cancels exactly. What can hurt:
  * random pitch-position error from mold machining / engraving (sigma, mm at the tread surface)
  * non-uniform shrinkage around the ring (a once-per-rev stretch, from uneven cure or splice weight), % peak
The decoder's templates are the ideal codebook; the tyre is built with perturbed edges.
Output: manufacturing/out/signature_tolerance.json + .png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from torquetalk import treadcode as tc  # noqa: E402

OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
R_TREAD = 233.4
ideal_edges = tc.edges_deg


def perturbed(sigma_mm: float, stretch_pct: float, rng):
    def f(seq, wear_stage=0):
        e = ideal_edges(seq, wear_stage)
        e = e + np.degrees(rng.normal(0, sigma_mm, len(e)) / R_TREAD)
        a = np.radians(e)
        e = e + np.degrees(stretch_pct / 100 * np.sin(a + 0.7)) * 1.0        # once-per-rev angular stretch
        return np.sort(e % 360)
    return f


def trial(book, i, wear, sigma, stretch, seed):
    rng = np.random.default_rng(seed)
    d = tc.TreadDecoder(book, 3200.0)                       # ideal templates
    tc.edges_deg = perturbed(sigma, stretch, rng)          # the tyre as molded
    try:
        sig = tc.synthesize(tc.VibrationScenario(seq=book[i], wear_stage=wear, stiffness_ratio=1 + 0.25 * wear,
                                                 duration_s=16.0, hall_edges_per_rev=138, seed=seed))
    finally:
        tc.edges_deg = ideal_edges
    for a, th in zip(sig["acc"], sig["theta"]):
        d.push(a, th)
    r = d.decode()
    ok = r["margin"] >= 0.08 and r["wear_margin"] >= 0.03
    return ok and r["id"] == i and r["wear_stage"] == wear, ok and (r["id"] != i or r["wear_stage"] != wear), r["margin"]


def main():
    book = np.load(ROOT / "results" / "treadcode_codebook.npy")
    sigmas = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0, 3.0]
    stretches = [0.0, 1.0, 2.0, 4.0]
    n = 8
    acc = np.zeros((len(stretches), len(sigmas))); marg = np.zeros_like(acc); wrong = 0
    for a, st in enumerate(stretches):
        for b, sg in enumerate(sigmas):
            res = [trial(book, (3 * k + 1) % 16, k % 2, sg, st, 100 * a + 10 * b + k) for k in range(n)]
            acc[a, b] = np.mean([x[0] for x in res]); marg[a, b] = np.mean([x[2] for x in res])
            wrong += sum(x[1] for x in res)
            print(f"stretch {st}% sigma {sg} mm: read {acc[a, b]:.2f}  margin {marg[a, b]:.3f}", flush=True)
    # spec: largest sigma with 100 % read at zero stretch and at 1 % stretch
    spec = {f"{st}%": max([sg for b, sg in enumerate(sigmas) if acc[a, b] == 1.0], default=None) for a, st in enumerate(stretches)}
    summary = {"read_rate": acc.round(3).tolist(), "mean_margin": marg.round(3).tolist(), "sigmas_mm": sigmas,
               "stretch_pct": stretches, "wrong_reads_accepted": int(wrong), "max_sigma_mm_with_100pct": spec,
               "uniform_shrinkage": "no effect (angle domain)", "trials": n, "read_time_s": 16}
    (OUT / "signature_tolerance.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 11})
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for a, st in enumerate(stretches):
        ax.plot(sigmas, acc[a] * 100, "o-", lw=2, label=f"non-uniform shrink {st:g} %")
    ax.axvspan(0, 0.2, color="#2EC4A0", alpha=0.12)
    ax.text(0.01, 8, "typical CNC/EDM mold\nengraving: ±0.05–0.1 mm", fontsize=9, color="#1E8C72")
    ax.set_xlabel("random groove-position error σ at the tread (mm)"); ax.set_ylabel("correct ID + wear in 16 s (%)")
    ax.set_title(f"Signature vs mold accuracy · wrong reads accepted: {wrong}", loc="left", fontweight="bold")
    ax.set_ylim(-5, 105); ax.legend(frameon=False, fontsize=9); ax.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(OUT / "signature_tolerance.png", dpi=150)


if __name__ == "__main__":
    main()

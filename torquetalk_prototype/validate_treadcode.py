"""TreadCode validation: ID + wear-stage accuracy vs road noise and read time; counterfeit rejection."""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from torquetalk.treadcode import (TreadDecoder, VibrationScenario, make_codebook, synthesize, tonal_peak_db,
                                  valid_sequence, edges_deg)

OUT = Path(__file__).resolve().parent / "results"
BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TXT, "font.family": "Segoe UI",
                     "font.size": 11, "axes.titlecolor": TXT, "legend.frameon": False})
MARGIN_MIN = 0.08         # accept only if the best ID beats the runner-up by this much (unknown tyres: < 0.055)
WEAR_MIN = 0.03           # wear stage decided only if stage-1 vs stage-0 match differs by this much


def run(seq, book, wear, noise, dur, hall, seed):
    sig = synthesize(VibrationScenario(seq=seq, wear_stage=wear, stiffness_ratio=1.0 + 0.25 * wear,
                                       road_noise=noise, duration_s=dur, hall_edges_per_rev=hall, seed=seed))
    d = TreadDecoder(book, sig["fs"])
    for a, th in zip(sig["acc"], sig["theta"]):
        d.push(a, th)
    return d.decode()


def main():
    t0 = time.time()
    book, stats = make_codebook(16, 2000)
    np.save(OUT / "treadcode_codebook.npy", book)
    noises, durs, trials = (1.0, 2.0, 4.0), (4.0, 8.0, 16.0, 32.0), 8
    acc = np.zeros((len(noises), len(durs)))
    wrong_accepts = 0
    for a, nz in enumerate(noises):
        for b, du in enumerate(durs):
            ok = 0
            for k in range(trials):
                i, wear = k % 16, k % 2
                r = run(book[i], book, wear, nz, du, 138, 100 * a + 10 * b + k)
                accepted = r["margin"] >= MARGIN_MIN and r["wear_margin"] >= WEAR_MIN
                ok += (accepted and r["id"] == i and r["wear_stage"] == wear)
                wrong_accepts += (accepted and (r["id"] != i or r["wear_stage"] != wear))
            acc[a, b] = ok / trials
            print(f"noise {nz} dur {du}s: {acc[a, b]:.2f}", flush=True)
    # counterfeit / unknown tyres: valid low-noise sequences that are NOT in the codebook
    rng = np.random.default_rng(99)
    base = np.array([0] * 11 + [1] * 12 + [2] * 11)
    fakes, genuine = [], []
    while len(fakes) < 16:
        s = rng.permutation(base)
        if valid_sequence(s) and tonal_peak_db(s) <= -4.0:
            fakes.append(run(s, book, 0, 2.0, 8.0, 138, 500 + len(fakes))["margin"])
    for k in range(16):
        genuine.append(run(book[k], book, k % 2, 2.0, 8.0, 138, 700 + k)["margin"])
    rejected = sum(f < MARGIN_MIN for f in fakes)
    accepted = sum(g >= MARGIN_MIN for g in genuine)

    revs = [round(d * 5.5 / (2 * np.pi * 0.2335), 1) for d in durs]
    summary = {"codebook": stats, "accuracy_matrix_noise_x_duration": acc.round(3).tolist(), "noises": noises,
               "durations_s": durs, "revolutions": revs, "hall_sensors": "hub motor 138 edges/rev (interpolated)",
               "counterfeit_rejected": f"{rejected}/{len(fakes)}", "genuine_accepted": f"{accepted}/{len(genuine)}",
               "margin_threshold": MARGIN_MIN, "wear_margin_threshold": WEAR_MIN, "wrong_id_accepted": wrong_accepts, "fake_margin_max": round(max(fakes), 3), "genuine_margin_min": round(min(genuine), 3),
               "runtime_s": round(time.time() - t0, 1)}
    (OUT / "treadcode_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

    # ---- figure: barcode + accuracy + counterfeit
    fig = plt.figure(figsize=(13, 7.4))
    fig.suptitle("TreadCode™: the tread pitch sequence is a barcode the motor reads", x=0.02, ha="left",
                 fontsize=15, fontweight="bold", color=TXT)
    ax0 = fig.add_axes([0.05, 0.62, 0.9, 0.24])
    for k, (seqi, col, lab) in enumerate(((book[3], YEL, "tyre ID 3, new"), (book[3], CYN, "tyre ID 3, 50 % worn: hidden grooves opened"),
                                          (book[7], STEEL, "tyre ID 7, new"))):
        e = edges_deg(seqi, 1 if k == 1 else 0)
        ax0.vlines(e, 2 - k - 0.38, 2 - k + 0.38, color=col, lw=2)
        ax0.text(361, 2 - k, lab, color=col, va="center", fontsize=10)
    ax0.set_xlim(0, 470); ax0.set_ylim(-0.6, 2.6); ax0.set_yticks([]); ax0.set_xlabel("wheel angle (deg): groove edges")
    ax0.grid(False)
    ax1 = fig.add_axes([0.06, 0.09, 0.4, 0.4])
    im = ax1.imshow(acc * 100, cmap="cividis", vmin=0, vmax=100, origin="lower", aspect="auto")
    for a in range(len(noises)):
        for b in range(len(durs)):
            ax1.text(b, a, f"{acc[a, b] * 100:.0f}%", ha="center", va="center", color=BG if acc[a, b] > 0.6 else TXT, fontweight="bold")
    ax1.set_xticks(range(len(durs)), [f"{d:.0f} s\n({r:.0f} rev)" for d, r in zip(durs, revs)])
    ax1.set_yticks(range(len(noises)), [f"{n:g}×" for n in noises])
    ax1.set_xlabel("read time at ~20 km/h (undecided = keep reading)"); ax1.set_ylabel("road-noise level")
    ax1.set_title(f"Correct ID + wear stage (hub halls) · wrong IDs accepted: {wrong_accepts}", loc="left", fontsize=12, fontweight="bold")
    ax2 = fig.add_axes([0.56, 0.09, 0.4, 0.4])
    ax2.hist(genuine, bins=12, color=YEL, alpha=0.85, label="genuine E-TORQ tyres")
    ax2.hist(fakes, bins=12, color=STEEL, alpha=0.85, label="unknown / counterfeit tread")
    ax2.axvline(MARGIN_MIN, color=CYN, ls="--", lw=1.5)
    ax2.text(MARGIN_MIN + 0.004, ax2.get_ylim()[1] * 0.45, "accept →", color=CYN)
    ax2.set_xlabel("match margin (best ID − runner-up)"); ax2.set_ylabel("count"); ax2.legend(loc="upper left", labelcolor=TXT)
    ax2.set_title(f"Counterfeit rejected {rejected}/{len(fakes)} · genuine accepted {accepted}/{len(genuine)}",
                  loc="left", fontsize=12, fontweight="bold")
    fig.savefig(OUT / "4_treadcode.png", dpi=150)
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

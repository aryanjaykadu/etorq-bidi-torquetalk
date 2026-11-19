"""Sensorless Signature validation: read the tread barcode from the FOC voltage command v_q (no accelerometer).

Sweeps the unknown electrical signal-to-noise ratio and the read time, counts wrong accepts, and checks
counterfeit rejection. Output: results/6_sensorless.png, results/sensorless_summary.json.
The real SNR of a hub motor is what Equa Lab measures (it logs v_q and the accelerometer side by side)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from torquetalk.sensorless import decode_vq, synthesize_vq
from torquetalk.treadcode import VibrationScenario, tonal_peak_db, valid_sequence

OUT = Path(__file__).resolve().parent / "results"
BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TXT, "font.family": "Segoe UI",
                     "font.size": 11, "axes.titlecolor": TXT, "legend.frameon": False})
MARGIN_MIN, WEAR_MIN = 0.08, 0.03


def run(seq, book, wear, snr, dur, seed):
    sc = VibrationScenario(seq=seq, wear_stage=wear, stiffness_ratio=1.0 + 0.25 * wear, road_noise=1.0,
                           duration_s=dur, hall_edges_per_rev=138, seed=seed)
    return decode_vq(synthesize_vq(sc, snr), book)


def main():
    t0 = time.time()
    book = np.load(OUT / "treadcode_codebook.npy")
    snrs, durs, trials = (0, -5, -10, -15, -20), (8.0, 16.0, 32.0, 64.0), 6
    acc = np.zeros((len(snrs), len(durs)))
    id_only = np.zeros_like(acc)
    wrong = 0
    for a, snr in enumerate(snrs):
        for b, du in enumerate(durs):
            ok = idok = 0
            for k in range(trials):
                i, wear = (5 * k + a + b) % 16, k % 2
                r = run(book[i], book, wear, snr, du, 1000 + 100 * a + 10 * b + k)
                accepted = r["margin"] >= MARGIN_MIN and r["wear_margin"] >= WEAR_MIN
                id_acc = r["margin"] >= MARGIN_MIN
                ok += accepted and r["id"] == i and r["wear_stage"] == wear
                idok += id_acc and r["id"] == i
                wrong += (id_acc and r["id"] != i) or (accepted and r["wear_stage"] != wear)
            acc[a, b], id_only[a, b] = ok / trials, idok / trials
            print(f"SNR {snr:+d} dB  {du:4.0f} s  ID+wear {acc[a, b]:.2f}  ID {id_only[a, b]:.2f}", flush=True)
    # counterfeit / unknown treads at -10 dB, 32 s
    rng = np.random.default_rng(77)
    base = np.array([0] * 11 + [1] * 12 + [2] * 11)
    fakes, genuine = [], []
    while len(fakes) < 12:
        s = rng.permutation(base)
        if valid_sequence(s) and tonal_peak_db(s) <= -4.0:
            fakes.append(run(s, book, 0, -10, 32.0, 3000 + len(fakes))["margin"])
    for k in range(12):
        genuine.append(run(book[k], book, k % 2, -10, 32.0, 4000 + k)["margin"])
    rejected = sum(f < MARGIN_MIN for f in fakes)
    passed = sum(g >= MARGIN_MIN for g in genuine)
    # threshold: lowest SNR with 100 % ID+wear at 32 s and at 64 s
    thr = {f"{d:.0f}s": next((snrs[a] for a in range(len(snrs) - 1, -1, -1) if acc[a, b] == 1.0), None)
           for b, d in enumerate(durs)}
    summary = {"signal": "FOC voltage command v_q (no accelerometer)", "angle": "hub-motor halls, 138 edges/rev",
               "snrs_db": snrs, "durations_s": durs, "trials_per_cell": trials,
               "accuracy_id_and_wear": acc.round(3).tolist(), "accuracy_id_only": id_only.round(3).tolist(),
               "wrong_reads_accepted": int(wrong), "lowest_snr_db_with_100pct": thr,
               "counterfeit_rejected": f"{rejected}/{len(fakes)}", "genuine_accepted": f"{passed}/{len(genuine)}",
               "fake_margin_max": round(max(fakes), 3), "genuine_margin_min": round(min(genuine), 3),
               "chain": "2-stage band-pass 250-700 Hz -> adaptive canceller (orders 138, 276) -> envelope -> "
                        "gate 30 ms after current-command steps -> angle bins -> notch all 23k orders -> match",
               "physics_estimate_unverified": "tread impact ~20 N, bearing stiffness ~1e8 N/m -> ~0.2 um rotor motion; "
                                              "gap 1 mm -> ~2e-4 flux modulation -> ~2-4 mV of v_q at 20 km/h vs "
                                              "~20-60 mV v_q noise -> roughly -15 to -30 dB. Equa Lab must measure it.",
               "runtime_s": round(time.time() - t0, 1)}
    (OUT / "sensorless_summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1))

    fig = plt.figure(figsize=(13, 6.6))
    fig.suptitle("Sensorless Signature: the tyre's barcode read from the motor's own voltage, no accelerometer",
                 x=0.02, ha="left", fontsize=15, fontweight="bold", color=TXT)
    fig.text(0.02, 0.905, "Hub-motor halls for angle · back-EMF, EMF harmonics and throttle transients included · "
             "accept rule unchanged (margin ≥ 0.08, wear margin ≥ 0.03)", color=MUTED, fontsize=10.5)
    ax1 = fig.add_axes([0.07, 0.12, 0.42, 0.68])
    ax1.imshow(acc * 100, cmap="cividis", vmin=0, vmax=100, origin="upper", aspect="auto")
    for a in range(len(snrs)):
        for b in range(len(durs)):
            ax1.text(b, a, f"{acc[a, b] * 100:.0f}%", ha="center", va="center",
                     color=BG if acc[a, b] > 0.6 else TXT, fontweight="bold")
    ax1.set_xticks(range(len(durs)), [f"{d:.0f} s" for d in durs])
    ax1.set_yticks(range(len(snrs)), [f"{s:+d} dB" for s in snrs])
    ax1.set_xlabel("read time at ~20 km/h"); ax1.set_ylabel("electrical SNR (tread ripple / v_q noise)")
    ax1.set_title(f"Correct ID + wear stage · wrong reads accepted: {wrong}", loc="left", fontsize=12, fontweight="bold")
    ax1.axhspan(2.5, 4.5, color=CYN, alpha=0.0)
    ax2 = fig.add_axes([0.57, 0.12, 0.4, 0.68])
    ax2.hist(genuine, bins=10, color=YEL, alpha=0.85, label="genuine tyres")
    ax2.hist(fakes, bins=10, color=STEEL, alpha=0.85, label="unknown / counterfeit tread")
    ax2.axvline(MARGIN_MIN, color=CYN, ls="--", lw=1.5)
    ax2.text(MARGIN_MIN + 0.004, ax2.get_ylim()[1] * 0.5, "accept →", color=CYN)
    ax2.set_xlabel("match margin (best ID − runner-up)"); ax2.set_ylabel("count"); ax2.legend(loc="upper right", labelcolor=TXT)
    ax2.set_title(f"At −10 dB, 32 s: fakes rejected {rejected}/{len(fakes)} · genuine {passed}/{len(genuine)}",
                  loc="left", fontsize=12, fontweight="bold")
    fig.savefig(OUT / "6_sensorless.png", dpi=150)
    print(f"done {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()

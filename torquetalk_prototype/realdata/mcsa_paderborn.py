"""Real-data test of the idea behind Sensorless Signature: are mechanical impacts visible in MOTOR CURRENT?

Data: Paderborn University Bearing DataCenter (Lessmeier et al., 2016), Zenodo mirror 15845309, CC BY 4.0.
  K001 = healthy bearing, KA04 = real outer-ring damage (fatigue pitting) -> impacts at the ball-pass frequency.
  Each file: 2 motor phase currents + 1 vibration channel at 64 kHz (4 s), speed/torque at 4 kHz.
  Bearing 6203: 8 balls, d = 6.75 mm, pitch D = 28.55 mm -> BPFO = 4 (1 - d/D) f_shaft = 3.054 f_shaft.

The physics matches the tyre case: a periodic mechanical impact train, read through the drive's electrical signals
(on this rig the damaged bearing even sits in a separate module coupled to the motor, which is harder than a tyre
bolted to a hub-motor rotor).

Method (the Sensorless-Signature chain, nothing fitted per file):
  1. band-pass -> envelope (|Hilbert|) -> envelope spectrum
  2. impact index = energy at BPFO harmonics (1x..3x, +-2 Hz) over the median envelope-spectrum floor, in dB
  3. periodic SNR: synchronous average of the envelope at the BPFO period vs residual (same metric as our simulation)
  4. 'training': pick the current band and the decision threshold on files 1-10 of every condition, test on 11-20
Outputs: realdata/out/mcsa_summary.json, realdata/out/mcsa_paderborn.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy.io as sio
from scipy.signal import butter, hilbert, sosfiltfilt

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets" / "paderborn"
OUT = Path(__file__).resolve().parent / "out"
OUT.mkdir(exist_ok=True)
FS = 64000.0
BPFO_RATIO = 4 * (1 - 6.75 / 28.55)
CONDITIONS = ["N15_M07_F10", "N09_M07_F10", "N15_M01_F10", "N15_M07_F04"]
CURRENT_BANDS = [(400, 2000), (1000, 4000), (2000, 6000), (3000, 8000)]
VIB_BAND = (2000, 12000)
ENV_FS = 2000.0                                # envelope decimated to 2 kHz for spectra


def load(path: Path) -> dict:
    m = sio.loadmat(path, squeeze_me=True, struct_as_record=False)
    d = m[[k for k in m if not k.startswith("__")][0]]
    sig = {e.Name: np.asarray(e.Data, float) for e in np.atleast_1d(d.Y)}
    return {"i1": sig["phase_current_1"], "i2": sig["phase_current_2"], "vib": sig["vibration_1"],
            "f_shaft": float(np.mean(sig["speed"])) / 60.0}


def envelope(x: np.ndarray, band) -> np.ndarray:
    sos = butter(4, band, btype="bandpass", fs=FS, output="sos")
    e = np.abs(hilbert(sosfiltfilt(sos, x - x.mean())))
    step = int(FS // ENV_FS)
    e = e[: len(e) // step * step].reshape(-1, step).mean(axis=1)          # decimate (block mean) to 2 kHz
    return e - e.mean()


def env_spectrum(e: np.ndarray):
    w = np.hanning(len(e))
    S = np.abs(np.fft.rfft(e * w)) / (w.sum() / 2)
    f = np.fft.rfftfreq(len(e), 1 / ENV_FS)
    return f, S


def impact_index(f, S, bpfo) -> float:
    pk = 0.0
    for k in (1, 2, 3):
        m = (f > k * bpfo - 2) & (f < k * bpfo + 2)
        pk += S[m].max() ** 2 if m.any() else 0
    floor = np.median(S[(f > 10) & (f < 400)] ** 2)
    return 10 * np.log10(pk / 3 / floor)


def periodic_snr(e: np.ndarray, period_s: float, n_bins: int = 64) -> float:
    """Synchronous average of the envelope at the impact period: periodic power / residual power (dB, per sample)."""
    t = np.arange(len(e)) / ENV_FS
    ph = (t / period_s) % 1.0
    b = np.minimum((ph * n_bins).astype(int), n_bins - 1)
    avg = np.bincount(b, e, n_bins) / np.maximum(np.bincount(b, None, n_bins), 1)
    p = avg[b]
    n_cycles = t[-1] / period_s
    pv, rv = np.var(p), np.var(e - p)
    pv_unbiased = max(pv - rv * n_bins / len(e), 1e-12)                    # remove the finite-averaging floor
    return 10 * np.log10(pv_unbiased / rv), n_cycles


def park_features(i1, i2):
    """Extended Park's vector: |i_s| (torque / amplitude modulation) and d(angle)/dt (speed / frequency modulation),
    low-passed and decimated to 2 kHz. The fundamental becomes DC, so impacts appear directly at BPFO."""
    a, b = i1 - i1.mean(), (i1 + 2 * i2) / np.sqrt(3)
    b = b - b.mean()
    z = a + 1j * b
    am = np.abs(z)
    fm = np.diff(np.unwrap(np.angle(z)), prepend=0.0) * FS / (2 * np.pi)
    sos = butter(4, 600, btype="lowpass", fs=FS, output="sos")
    step = int(FS // ENV_FS)
    out = []
    for x in (am, fm):
        y = sosfiltfilt(sos, x)
        y = y[: len(y) // step * step].reshape(-1, step).mean(axis=1)
        out.append(y - y.mean())
    return out


def files(code):
    return sorted((DATA / code).glob("*.mat"))


def main():
    rows = []
    for code, label in (("K001", 0), ("KA04", 1)):
        for p in files(code):
            cond = "_".join(p.stem.split("_")[:3]); idx = int(p.stem.split("_")[-1])
            s = load(p)
            bpfo = BPFO_RATIO * s["f_shaft"]
            r = {"file": p.name, "label": label, "cond": cond, "idx": idx, "f_shaft": s["f_shaft"], "bpfo": bpfo}
            ev = envelope(s["vib"], VIB_BAND); f, S = env_spectrum(ev)
            r["vib_index"] = impact_index(f, S, bpfo); r["vib_psnr"], r["cycles"] = periodic_snr(ev, 1 / bpfo)
            pam, pfm = park_features(s["i1"], s["i2"])
            for nm, e in (("park_am", pam), ("park_fm", pfm)):
                f, S = env_spectrum(e)
                r[nm] = impact_index(f, S, bpfo)
                r[nm + "_psnr"] = periodic_snr(e, 1 / bpfo)[0]
            for bi, band in enumerate(CURRENT_BANDS):
                ei = envelope(s["i1"], band) + envelope(s["i2"], band)
                f, S = env_spectrum(ei)
                r[f"cur_index_{bi}"] = impact_index(f, S, bpfo)
                r[f"cur_psnr_{bi}"] = periodic_snr(ei, 1 / bpfo)[0]
            rows.append(r)
            print(f"{p.name}: vib {r['vib_index']:.1f} dB  cur {[round(r[f'cur_index_{b}'], 1) for b in range(len(CURRENT_BANDS))]}", flush=True)
    train = [r for r in rows if r["idx"] <= 10]; test = [r for r in rows if r["idx"] > 10]

    def best_threshold(rs, key):
        v = np.array([r[key] for r in rs]); y = np.array([r["label"] for r in rs])
        cands = np.unique(v)
        accs = [((v > c) == y).mean() for c in cands]
        k = int(np.argmax(accs)); return float(cands[k]), float(accs[k])

    def auc(rs, key):
        pos = [r[key] for r in rs if r["label"] == 1]; neg = [r[key] for r in rs if r["label"] == 0]
        return float(np.mean([[1.0 if p > n else 0.5 if p == n else 0.0 for n in neg] for p in pos]))

    # 'training': choose the current band on the training files only
    feats = {f"cur_index_{bi}": f"HF envelope {CURRENT_BANDS[bi]} Hz" for bi in range(len(CURRENT_BANDS))}
    feats.update({"park_am": "Park vector |i| (torque ripple)", "park_fm": "Park vector frequency (speed ripple)"})
    band_scores = {k: auc(train, k) for k in feats}
    best = max(band_scores, key=band_scores.get)
    bb = int(best.split("_")[-1]) if best.startswith("cur_index") else int(max(range(len(CURRENT_BANDS)), key=lambda i: band_scores[f"cur_index_{i}"]))
    res = {"dataset": "Paderborn Bearing DataCenter (Lessmeier et al. 2016), Zenodo 15845309, CC BY 4.0: K001 healthy vs KA04 outer-ring damage",
           "files": len(rows), "train_files": len(train), "test_files": len(test),
           "bpfo_ratio": BPFO_RATIO, "current_feature_train_auc": {feats[k]: v for k, v in band_scores.items()},
           "chosen_current_feature": feats[best]}
    for name, key in (("vibration", "vib_index"), ("motor_current", best)):
        thr, tr_acc = best_threshold(train, key)
        y = np.array([r["label"] for r in test]); v = np.array([r[key] for r in test])
        te_acc = float(((v > thr) == y).mean())
        per_cond = {c: float(((np.array([r[key] for r in test if r["cond"] == c]) > thr) ==
                              np.array([r["label"] for r in test if r["cond"] == c])).mean()) for c in CONDITIONS}
        res[name] = {"threshold_dB": thr, "train_accuracy": tr_acc, "test_accuracy": te_acc, "test_auc": auc(test, key),
                     "test_accuracy_by_condition": per_cond,
                     "median_index_dB": {"healthy": float(np.median([r[key] for r in rows if r["label"] == 0])),
                                         "damaged": float(np.median([r[key] for r in rows if r["label"] == 1]))}}
    psk = best + "_psnr" if best.startswith("park") else f"cur_psnr_{bb}"
    res["periodic_snr_dB"] = {
        "vibration": {"healthy": float(np.median([r["vib_psnr"] for r in rows if r["label"] == 0])),
                      "damaged": float(np.median([r["vib_psnr"] for r in rows if r["label"] == 1]))},
        "motor_current": {"healthy": float(np.median([r[psk] for r in rows if r["label"] == 0])),
                          "damaged": float(np.median([r[psk] for r in rows if r["label"] == 1]))},
        "cycles_per_file": float(np.median([r["cycles"] for r in rows]))}
    # trained model: logistic regression on all six current features (train files 1-10, test 11-20)
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.metrics import roc_auc_score
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        keys = list(feats)
        Xf = lambda rs: np.array([[r[k] for k in keys] for r in rs]); yf = lambda rs: np.array([r["label"] for r in rs])
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)).fit(Xf(train), yf(train))
        pr = model.predict_proba(Xf(test))[:, 1]
        res["motor_current_logistic_model"] = {
            "features": [feats[k] for k in keys], "test_accuracy": float(((pr > 0.5) == yf(test)).mean()),
            "test_auc": float(roc_auc_score(yf(test), pr)),
            "test_accuracy_by_condition": {c: float(((pr[[i for i, r in enumerate(test) if r["cond"] == c]] > 0.5) ==
                                                     yf(test)[[i for i, r in enumerate(test) if r["cond"] == c]]).mean()) for c in CONDITIONS}}
    except ImportError:
        pass
    (OUT / "mcsa_rows.json").write_text(json.dumps(rows, indent=0, default=float))
    (OUT / "mcsa_summary.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))

    # ---- figure: envelope spectra (one example per class) + index distributions
    plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
    ex = {lab: next(p for p in files(c) if p.stem.startswith("N15_M07_F10")) for c, lab in (("K001", "healthy"), ("KA04", "damaged"))}
    for lab, p in ex.items():
        s = load(p); bpfo = BPFO_RATIO * s["f_shaft"]
        f, S = env_spectrum(envelope(s["vib"], VIB_BAND))           # vibration: where BPFO is visible by eye
        m = f < 300
        ax[0].plot(f[m], S[m] / np.median(S[(f > 10) & (f < 400)]), lw=1.2, color="#FF5FA2" if lab == "damaged" else "#8E8E93", label=lab)
    for k in (1, 2, 3):
        ax[0].axvline(k * bpfo, color="#6C5CE7", ls=":", lw=1)
    ax[0].set_xlabel("envelope frequency (Hz)"); ax[0].set_ylabel("envelope spectrum / floor")
    ax[0].set_title(f"Vibration, 1500 rpm: damage impacts at BPFO {bpfo:.0f} Hz", loc="left", fontweight="bold"); ax[0].legend(frameon=False)
    ax[0].text(0.98, 0.6, "52.5 Hz family = rig feature (healthy too).\nIn current it hides the BPFO line:\ncurrent separates only statistically.", transform=ax[0].transAxes, ha="right", fontsize=8.5, color="#6E6E73")
    for a, key, title in ((ax[1], "vib_index", "Vibration sensor"), (ax[2], best, "Motor current only")):
        for lab, col in ((0, "#8E8E93"), (1, "#FF5FA2")):
            a.hist([r[key] for r in rows if r["label"] == lab], bins=18, alpha=0.8, color=col, label="healthy K001" if lab == 0 else "damaged KA04")
        nm = "vibration" if key == "vib_index" else "motor_current"
        a.axvline(res[nm]["threshold_dB"], color="#6C5CE7", ls="--")
        a.set_xlabel("impact index at BPFO (dB over floor)"); a.set_ylabel("files")
        a.set_title(f"{title}: test accuracy {100 * res[nm]['test_accuracy']:.0f} %", loc="left", fontweight="bold"); a.legend(frameon=False)
    fig.suptitle("Real data (Paderborn PMSM rig): mechanical impacts read from the motor's own current",
                 x=0.02, ha="left", fontweight="bold", fontsize=13)
    fig.tight_layout(rect=(0, 0, 1, 0.93)); fig.savefig(OUT / "mcsa_paderborn.png", dpi=140)


if __name__ == "__main__":
    main()

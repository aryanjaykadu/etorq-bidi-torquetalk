"""Turns the ANSYS tread-block results into design conclusions + tyre-passport numbers.

Tyre-level slip stiffness from block stiffness: the tread and the carcass/belt act in series,
    1/Cx = phi/K_tread + (1 - phi)/K_carcass        (phi = tread share of compliance when new)
so  Cx(w)/Cx(0) = 1 / (phi * K0/K(w) + (1 - phi)).
phi is not known for this tyre yet -> PHI = 0.5 (typical bias 2W), with 0.35-0.65 shown as a band.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from run_study import DESIGNS, WEAR_MM, cases

HERE = Path(__file__).resolve().parent
TREAD = 5.5
PHI, PHI_BAND = 0.5, (0.35, 0.65)

BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": CARD, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TXT, "axes.grid": True, "grid.color": GRID,
                     "font.family": "Segoe UI", "font.size": 11, "axes.titlecolor": TXT, "legend.frameon": False,
                     "axes.spines.top": False, "axes.spines.right": False})


def res(name):
    p = HERE / "runs" / name / "result.json"
    if not p.exists():
        return None
    r = json.loads(p.read_text())
    return r if r.get("ok") else None


def tyre_ratio(k0, kw, phi=PHI):
    return 1.0 / (phi * k0 / kw + (1.0 - phi))


def main():
    out = {"study_A_drive_vs_regen": {}, "study_B_wear": {}, "assumptions": {
        "tread_compliance_share_phi": PHI, "rubber": "Mooney-Rivlin C10=0.55, C01=0.10 MPa (cap), G~1.3 MPa",
        "contact_pressure_MPa": 0.30, "road_mu": 1.0, "shear_mm": 0.30}}
    # ---------------- study A
    labels, kd, kr = [], [], []
    for key in DESIGNS:
        d, r = res(f"A_{key}_drive"), res(f"A_{key}_regen")
        if not (d and r):
            continue
        ratio = min(d["k"], r["k"]) / max(d["k"], r["k"])
        out["study_A_drive_vs_regen"][key] = {"K_drive": round(d["k"], 2), "K_regen": round(r["k"], 2),
                                              "regen_over_drive": round(r["k"] / d["k"], 3), "symmetry": round(ratio, 3)}
        labels.append(key.split("_", 1)[1].replace("_", " ")); kd.append(d["k"]); kr.append(r["k"])
    if labels:
        fig, ax = plt.subplots(figsize=(10, 4.8))
        x = np.arange(len(labels))
        ax.bar(x - 0.18, kd, 0.36, color=YEL, label="drive (launch)")
        ax.bar(x + 0.18, kr, 0.36, color=CYN, label="regen")
        for i in range(len(labels)):
            ax.text(x[i], max(kd[i], kr[i]) + 1, f"{kr[i] / kd[i]:.2f}", ha="center", color=TXT, fontweight="bold")
        ax.set_xticks(x, labels, fontsize=10)
        ax.set_ylabel("tangential stiffness, 3-block row (N/mm)")
        ax.set_title("ANSYS: drive vs regen stiffness of the tread block (label = regen / drive)", loc="left", fontweight="bold")
        ax.legend(loc="lower right")
        fig.tight_layout(); fig.savefig(HERE / "fea_A_drive_vs_regen.png", dpi=150); plt.close(fig)

    # ---------------- study B
    coded = {w: res(f"B_coded_w{w:.2f}".replace(".", "p")) for w in WEAR_MM}
    plain = {w: res(f"B_plain_w{w:.2f}".replace(".", "p")) for w in WEAR_MM}
    ws = [w for w in WEAR_MM if coded[w] and plain[w]]
    if len(ws) >= 3:
        kc = np.array([coded[w]["k"] for w in ws]); kp = np.array([plain[w]["k"] for w in ws])
        wf = np.array(ws) / TREAD
        rc, rp = tyre_ratio(kc[0], kc), tyre_ratio(kp[0], kp)
        band = [tyre_ratio(kc[0], kc, f) for f in PHI_BAND]
        code_effect = (kc / kp) / (kc[0] / kp[0])   # coded/plain normalised: isolates the designed steps
        out["study_B_wear"] = {"wear_frac": [round(v, 3) for v in wf], "K_coded": [round(v, 2) for v in kc],
                               "K_plain": [round(v, 2) for v in kp], "tyre_ratio_coded": [round(v, 4) for v in rc],
                               "tyre_ratio_plain": [round(v, 4) for v in rp],
                               "code_effect": [round(v, 4) for v in code_effect]}
        fig, ax = plt.subplots(1, 2, figsize=(12, 4.8))
        ax[0].plot(100 * wf, kc, "o-", color=YEL, lw=2.2, label="E-TORQ BiDi (sipes + tie-bars)")
        ax[0].plot(100 * wf, kp, "o--", color=STEEL, lw=1.8, label="same block, no coded features")
        for wv in (50, 72.7):
            ax[0].axvline(wv, color=CYN, ls=":", lw=1)
        ax[0].set_xlabel("tread wear (%)"); ax[0].set_ylabel("block-row stiffness (N/mm)")
        ax[0].set_title("ANSYS: tread stiffness vs wear", loc="left", fontweight="bold"); ax[0].legend(fontsize=10, labelcolor=TXT)
        ax[1].fill_between(100 * wf, band[0], band[1], color=YEL, alpha=0.12, label=f"tread share of compliance {PHI_BAND[0]}–{PHI_BAND[1]}")
        ax[1].plot(100 * wf, rc, "o-", color=YEL, lw=2.2, label=f"tyre slip stiffness, BiDi (tread share {PHI})")
        ax[1].plot(100 * wf, rp, "o--", color=STEEL, lw=1.6, label="same, no sipes / tie-bars")
        ax[1].plot(100 * wf, code_effect, "s-", color=CYN, lw=1.8, label="sipes + tie-bars effect (≈ none)")
        ax[1].set_xlabel("tread wear (%)"); ax[1].set_ylabel("ratio to new tyre")
        ax[1].set_title("What the motor sees: slip-stiffness signature", loc="left", fontweight="bold"); ax[1].legend(fontsize=9, labelcolor=TXT)
        fig.tight_layout(); fig.savefig(HERE / "fea_B_wear_code.png", dpi=150); plt.close(fig)
    # ---------------- studies C (hidden sipe), D (wall sweep), E (emerging groove)
    def series(prefix, wears):
        return {w: res(f"{prefix}_w{w:.2f}".replace(".", "p")) for w in wears}
    hid = series("C_hidden", [0.0, 2.0, 2.5, 3.0, 3.5, 4.25])
    emg = series("E_emerging", [0.0, 2.5, 3.0, 3.5])
    out["study_C_hidden_sipe_vs_plain"] = {round(w / TREAD, 3): round(r["k"] / plain[w]["k"], 4) for w, r in hid.items() if r and plain.get(w)}
    out["study_E_emerging_groove_vs_plain"] = {round(w / TREAD, 3): round(r["k"] / plain[w]["k"], 4) for w, r in emg.items() if r and plain.get(w)}
    walls = {}
    for lead, trail in ((5, 20), (8, 16), (10, 14), (12.5, 12.5)):
        if (lead, trail) == (5, 20):
            d, r = res("A_D_BiDi_full_drive"), res("A_D_BiDi_full_regen")
        elif (lead, trail) == (12.5, 12.5):
            d, r = res("A_E_symmetric_reference_drive"), res("A_E_symmetric_reference_regen")
        else:
            d, r = res(f"D_walls_{lead}_{trail}_drive"), res(f"D_walls_{lead}_{trail}_regen")
        if d and r:
            walls[f"{lead}/{trail}"] = {"K_drive": round(d["k"], 2), "K_regen": round(r["k"], 2), "regen_over_drive": round(r["k"] / d["k"], 3)}
    out["study_D_wall_draft_sweep"] = walls
    if walls:
        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        diffs = [abs(float(k.split("/")[1]) - float(k.split("/")[0])) for k in walls]
        vals = [v["regen_over_drive"] for v in walls.values()]
        ax.plot(diffs, vals, "o-", color=YEL, lw=2.4, ms=8)
        for x_, y_, k in zip(diffs, vals, walls):
            ax.annotate(f"{k}°  →  {y_:.2f}", (x_, y_), xytext=(8, 6), textcoords="offset points", color=TXT, fontsize=10)
        ax.axhline(1.0, color=CYN, ls=":", lw=1)
        ax.set_xlabel("wall-draft difference, trailing − leading (deg)"); ax.set_ylabel("regen / drive stiffness")
        ax.set_title("ANSYS: symmetric walls equalise launch and regen", loc="left", fontweight="bold")
        ax.invert_xaxis(); fig.tight_layout(); fig.savefig(HERE / "fea_D_wall_sweep.png", dpi=150); plt.close(fig)
    (HERE / "fea_summary.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()

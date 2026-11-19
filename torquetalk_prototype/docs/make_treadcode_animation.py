"""Animated GIF: the motor reading a TreadCode as the wheel turns (real decoder on a simulated stream)."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from torquetalk.treadcode import BINS, TreadDecoder, VibrationScenario, circ_xcorr, synthesize, template

BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 12, "text.color": TXT})

book = np.load(ROOT / "results" / "treadcode_codebook.npy")
TRUE = 3
sig = synthesize(VibrationScenario(seq=book[TRUE], wear_stage=0, road_noise=1.5, duration_s=14.0, hall_edges_per_rev=138, seed=42))
dec = TreadDecoder(book, sig["fs"])
FR = 60
cuts = np.linspace(len(sig["acc"]) * 0.03, len(sig["acc"]) - 1, FR).astype(int)
frames, pos = [], 0
for c in cuts:
    for a, th in zip(sig["acc"][pos:c], sig["theta"][pos:c]):
        dec.push(a, th)
    pos = c
    p = dec.profile()
    scores = np.array([max(circ_xcorr(p, dec.T0[i]).max(), circ_xcorr(p, dec.T1[i]).max()) for i in range(len(book))])
    r = dec.decode()
    frames.append((p.copy(), scores, r))

fig = plt.figure(figsize=(10, 5.6), facecolor=BG)
fig.text(0.03, 0.94, "TreadCode™: the motor reads the tyre's barcode as the wheel turns", fontsize=15, fontweight="bold", color=TXT)
ax1 = fig.add_axes([0.06, 0.55, 0.9, 0.3], facecolor=CARD)
ax2 = fig.add_axes([0.06, 0.1, 0.62, 0.32], facecolor=CARD)
for ax in (ax1, ax2):
    for s_ in ax.spines.values(): s_.set_color(GRID)
    ax.tick_params(colors=MUTED)
status = fig.text(0.71, 0.32, "", fontsize=15, fontweight="bold", color=MUTED, va="top")
sub = fig.text(0.71, 0.2, "", fontsize=11, color=MUTED, va="top")


def draw(k):
    p, scores, r = frames[k]
    ax1.clear(); ax1.set_facecolor(CARD)
    ang = np.arange(BINS) / BINS * 360
    ax1.plot(ang, p, color=CYN, lw=1.2, label="vibration averaged by wheel angle")
    if r["margin"] > 0.04:                     # overlay the matched template once it emerges
        best = r["id"]; T = template(book[best], r["wear_stage"])
        shift = int(np.argmax(circ_xcorr(p, T)))
        ax1.plot(ang, np.roll(T, shift) * 0.9, color=YEL, lw=1.2, alpha=0.85, label=f"tyre #{best} barcode")
    ax1.set_xlim(0, 360); ax1.set_yticks([]); ax1.set_xlabel("wheel angle (deg)", color=MUTED)
    ax1.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, frameon=False, labelcolor=TXT, fontsize=10)
    ax1.set_title(f"{r['revs']:.0f} wheel revolutions", loc="left", color=MUTED, fontsize=11)
    ax2.clear(); ax2.set_facecolor(CARD)
    cols = [YEL if (i == r["id"] and r["margin"] >= 0.08) else STEEL for i in range(len(book))]
    ax2.bar(range(len(book)), scores, color=cols)
    ax2.set_ylim(0, 0.8); ax2.set_xticks(range(len(book))); ax2.set_xlabel("candidate tyre ID", color=MUTED)
    ax2.set_ylabel("match", color=MUTED); ax2.tick_params(colors=MUTED)
    if r["margin"] >= 0.08 and r["wear_margin"] >= 0.03:
        status.set_text(f"Tyre #{r['id']} · {'new tread' if r['wear_stage'] == 0 else '≥50 % worn'}"); status.set_color(YEL)
        sub.set_text(f"genuine E-TORQ · margin {r['margin']:.2f}\nzero electronics in the tyre")
    else:
        status.set_text("reading…"); status.set_color(MUTED)
        sub.set_text(f"margin {max(r['margin'], 0):.2f} (needs 0.08)\nroad noise averaging away")
    return []


anim = FuncAnimation(fig, draw, frames=FR, interval=90)
out = ROOT / "docs" / "media" / "treadcode.gif"
anim.save(out, writer=PillowWriter(fps=11), dpi=80, savefig_kwargs={"facecolor": BG})
print("wrote", out, out.stat().st_size // 1024, "kB", "final:", frames[-1][2])

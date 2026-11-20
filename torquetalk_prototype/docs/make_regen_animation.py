"""Animated GIF: same wet painted marking, strong regen — without vs with Equa Sense (Feel) (real simulation data)."""
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from torquetalk.firmware import TorqueTalk
from torquetalk.physics import BiDiTyre, Scooter, load_passport, simulate_wet_regen

BG, CARD, TXT, MUTED, GRID = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 12, "text.color": TXT})

pp = load_passport(); tyre, sc = BiDiTyre(pp), Scooter()
base = simulate_wet_regen(tyre, sc, lambda: TorqueTalk(pp), False)
tt = simulate_wet_regen(tyre, sc, lambda: TorqueTalk(pp), True)
r = tyre.rolling_radius_m if hasattr(tyre, "rolling_radius_m") else 0.233
n = min(len(base["t"]), len(tt["t"]))
FR = 72
idx = np.linspace(0, n - 1, FR).astype(int)
dt = np.diff(base["t"][:n], prepend=0)
ang_b = np.cumsum(base["wheel_v"][:n] / 0.233 * dt)
ang_t = np.cumsum(tt["wheel_v"][:n] / 0.233 * dt)
pos = np.cumsum(tt["v"][:n] * dt)
patch_from, patch_to = 8.0, 40.0

fig = plt.figure(figsize=(10, 5.6), facecolor=BG)
axw = fig.add_axes([0.03, 0.42, 0.94, 0.5]); axw.set_xlim(0, 10); axw.set_ylim(0, 3.2); axw.axis("off")
axs = fig.add_axes([0.08, 0.1, 0.88, 0.27], facecolor=CARD)
for s_ in axs.spines.values(): s_.set_color(GRID)
axs.tick_params(colors=MUTED); axs.set_xlim(0, base["t"][n - 1]); axs.set_ylim(-3, 105)
axs.set_ylabel("rear slip %", color=MUTED); axs.set_xlabel("time (s)", color=MUTED); axs.grid(color=GRID)
fig.text(0.03, 0.95, "Wet painted marking (μ 0.25) + strong regen at 50 km/h", color=TXT, fontsize=16, fontweight="bold")
lb, = axs.plot([], [], color=STEEL, lw=2.2, ls="--", label="without Equa Sense")
lt, = axs.plot([], [], color=YEL, lw=2.6, label="with Equa Sense (Feel)")
axs.legend(loc="upper left", frameon=False, labelcolor=TXT, fontsize=11)


def wheel(ax, cx, cy, R, ang, col):
    ax.add_patch(plt.Circle((cx, cy), R, color="#0b0d10", ec=col, lw=3))
    for k in range(5):
        a = ang + k * 2 * math.pi / 5
        ax.plot([cx, cx + 0.8 * R * math.cos(a)], [cy, cy + 0.8 * R * math.sin(a)], color=STEEL, lw=2)
    ax.add_patch(plt.Circle((cx, cy), 0.12, color=col))


def frame(k):
    i = idx[k]
    axw.clear(); axw.set_xlim(0, 10); axw.set_ylim(0, 3.2); axw.axis("off")
    x = pos[i]
    for lane_y, ang, label, col, locked in ((2.25, -ang_b[i], "Without Equa Sense", STEEL,
                                             base["wheel_v"][i] < 0.2 * max(base["v"][i], 0.1) and base["v"][i] > 1),
                                            (0.75, -ang_t[i], "With Equa Sense · Feel", YEL, False)):
        axw.plot([0, 10], [lane_y - 0.62, lane_y - 0.62], color=GRID, lw=2)
        x0, x1 = 3.0 + (patch_from - x) * 0.25, 3.0 + (patch_to - x) * 0.25
        if x1 > 0 and x0 < 10:
            axw.fill_between([max(x0, 0), min(x1, 10)], lane_y - 0.66, lane_y - 0.58, color=CYN, alpha=0.6)
        wheel(axw, 3.0, lane_y, 0.55, ang, col)
        axw.text(4.0, lane_y + 0.2, label, color=col, fontsize=14, fontweight="bold")
        if locked:
            axw.text(4.0, lane_y - 0.25, "REAR WHEEL LOCKED: skid", color=TXT, fontsize=12, fontweight="bold")
        elif label.startswith("With") and tt["flag"][i] > 0:
            axw.text(4.0, lane_y - 0.25, f"low grip caught · regen {tt['scale'][i] * 100:.0f} %", color=CYN, fontsize=12)
    lb.set_data(base["t"][:i + 1], -100 * base["kappa"][:i + 1])
    lt.set_data(tt["t"][:i + 1], -100 * tt["kappa"][:i + 1])
    return []


anim = FuncAnimation(fig, frame, frames=FR, interval=70)
out = ROOT / "docs" / "media" / "wet_regen.gif"
out.parent.mkdir(parents=True, exist_ok=True)
anim.save(out, writer=PillowWriter(fps=14), dpi=80, savefig_kwargs={"facecolor": BG})
print("wrote", out, out.stat().st_size // 1024, "kB")

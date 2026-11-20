"""Technical figure for the Round 1 slide: (a) tyre cross-section from the FEA geometry, (b) unrolled tread with the
Signature pitch code of tyre #3. Engineering-drawing style: white, greys, one navy, one orange accent.
  python tools/slide_figure.py  ->  slide_assets/tech_figure.png
"""
import json
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "torquetalk_prototype"))
from tyre_fea.model import TyreModel  # noqa: E402

NAVY, ORANGE, INK, GREY = "#12355B", "#D9480F", "#1F2328", "#6B7280"
MAT = {"tread": "#3B3F45", "base": "#6B7078", "sidewall": "#8F949B", "apex": "#B8BCC2", "liner": "#D7DAE0"}
plt.rcParams.update({"font.family": "Segoe UI", "font.size": 8, "text.color": INK})


def badge(ax, x, y, n, color=NAVY, r=2.6):
    ax.add_patch(Circle((x, y), r, color=color, zorder=10))
    ax.text(x, y - 0.15, str(n), ha="center", va="center", color="white", fontsize=7.5, fontweight="bold", zorder=11)


def section(ax):
    tm = TyreModel("fig", structure="spine", n_s=22)
    phis, R, Y = tm.section()
    for i in range(len(phis) - 1):
        pm = 0.5 * (phis[i] + phis[i + 1])
        for l in range(4):
            mat = tm.material(pm, l)
            for s in (1, -1):
                ax.add_patch(Polygon([(s * Y[i, l], R[i, l]), (s * Y[i + 1, l], R[i + 1, l]),
                                      (s * Y[i + 1, l + 1], R[i + 1, l + 1]), (s * Y[i, l + 1], R[i, l + 1])],
                                     closed=True, fc=MAT[mat], ec=MAT[mat], lw=0.3))
    for s in (1, -1):                                       # carcass cords (inner surface) and aramid breaker
        ax.plot(s * Y[:, 0], R[:, 0], color=NAVY, lw=1.4)
        m = phis < 55
        ax.plot(s * Y[m, 2], R[m, 2], color=ORANGE, lw=2.0)
        ax.add_patch(Circle((s * (Y[-1, 1] + 1.5), R[-1, 1] + 2.5), 2.6, fc="#4A4F57", ec="none"))   # bead wire
        ax.plot([s * 25, s * 27.5, s * 33, s * 35], [152.4, 152.4, 158, 166], color=GREY, lw=1.2)   # rim profile
    ax.plot([-25, 25], [152.4, 152.4], color=GREY, lw=1.2)
    ax.text(0, 154.5, "rim 12 in", ha="center", color=GREY, fontsize=6.5)
    yt, rt = -Y[5, 4], R[5, 4]                               # tread surface, left of the crown
    badge(ax, yt - 13, rt + 4, 1)
    ax.annotate("", xy=(yt + 0.5, rt - 0.5), xytext=(yt - 10.5, rt + 3), arrowprops=dict(arrowstyle="-", color=NAVY, lw=0.8))
    yb = Y[6, 2]; rb = R[6, 2]
    badge(ax, yb + 14, rb + 6, 3, ORANGE)
    ax.annotate("", xy=(yb, rb), xytext=(yb + 12, rb + 5), arrowprops=dict(arrowstyle="-", color=ORANGE, lw=0.8))
    ax.text(-52, 243, "a  Cross-section, 90/90-12", fontsize=8, fontweight="bold", color=INK)
    ax.text(-52, 147.5, "nylon carcass", color=NAVY, fontsize=6.8)
    ax.text(18, 147.5, "aramid breaker", color=ORANGE, fontsize=6.8)
    ax.set_xlim(-54, 54); ax.set_ylim(145, 247); ax.set_aspect("equal"); ax.axis("off")


def tread(ax):
    code = json.loads((ROOT / "codebook.json").read_text())[3]
    lens = [(0.85, 1.0, 1.15)[c] for c in code]
    hidden = {2, 8, 13, 19, 25, 30}
    n = 12                                                  # show 12 of the 34 pitches
    scale = 9.0
    x = 0.0
    W, wall = 20.0, math.tan(math.radians(12.5)) * 4.0     # block width (mm, drawing units), symmetric 12.5 deg walls
    edges = []
    for k in range(n):
        p = lens[k] * scale
        g = 0.28 * p                                        # groove share of the pitch
        bx0, bx1 = x + g / 2, x + p - g / 2
        ax.add_patch(Polygon([(bx0, 0), (bx1, 0), (bx1 - wall * 0.35, W), (bx0 + wall * 0.35, W)], closed=True,
                             fc="#3B3F45", ec="#3B3F45"))
        if k in hidden:                                     # emerging groove (opens at 50 % wear)
            xm = x + p / 2
            ax.plot([xm, xm], [2, W - 2], color=ORANGE, lw=1.1, ls=(0, (2, 1.5)))
        edges.append(bx0)
        if k in hidden:
            edges.append(x + p / 2)
        x += p
    for e in edges:                                         # the barcode the motor reads
        ax.plot([e, e], [-9, -3], color=NAVY, lw=1.3)
    ax.text(0, -13.5, "groove-edge positions = the barcode the motor reads (tyre #3)", color=NAVY, fontsize=6.8)
    ax.text(x - 0.5, W + 3.5, "orange: hidden groove, opens at 50 % wear", color=ORANGE, fontsize=6.8, ha="right")
    badge(ax, -4, W / 2, 2)
    badge(ax, -4, -6, 4)
    ax.text(0, W + 12, "b  Tread, unrolled (12 of 34 pitches)", fontsize=8, fontweight="bold", color=INK)
    ax.text(0, W + 3.5, "symmetric 12.5° block walls", color=GREY, fontsize=6.8)
    ax.set_xlim(-8, x + 1); ax.set_ylim(-17, W + 16); ax.set_aspect("equal"); ax.axis("off")


fig = plt.figure(figsize=(6.2, 2.55), dpi=300)
section(fig.add_axes([0.0, 0.0, 0.36, 1.0]))
tread(fig.add_axes([0.38, 0.06, 0.62, 0.88]))
out = ROOT / "slide_assets" / "tech_figure.png"
fig.savefig(out, dpi=300, facecolor="white")
print("wrote", out)

"""Draws hardware/wiring_diagram.png (TorqueTalk box on an e-scooter)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

BG, CARD, TXT, MUTED, LINE = "#0E1013", "#171B21", "#F1F3F6", "#A3ACB8", "#2A3038"
YEL, CYN, STEEL = "#FFC20E", "#22C7E8", "#7A8491"
plt.rcParams.update({"font.family": "Calibri", "font.size": 11})

fig, ax = plt.subplots(figsize=(14, 8.2))
fig.patch.set_facecolor(BG); ax.set_facecolor(BG); ax.set_xlim(0, 14); ax.set_ylim(0, 8.2); ax.axis("off")


def box(x, y, w, h, title, lines, edge=LINE, tcol=TXT):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12", fc=CARD, ec=edge, lw=1.6))
    ax.text(x + 0.18, y + h - 0.32, title, color=tcol, fontsize=13, fontweight="bold", va="center")
    for i, ln in enumerate(lines):
        ax.text(x + 0.18, y + h - 0.72 - i * 0.34, ln, color=MUTED, fontsize=10.5, va="center")


def wire(x0, y0, x1, y1, col, label=None, lx=None, ly=None):
    ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color=col, lw=2))
    if label:
        ax.text(lx if lx is not None else (x0 + x1) / 2, ly if ly is not None else (y0 + y1) / 2 + 0.14, label,
                color=col, fontsize=10, ha="center", fontweight="bold")


ax.text(0.3, 7.85, "TorqueTalk box — wiring on an e-scooter (no sensors in the tyre)", color=TXT, fontsize=17, fontweight="bold")
ax.text(0.3, 7.48, "Yellow = signals from what is already on the scooter · Cyan = TorqueTalk outputs", color=MUTED, fontsize=11)

box(5.0, 2.6, 4.0, 3.9, "ESP32 DevKitC", ["TorqueTalk core (C++, 596 B state)", "1 kHz Grip-Aware Regen", "50 Hz slip-signature estimator",
                                           "Tyre passport (passport.h)", "Wi-Fi AP 'TorqueTalk' -> phone", "USB: HIL test / logging"],
    edge=CYN, tcol=CYN)
box(0.3, 5.4, 3.7, 1.6, "Rear hub motor", ["hall line (5 V) -> 10k/20k divider", "-> GPIO34 (rear wheel speed)"], edge=YEL)
box(0.3, 3.4, 3.7, 1.6, "Front wheel", ["US1881 hall switch + 6 magnets", "on disc bolts -> GPIO35"], edge=YEL)
box(0.3, 1.0, 3.7, 1.9, "Battery line (72 V)", ["ACS758-100B current -> GPIO32", "100k/4.3k divider -> GPIO33", "motor torque = V·I·eff / ω"], edge=YEL)
box(10.0, 5.2, 3.7, 1.8, "Motor controller", ["regen-limit input (0-3.3 V)", "<- GPIO25 PWM + RC 10k/10µF", "(or CAN on smart controllers)"], edge=CYN)
box(10.0, 2.9, 3.7, 1.7, "Rider's phone", ["Wi-Fi: TorqueTalk", "http://192.168.4.1", "wear stage · pressure · grip"], edge=CYN)
box(10.0, 0.6, 3.7, 1.7, "Power + ambient", ["9-90 V -> 5 V DC-DC -> VIN", "10k NTC -> GPIO39", "LED GPIO2 = low grip"], edge=STEEL)

wire(4.0, 6.2, 5.0, 5.6, YEL, "ω rear", 4.5, 6.1)
wire(4.0, 4.2, 5.0, 4.4, YEL, "ω front", 4.5, 4.45)
wire(4.0, 1.9, 5.0, 3.1, YEL, "V, I", 4.45, 2.6)
wire(9.0, 5.6, 10.0, 6.0, CYN, "regen scale", 9.5, 6.05)
wire(9.0, 4.2, 10.0, 3.8, CYN, "Wi-Fi", 9.5, 4.25)
wire(10.0, 1.5, 9.0, 3.0, STEEL)

ax.text(5.0, 2.2, "All grounds common. Twist hall/ADC wires,", color=MUTED, fontsize=10)
ax.text(5.0, 1.9, "route them away from motor phase cables.", color=MUTED, fontsize=10)
ax.text(5.0, 1.5, "Bench first: HIL mode over USB", color=YEL, fontsize=10, fontweight="bold")
ax.text(5.0, 1.2, "before touching a scooter.", color=YEL, fontsize=10, fontweight="bold")
out = Path(__file__).resolve().parent / "wiring_diagram.png"
fig.savefig(out, dpi=150, facecolor=BG)
print("wrote", out)

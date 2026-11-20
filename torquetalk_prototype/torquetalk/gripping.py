"""GripPing™ — the motor 'knocks' on the road to measure grip before the rider brakes.

While cruising, the firmware superimposes a tiny torque doublet (+dT for 25 ms, -dT for 25 ms:
zero net impulse, ~0.02 km/h speed ripple) and measures the slip it produces.  In the linear
region slip = force / Cx; on a low-friction surface the same probe force is a large fraction
of the available grip, so the tyre slips disproportionately (and its slope is lower).  The
ratio R = measured slip / expected dry slip maps to the friction coefficient via the tyre
passport's ping table.  When regen is requested, the regen torque starts *inside* the
measured grip instead of waiting for a slip spike.

Reference implementation (plain floats, fixed state) — ported to C++ in gripping.h.
"""
from __future__ import annotations

import math

PING_PERIOD = 0.5         # s between probes while cruising
PING_F = 0.15             # probe force as a fraction of rear load (Fx/Fz)
T_BASE, T_PLUS, T_MINUS, T_SETTLE = 0.020, 0.060, 0.060, 0.030
MEAS_LAST = 0.020         # average slip over the last 20 ms of the + phase (slip has settled)
EPS = 1e-4                # timer tolerance (float/double parity with the C++ port)
CRUISE_MAX_F = 0.12       # only probe when the drive force is small (covers cruise drag up to ~60 km/h)
G = 9.81
C_SHAPE = 1.65


def ping_table(f: float = PING_F) -> list[list[float]]:
    """R(mu) for the passport: slip at probe force / linear dry slip (Pacejka-style tyre model,
    to be replaced by rig-measured values for each SKU)."""
    rows = []
    for mu in (0.10, 0.12, 0.15, 0.18, 0.22, 0.26, 0.30, 0.35, 0.45, 0.55, 0.7, 0.9, 1.1):
        u = min(f / mu, 0.999)
        cx_ratio = 0.8 + 0.2 * min(mu / 0.9, 1.0)
        r = math.tan(math.asin(u) / C_SHAPE) * C_SHAPE * mu / f / cx_ratio
        rows.append([round(r, 4), mu])
    rows.sort()
    return rows


class GripPing:
    def __init__(self, table, radius, mass=200.0, rear_share=0.62, v_min=4.0):
        self.table = table          # 2-D passport table (or legacy [[R, mu], ...])
        self.r, self.m, self.share, self.v_min = radius, mass, rear_share, v_min
        self.state, self.t = "IDLE", 0.0
        self.since = 0.0
        self.k_base = self.k_plus = 0.0
        self.n_base = self.n_plus = 0
        self.dT = 0.0
        self.mu_est = 0.9           # optimistic until measured
        self.mu_age = 99.0
        self.last_R = 1.0
        self.pings = 0
        self.history = []
        self.v_last = 10.0

    def _mu_from_R(self, R: float, v: float | None = None) -> float:
        """Invert the ping table. 2-D passport table {speeds_kmh, mu, R[speed][mu]} (R falls as mu rises),
        or a legacy 1-D [[R, mu], ...] list."""
        tb = self.table
        if isinstance(tb, dict):
            sp, mus, RR = tb["speeds_kmh"], tb["mu"], tb["R"]
            kmh = (v if v is not None else self.v_last) * 3.6
            kmh = min(max(kmh, sp[0]), sp[-1])
            j = 0
            while j < len(sp) - 2 and kmh > sp[j + 1]:
                j += 1
            f = (kmh - sp[j]) / (sp[j + 1] - sp[j])
            col = [RR[j][i] + f * (RR[j + 1][i] - RR[j][i]) for i in range(len(mus))]
            # mus ascending -> col descending; walk from low grip upwards
            if R >= col[0]:
                return mus[0]
            for i in range(len(mus) - 1):
                if col[i] >= R >= col[i + 1]:
                    return mus[i] + (mus[i + 1] - mus[i]) * (col[i] - R) / (col[i] - col[i + 1])
            return mus[-1]
        if R <= tb[0][0]:
            return tb[0][1]
        for (r0, m0), (r1, m1) in zip(tb, tb[1:]):
            if R <= r1:
                return m0 + (m1 - m0) * (R - r0) / (r1 - r0)
        return tb[-1][1]

    def step(self, slip: float, a_hat: float, base_torque: float, regen: bool, v: float, dt: float) -> float:
        """Call at 1 kHz. slip = bias-corrected measured slip. Returns torque to ADD to the motor command."""
        fz = self.m * G * self.share
        self.mu_age += dt
        cruising = (not regen) and v > self.v_min and abs(base_torque / self.r / fz) < CRUISE_MAX_F
        if not cruising:
            self.state, self.t = "IDLE", 0.0
            return 0.0
        self.since += dt
        self.v_last = v
        if self.state == "IDLE":
            if self.since >= PING_PERIOD - EPS:
                self.state, self.t, self.k_base, self.n_base = "BASE", 0.0, 0.0, 0
            return 0.0
        self.t += dt
        if self.state == "BASE":
            self.k_base += slip; self.n_base += 1
            if self.t >= T_BASE - EPS:
                self.dT = PING_F * fz * self.r
                self.state, self.t, self.k_plus, self.n_plus = "PLUS", 0.0, 0.0, 0
            return 0.0
        if self.state == "PLUS":
            if self.t > T_PLUS - MEAS_LAST + EPS:
                self.k_plus += slip; self.n_plus += 1
            if self.t >= T_PLUS - EPS:
                self.state, self.t = "MINUS", 0.0
                return -self.dT
            return self.dT
        if self.state == "MINUS":
            if self.t >= T_MINUS - EPS:
                self.state, self.t = "SETTLE", 0.0
                return 0.0
            return -self.dT
        if self.state == "SETTLE":
            if self.t >= T_SETTLE - EPS:
                dk = self.k_plus / max(self.n_plus, 1) - self.k_base / max(self.n_base, 1)
                expected = a_hat * PING_F
                self.last_R = dk / expected if expected > 0 else 1.0
                # "quick to fear, slow to trust": a single low-grip ping acts at once; higher grip needs the
                # median of the last three pings (rejects a lone optimistic outlier). R rises as grip falls.
                self.recent = (getattr(self, "recent", []) + [self.last_R])[-3:]
                med = sorted(self.recent)[len(self.recent) // 2] if len(self.recent) != 2 else sum(self.recent) / 2
                self.mu_est = self._mu_from_R(max(self.last_R, med), v)
                self.mu_age = 0.0
                self.pings += 1
                self.history.append(self.last_R)
                self.state, self.since = "IDLE", 0.0
            return 0.0
        return 0.0

    def regen_preset(self, request_torque: float, margin: float = 0.85) -> float:
        """Scale (0..1) so the regen force starts within `margin` of the measured grip."""
        if self.mu_age > 1.0 or request_torque >= 0:
            return 1.0
        fz_regen = self.m * G * self.share * 0.9          # rear unloads under braking
        f_allowed = margin * self.mu_est * fz_regen
        return max(0.05, min(1.0, f_allowed * self.r / abs(request_torque)))

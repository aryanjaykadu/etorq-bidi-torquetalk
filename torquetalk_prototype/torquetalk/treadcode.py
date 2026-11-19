"""TreadCode™ — the tread pitch sequence as a mechanical barcode, read by the motor.

Physics: every lateral-groove edge that enters the contact patch gives the wheel a small
impact (a damped carcass/tread resonance).  The *spacing* of those edges is the tyre's
variable pitch sequence (34 pitches of 0.85/1.00/1.15) — chosen for low noise, and here
also chosen to spell an ID.  Emerging (hidden) grooves open at 50 % wear and add extra
edges, so the barcode itself changes: ID + wear stage, molded in rubber.

Reading: the hub motor already knows the wheel angle.  The firmware bins the vibration
envelope by wheel angle over many revolutions ("synchronous averaging", the gearbox-
diagnostics trick): everything locked to the tread adds up, road noise averages away.
Motor-locked orders (cogging) are notched out, then the averaged profile is matched
against every code in the codebook at every rotation.

This file is the reference implementation (numpy); treadcode.h is the on-device C++ port.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

N_PITCH = 34
LENGTHS = (0.85, 1.00, 1.15)
BINS = 720                      # angle bins per revolution (0.5 deg)
HIDDEN_PITCHES = (2, 8, 13, 19, 25, 30)   # pitches with an emerging groove (opens at 50 % wear)
MOTOR_ORDERS = (23, 46, 69, 92, 115, 138)  # hub motor: 23 pole pairs -> cogging/commutation orders


# ------------------------------------------------------------------ codebook
def edges_deg(seq: np.ndarray, wear_stage: int = 0) -> np.ndarray:
    """Angles (deg) of the groove edges for a pitch sequence (+ emerging grooves when worn)."""
    lengths = np.array([LENGTHS[s] for s in seq])
    pitch = 360.0 * lengths / lengths.sum()
    starts = np.concatenate([[0.0], np.cumsum(pitch)[:-1]])
    e = list(starts)
    if wear_stage >= 1:
        e += [starts[i] + 0.5 * pitch[i] for i in HIDDEN_PITCHES]
    return np.sort(np.array(e))


def template(seq, wear_stage=0, width_bins=1.5) -> np.ndarray:
    """Angle-domain impulse template (Gaussian blobs at edges), zero-mean, unit norm."""
    t = np.zeros(BINS)
    idx = np.arange(BINS)
    for a in edges_deg(seq, wear_stage):
        c = a / 360.0 * BINS
        d = (idx - c + BINS / 2) % BINS - BINS / 2
        t += np.exp(-0.5 * (d / width_bins) ** 2)
    t -= t.mean()
    return t / np.linalg.norm(t)


def circ_xcorr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.real(np.fft.ifft(np.fft.fft(a) * np.conj(np.fft.fft(b))))


def valid_sequence(seq) -> bool:
    run = 1
    for i in range(1, 2 * len(seq)):
        run = run + 1 if seq[i % len(seq)] == seq[(i - 1) % len(seq)] else 1
        if run > 3:
            return False
    return True


def tonal_peak_db(seq) -> float:
    """NVH metric: worst tonal order of the edge impulse train vs a uniform-pitch tread (dB)."""
    e = np.deg2rad(edges_deg(seq))
    orders = np.arange(1, 6 * N_PITCH)
    amp = np.abs(np.exp(1j * np.outer(orders, e)).sum(axis=1))
    return 20 * math.log10(amp.max() / N_PITCH)


def make_codebook(k: int = 16, candidates: int = 3000, seed: int = 4) -> tuple[np.ndarray, dict]:
    """Greedy selection of k low-noise sequences with minimal worst-case cross-correlation."""
    rng = np.random.default_rng(seed)
    pool, tonal = [], []
    base = np.array([0] * 11 + [1] * 12 + [2] * 11)          # same circumference for all codes
    while len(pool) < candidates:
        s = rng.permutation(base)
        if valid_sequence(s) and tonal_peak_db(s) <= -4.0:   # every code keeps the NVH benefit
            pool.append(s)
    T = np.array([template(s) for s in pool])
    F = np.fft.fft(T, axis=1)
    chosen = [0]
    maxcorr = np.full(len(pool), -1.0)
    while len(chosen) < k:
        last = F[chosen[-1]]
        xc = np.real(np.fft.ifft(F * np.conj(last), axis=1)).max(axis=1)
        maxcorr = np.maximum(maxcorr, xc)
        maxcorr[chosen] = 9.0
        chosen.append(int(np.argmin(maxcorr)))
    book = np.array([pool[i] for i in chosen])
    # worst-case cross-correlation inside the book (any rotation), and self side-lobes
    Tb = np.array([template(s) for s in book])
    worst = 0.0
    for i in range(k):
        for j in range(k):
            if i != j:
                worst = max(worst, circ_xcorr(Tb[i], Tb[j]).max())
    side = max(np.sort(circ_xcorr(t, t))[-2] for t in Tb)
    stats = {"codes": k, "worst_cross_correlation": round(float(worst), 3),
             "worst_self_sidelobe": round(float(side), 3),
             "tonal_peak_db_range": [round(min(tonal_peak_db(s) for s in book), 1), round(max(tonal_peak_db(s) for s in book), 1)]}
    return book, stats


# ------------------------------------------------------------------ physics: what the axle feels
@dataclass
class VibrationScenario:
    seq: np.ndarray
    wear_stage: int = 0
    stiffness_ratio: float = 1.0          # ANSYS: blocks stiffen with wear -> slightly harder impacts
    v_start: float = 4.0                  # m/s
    v_end: float = 7.0
    duration_s: float = 8.0
    fs: float = 3200.0                    # ADXL345 max output rate
    radius: float = 0.2335
    road_noise: float = 1.0               # broadband random-impact road texture (relative)
    sensor_noise: float = 0.2
    cogging: float = 0.6                  # motor-locked vibration (relative)
    hall_edges_per_rev: int = 0           # 0 = magnetic encoder (rig); 138 = hub-motor halls (scooter)
    f_res: float = 420.0                  # carcass/tread resonance (Hz)
    tau: float = 0.003                    # its decay (s)
    seed: int = 0


def synthesize(sc: VibrationScenario) -> dict:
    """Vertical axle acceleration + the wheel angle the motor reports (radians, unwrapped)."""
    rng = np.random.default_rng(sc.seed)
    n = int(sc.duration_s * sc.fs)
    t = np.arange(n) / sc.fs
    v = np.linspace(sc.v_start, sc.v_end, n) * (1 + 0.03 * np.sin(2 * np.pi * 0.4 * t))
    theta = np.cumsum(v / sc.radius) / sc.fs + rng.uniform(0, 2 * np.pi)
    sig = np.zeros(n)
    k_len = int(6 * sc.tau * sc.fs)
    tk = np.arange(k_len) / sc.fs
    h = np.exp(-tk / sc.tau) * np.sin(2 * np.pi * sc.f_res * tk)
    # tread-edge impacts (exact sub-sample timing via fractional placement)
    edges = np.deg2rad(edges_deg(sc.seq, sc.wear_stage))
    revs = int(theta[-1] // (2 * np.pi)) + 2
    all_e = (edges[None, :] + 2 * np.pi * np.arange(revs)[:, None]).ravel()
    all_e = all_e[(all_e > theta[0]) & (all_e < theta[-1])]
    ti = np.interp(all_e, theta, t)
    amp_scale = sc.stiffness_ratio ** 0.5
    for tt_ in ti:
        i0 = int(tt_ * sc.fs)
        frac = tt_ * sc.fs - i0
        vv = np.interp(tt_, t, v)
        a = amp_scale * (vv / 5.0) * (1 + 0.15 * rng.standard_normal())
        hk = np.exp(-(tk - frac / sc.fs).clip(0) / sc.tau) * np.sin(2 * np.pi * sc.f_res * (tk - frac / sc.fs).clip(0))
        sig[i0:i0 + k_len] += a * hk[: max(0, min(k_len, n - i0))]
    # road texture: random impacts, not locked to the wheel
    n_road = rng.poisson(600 * sc.duration_s)
    for tt_ in rng.uniform(0, sc.duration_s, n_road):
        i0 = int(tt_ * sc.fs)
        sig[i0:i0 + k_len] += sc.road_noise * 0.6 * rng.standard_normal() * h[: max(0, min(k_len, n - i0))]
    # motor-locked vibration (cogging / commutation)
    for o, frac in zip(MOTOR_ORDERS[:2], (1.0, 0.5)):
        sig += sc.cogging * frac * np.sin(o * theta + 1.3 * o)
    sig += sc.sensor_noise * rng.standard_normal(n)
    # the angle the firmware sees
    if sc.hall_edges_per_rev:
        step = 2 * np.pi / sc.hall_edges_per_rev
        k = np.floor(theta / step)
        idx = np.flatnonzero(np.diff(k)) + 1
        t_edges = t[idx] + rng.normal(0, 20e-6, len(idx))        # 20 us edge jitter
        th_edges = k[idx] * step
        theta_meas = np.interp(t, t_edges, th_edges)              # interpolated between hall edges
    else:
        theta_meas = theta + rng.normal(0, np.deg2rad(0.1), n)    # AS5600-class magnetic encoder
    return {"t": t, "acc": sig, "theta": theta_meas, "fs": sc.fs, "theta_true": theta}


# ------------------------------------------------------------------ the decoder (reference)
class TreadDecoder:
    """Streaming decoder: band-pass -> envelope -> angle bins -> notch motor orders -> match."""

    def __init__(self, codebook: np.ndarray, fs: float, f_lo=250.0, f_hi=700.0, orders=MOTOR_ORDERS, bp_stages=1,
                 afc_orders=(), afc_mu=0.002, warmup=0):
        self.book = codebook
        self.orders = tuple(orders)
        self.stages = bp_stages            # 2 = cascaded band-pass (motor-signal path: rejects back-EMF drift)
        self.zs = [[0.0, 0.0] for _ in range(bp_stages)]
        # adaptive feed-forward canceller: removes motor-locked sinusoids BEFORE the envelope (motor-signal path)
        self.afc_orders = tuple(afc_orders)
        self.afc_w = np.zeros((len(self.afc_orders), 2))
        self.afc_mu = afc_mu
        self.warmup = warmup               # samples to let the filters settle before binning
        self.n_seen = 0
        self.fs = fs
        # 2nd-order band-pass (RBJ biquad) centred on the tread resonance
        f0 = math.sqrt(f_lo * f_hi); bw = math.log2(f_hi / f_lo)
        w0 = 2 * math.pi * f0 / fs
        alpha = math.sin(w0) * math.sinh(math.log(2) / 2 * bw * w0 / math.sin(w0))
        a0 = 1 + alpha
        self.b = (alpha / a0, 0.0, -alpha / a0)
        self.a = (-2 * math.cos(w0) / a0, (1 - alpha) / a0)
        self.env = 0.0
        self.ke = 1 - math.exp(-1 / (fs * 0.0008))     # 0.8 ms envelope follower
        self.acc = np.zeros(BINS); self.cnt = np.zeros(BINS)
        self.T0 = np.array([template(s, 0) for s in codebook])
        self.T1 = np.array([template(s, 1) for s in codebook])
        self.revs = 0.0
        self.theta0 = None

    def push(self, acc: float, theta: float, valid: bool = True) -> None:
        """valid=False: keep the filters running but don't bin (e.g. right after a throttle step)."""
        y = acc
        for z in self.zs:
            x = y
            y = self.b[0] * x + z[0]
            z[0] = self.b[1] * x - self.a[0] * y + z[1]
            z[1] = self.b[2] * x - self.a[1] * y
        for k, o in enumerate(self.afc_orders):
            c, s_ = math.cos(o * theta), math.sin(o * theta)
            w = self.afc_w[k]
            y -= w[0] * c + w[1] * s_
        for k, o in enumerate(self.afc_orders):
            c, s_ = math.cos(o * theta), math.sin(o * theta)
            self.afc_w[k, 0] += self.afc_mu * y * c
            self.afc_w[k, 1] += self.afc_mu * y * s_
        self.env += self.ke * (abs(y) - self.env)
        self.n_seen += 1
        if not valid or self.n_seen <= self.warmup:
            return
        b = int((theta % (2 * math.pi)) / (2 * math.pi) * BINS) % BINS
        self.acc[b] += self.env
        self.cnt[b] += 1
        if self.theta0 is None:
            self.theta0 = theta
        self.revs = (theta - self.theta0) / (2 * math.pi)

    def profile(self) -> np.ndarray:
        p = self.acc / np.maximum(self.cnt, 1)
        p = p - p.mean()
        # notch motor-locked orders (cogging / commutation)
        ang = 2 * np.pi * np.arange(BINS) / BINS
        for o in self.orders:
            c, s = np.cos(o * ang), np.sin(o * ang)
            p = p - (p @ c) * 2 / BINS * c - (p @ s) * 2 / BINS * s
        n = np.linalg.norm(p)
        return p / n if n > 0 else p

    def decode(self) -> dict:
        p = self.profile()
        best = (-9.0, -1, 0, 0)
        scores = []
        for i in range(len(self.book)):
            for w, T in ((0, self.T0[i]), (1, self.T1[i])):
                xc = circ_xcorr(p, T)
                k = int(np.argmax(xc))
                scores.append((float(xc[k]), i, w, k))
        scores.sort(reverse=True)
        top = scores[0]
        second_id = next(s for s in scores[1:] if s[1] != top[1])
        other_wear = next(s for s in scores if s[1] == top[1] and s[2] != top[2])
        return {"id": top[1], "wear_stage": top[2], "score": top[0],
                "margin": top[0] - second_id[0], "wear_margin": top[0] - other_wear[0], "revs": self.revs}

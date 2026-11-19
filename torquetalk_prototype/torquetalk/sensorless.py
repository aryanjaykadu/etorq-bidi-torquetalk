"""Sensorless Signature: read the tread barcode from the motor's own electrical signals.

Idea (borrowed from motor-current signature analysis, MCSA, the standard way industrial
drives detect bearing faults): in a hub motor the tyre sits on the rotor. Every groove
edge that hits the road shakes the rotor radially by a fraction of a micrometre. That
modulates the stator-rotor air gap, so the back-EMF ripples, and the FOC current loop
cancels the ripple by moving its voltage command v_q. So v_q is a free, built-in
vibration sensor. Same decoder, no accelerometer.

What is NOT known yet: the coupling (mV of v_q per micrometre of rotor motion) for a
real hub motor. So this model sweeps the electrical signal-to-noise ratio instead of
assuming one, and Equa Lab measures the real value (it logs v_q and the accelerometer
side by side). See ROADMAP.md.

Observable, per FOC sample (decimated to fs):
    v_q = K_e*omega + R*i_q + L*di_q/dt                       (slow: speed, throttle)
        + c * x_mech(t) * (1 + m*cos(p*theta + phi))           (tread + road vibration, gap-modulated)
        + sum_k  A_k * sin(6k*p*theta + phi_k)                 (EMF harmonics: motor-locked)
        + electrical noise (current-sensor + PWM)              (white)
"""
from __future__ import annotations

import numpy as np

from .treadcode import TreadDecoder, VibrationScenario, synthesize

POLE_PAIRS = 23                                     # hub motor (46 poles)
CURRENT_ORDERS = tuple(POLE_PAIRS * k for k in range(1, 16))   # every motor-locked order up to 345
AFC_ORDERS = (6 * POLE_PAIRS, 12 * POLE_PAIRS)      # dq-frame EMF harmonics (6th, 12th electrical) -> 138, 276
GATE_S = 0.03                                       # pause binning 30 ms after a current-command step
WARMUP = 320                                        # 0.1 s for the filters to settle


def synthesize_vq(sc: VibrationScenario, snr_db: float, gap_mod: float = 0.6, emf_harm: float = 3.0,
                  throttle_steps_per_s: float = 0.5) -> dict:
    """FOC voltage command v_q (arbitrary units, tread signal RMS = 1) + the motor's wheel angle.

    snr_db: RMS of the tread-edge component of v_q over RMS of white electrical noise (full band)."""
    mech = synthesize(VibrationScenario(**{**sc.__dict__, "sensor_noise": 0.0, "cogging": 0.0}))
    tread = synthesize(VibrationScenario(**{**sc.__dict__, "sensor_noise": 0.0, "cogging": 0.0, "road_noise": 0.0}))
    scale = 1.0 / np.sqrt(np.mean(tread["acc"] ** 2))          # tread component RMS -> 1
    th = mech["theta_true"]
    t = mech["t"]
    rng = np.random.default_rng(sc.seed + 7919)
    phi = rng.uniform(0, 2 * np.pi)
    vib = scale * mech["acc"] * (1 + gap_mod * np.cos(POLE_PAIRS * th + phi))
    harm = sum(emf_harm / k * np.sin(6 * k * POLE_PAIRS * th + rng.uniform(0, 2 * np.pi)) for k in (1, 2))
    omega = np.gradient(th, t)
    slow = 40.0 * omega                                         # back-EMF dwarfs everything (K_e*omega)
    # rider throttle: torque steps through a 1 kHz current loop -> R*i + L*di/dt transients
    iq = np.zeros_like(t)
    level = 0.0
    k_loop = 1 - np.exp(-2 * np.pi * 1000 / sc.fs)
    steps = sorted(set(rng.integers(0, len(t), int(throttle_steps_per_s * sc.duration_s)).tolist()))
    step_set = set(steps)
    for i in range(1, len(t)):
        if i in step_set:
            level = rng.uniform(-1, 1) * 200.0
        iq[i] = iq[i - 1] + k_loop * (level - iq[i - 1])
    # the controller knows when its own current command steps: gate the decoder for GATE_S afterwards
    gate = np.ones(len(t), bool)
    for i in steps:
        gate[i:i + int(GATE_S * sc.fs)] = False
    load = 0.3 * iq + 0.002 * np.gradient(iq, t)
    noise = 10 ** (-snr_db / 20) * rng.standard_normal(len(t))
    vq = slow + load + vib + harm + noise
    return {"t": t, "vq": vq, "gate": gate, "theta": mech["theta"], "fs": mech["fs"], "theta_true": th}


def decode_vq(sig: dict, book: np.ndarray) -> dict:
    d = make_decoder(book, sig["fs"])
    for v, th, g in zip(sig["vq"], sig["theta"], sig["gate"]):
        d.push(v, th, bool(g))
    return d.decode()


def make_decoder(book: np.ndarray, fs: float) -> TreadDecoder:
    """The motor-signal decoder: 2-stage band-pass, EMF-harmonic canceller, transient gate, all motor orders notched."""
    return TreadDecoder(book, fs, orders=CURRENT_ORDERS, bp_stages=2, afc_orders=AFC_ORDERS, warmup=WARMUP)

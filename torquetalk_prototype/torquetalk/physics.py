"""Physics side of the prototype: the *real world* the firmware never sees directly.

Contains
  * the E-TORQ BiDi rear-tyre model, including the designed wear code
    (slip stiffness steps at 50 % and 75 % wear),
  * a longitudinal e-scooter model (rear hub motor, regen braking, load transfer),
  * sensor models (motor torque estimate, rear encoder, front ABS wheel-speed sensor),
  * an urban drive-cycle generator for life-cycle runs.

Everything here is a *plant model*. The firmware (firmware.py / firmware_rs) only
receives the noisy sensor signals produced here.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

G = 9.81
ROOT = Path(__file__).resolve().parent.parent


def load_passport(path: Path | None = None) -> dict:
    return json.loads((path or ROOT / "tyre_passport.json").read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- tyre
def interp_curve(curve, w: float) -> float:
    if w <= curve[0][0]:
        return curve[0][1]
    for (w0, r0), (w1, r1) in zip(curve, curve[1:]):
        if w <= w1:
            return r0 + (r1 - r0) * (w - w0) / (w1 - w0)
    return curve[-1][1]


def _logistic(x: float, width: float) -> float:
    return 1.0 / (1.0 + math.exp(-x / width))


@dataclass
class TyreState:
    wear: float = 0.0            # 0 = new, 1 = worn to legal limit
    pressure_ratio: float = 1.0  # 1.0 = correct pressure
    temperature_c: float = 25.0  # tread temperature
    mu: float = 0.9              # road friction (dry 0.9, wet 0.55, painted line/oil 0.25)


class BiDiTyre:
    """Rear E-TORQ BiDi tyre.

    Longitudinal force uses a Pacejka-style curve  Fx = D sin(C atan(B k))
    whose initial slope (slip stiffness Cx) carries the TorqueTalk wear code.
    """

    C_SHAPE = 1.65
    STEP_WIDTH = 0.012  # wear interval over which a sipe / tie-bar transition happens

    def __init__(self, passport: dict):
        self.p = passport
        self.r0 = passport["rolling_radius_m"]

    # --- the designed wear code -------------------------------------------------
    def stiffness_ratio(self, wear: float) -> float:
        """Cx(wear)/Cx(new) at reference temperature.

        If the passport carries an FEA-measured `stiffness_curve` [[wear, ratio], ...] it is used
        (linear interpolation); otherwise the parametric gradual + coded-step model."""
        curve = self.p.get("stiffness_curve")
        if curve:
            return interp_curve(curve, wear)
        ratio = 1.0 + self.p["gradual_stiffening_per_life"] * wear
        for step in self.p["wear_code_steps"]:
            ratio += step["step"] * _logistic(wear - step["wear"], self.STEP_WIDTH)
        return ratio

    def slip_stiffness_norm(self, s: TyreState) -> float:
        """Cx / Fz (dimensionless) for the current state."""
        cx = self.p["slip_stiffness_norm_new"] * self.stiffness_ratio(s.wear)
        cx *= math.exp(self.p["temperature_coefficient_per_degC"] * (s.temperature_c - self.p["reference_temperature_degC"]))
        cx *= 1.0 + 0.15 * (1.0 - s.pressure_ratio)      # longer contact patch when soft
        cx *= 0.8 + 0.2 * min(s.mu / 0.9, 1.0)           # slope also drops a little on low-mu
        return cx

    def rolling_radius(self, s: TyreState) -> float:
        tread_loss = self.p["tread_depth_mm"] * 1e-3 * s.wear
        pressure_loss = self.p["radius_loss_per_unit_pressure_loss"] * self.r0 * (1.0 - s.pressure_ratio)
        return self.r0 - tread_loss - pressure_loss

    # --- force <-> slip ---------------------------------------------------------
    def force(self, kappa: float, fz: float, s: TyreState) -> float:
        d = s.mu * fz
        b = self.slip_stiffness_norm(s) * fz / (self.C_SHAPE * d)
        return d * math.sin(self.C_SHAPE * math.atan(b * kappa))

    def slip_for_force(self, fx: np.ndarray, fz: np.ndarray, s: TyreState) -> np.ndarray:
        """Inverse of the pre-peak branch (vectorised, used by the quasi-static ride generator)."""
        d = s.mu * fz
        b = self.slip_stiffness_norm(s) * fz / (self.C_SHAPE * d)
        u = np.clip(fx / d, -0.999, 0.999)
        return np.tan(np.arcsin(u) / self.C_SHAPE) / b


# ------------------------------------------------------------------------- vehicle
@dataclass
class Scooter:
    mass: float = 200.0          # scooter 120 kg + rider 80 kg
    rear_share: float = 0.62     # battery + hub motor bias the load rearwards
    cg_height: float = 0.55
    wheelbase: float = 1.30
    j_rear: float = 0.50         # hub-motor rotor + wheel inertia (kg m^2)
    crr: float = 0.0094          # E-TORQ BiDi rolling-resistance coefficient
    cda: float = 0.60
    rho: float = 1.2

    def rear_load(self, accel: np.ndarray | float) -> np.ndarray | float:
        return self.mass * G * self.rear_share + self.mass * accel * self.cg_height / self.wheelbase

    def resistive_force(self, v):
        return self.crr * self.mass * G + 0.5 * self.rho * self.cda * v * v


@dataclass
class Sensors:
    """Noise levels representative of a production motor controller + front ABS ring."""
    torque_noise: float = 0.02       # 2 % motor-torque estimate error (1-sigma)
    speed_noise: float = 0.0015      # 0.15 % wheel-speed noise from edge timing (1-sigma)
    rng: np.random.Generator = field(default_factory=lambda: np.random.default_rng(1))


# --------------------------------------------------------------- drive cycle (life)
def urban_speed_profile(duration_s: float, dt: float, rng: np.random.Generator) -> np.ndarray:
    """Random urban cycle: launches, cruises, regen decelerations, stops (m/s)."""
    n = int(duration_s / dt)
    v = np.zeros(n)
    i, speed = 0, 0.0
    while i < n:
        target = rng.uniform(6.0, 16.0)                  # 22-58 km/h
        accel = rng.uniform(0.6, 1.8)                    # EV launches are brisk
        while speed < target and i < n:
            speed = min(target, speed + accel * dt); v[i] = speed; i += 1
        cruise = int(rng.uniform(4.0, 20.0) / dt)
        for _ in range(cruise):
            if i >= n: break
            speed = max(0.0, speed + rng.normal(0, 0.02)); v[i] = speed; i += 1
        stop_to = 0.0 if (rng.random() < 0.45 or speed * 0.7 <= 3.0) else rng.uniform(3.0, speed * 0.7)
        decel = rng.uniform(0.6, 1.6)                    # mostly regen
        while speed > stop_to and i < n:
            speed = max(stop_to, speed - decel * dt); v[i] = speed; i += 1
        if stop_to == 0.0:
            for _ in range(int(rng.uniform(1.0, 6.0) / dt)):
                if i >= n: break
                v[i] = 0.0; i += 1
    return v


def generate_ride(tyre: BiDiTyre, scooter: Scooter, sensors: Sensors, state: TyreState,
                  duration_s: float = 180.0, dt: float = 0.02,
                  front_radius_offset: float = 0.002, front_wear_share: float = 0.6,
                  pressure_profile: np.ndarray | None = None) -> dict:
    """Quasi-static ride generator: what the sensors report during one ride.

    Tyre slip settles within milliseconds, so at 50 Hz the slip is found by inverting
    the tyre curve for the force the rider demands. Returns per-sample sensor arrays.
    """
    rng = sensors.rng
    v = urban_speed_profile(duration_s, dt, rng)
    a = np.gradient(v, dt)
    a = np.convolve(a, np.ones(5) / 5, mode="same")
    fx = scooter.mass * a + np.where(v > 0.1, scooter.resistive_force(v), 0.0)
    fz = scooter.rear_load(a)

    n = len(v)
    pr = np.full(n, state.pressure_ratio) if pressure_profile is None else pressure_profile
    kappa = np.empty(n)
    r_rear = np.empty(n)
    # pressure can vary inside a ride (leak scenario) -> evaluate per sample when needed
    if pressure_profile is None:
        kappa[:] = tyre.slip_for_force(fx, fz, state)
        r_rear[:] = tyre.rolling_radius(state)
    else:
        for k in range(n):
            st = TyreState(state.wear, pr[k], state.temperature_c, state.mu)
            kappa[k] = tyre.slip_for_force(np.array([fx[k]]), np.array([fz[k]]), st)[0]
            r_rear[k] = tyre.rolling_radius(st)

    r_front = tyre.r0 * (1.0 + front_radius_offset) - tyre.p["tread_depth_mm"] * 1e-3 * state.wear * front_wear_share
    w_front = v / r_front
    w_rear = v * (1.0 + kappa) / r_rear
    alpha_rear = np.gradient(w_rear, dt)
    torque = fx * r_rear + scooter.j_rear * alpha_rear

    moving = v > 0.05
    return {
        "dt": dt,
        "t": np.arange(n) * dt,
        "motor_torque": torque * (1.0 + rng.normal(0, sensors.torque_noise, n)),
        "w_rear": w_rear * (1.0 + rng.normal(0, sensors.speed_noise, n)) * moving,
        "w_front": w_front * (1.0 + rng.normal(0, sensors.speed_noise, n)) * moving,
        "ambient_c": state.temperature_c + rng.normal(0, 2.0),   # ambient sensor reading
        "truth": {"v": v, "kappa": kappa, "fx": fx, "fz": fz, "pressure": pr},
    }


# ------------------------------------------------------- dynamic regen scenario (1 kHz)
def simulate_wet_regen(tyre: BiDiTyre, scooter: Scooter, firmware_factory, torquetalk_on: bool,
                       v0: float = 13.9, regen_decel_g: float = 0.18, mu_patch: float = 0.25,
                       patch_from_m: float = 8.0, patch_to_m: float = 40.0,
                       duration_s: float = 4.0, dt: float = 0.0002, ctrl_dt: float = 0.001,
                       seed: int = 3) -> dict:
    """Rider closes the throttle at 50 km/h with strong regen, crossing a wet painted marking.

    Integrates vehicle + rear-wheel rotational dynamics at 5 kHz; the firmware runs at 1 kHz
    on noisy sensors and scales the regen torque request.
    """
    rng = np.random.default_rng(seed)
    fw = firmware_factory()
    state = TyreState(wear=0.3, pressure_ratio=1.0, temperature_c=25.0, mu=0.9)
    r = tyre.rolling_radius(state)
    v, x = v0, 0.0
    w = v / r
    t_regen_req = -regen_decel_g * scooter.mass * G * r      # wheel torque request (N m)
    scale, accel = 1.0, 0.0
    steps_per_ctrl = int(round(ctrl_dt / dt))
    log = {k: [] for k in ("t", "v", "wheel_v", "kappa", "torque", "scale", "mu", "flag", "fx")}
    first_flag_t = None
    n = int(duration_s / dt)
    applied = 0.0
    for i in range(n):
        t = i * dt
        state.mu = mu_patch if patch_from_m <= x <= patch_to_m else 0.9
        # rider request: throttle closed at t=0.3 s, regen ramps in over 150 ms
        ramp = min(max((t - 0.3) / 0.15, 0.0), 1.0)
        request = t_regen_req * ramp
        if i % steps_per_ctrl == 0:
            noisy_t = applied * (1.0 + rng.normal(0, 0.01))
            wr = w * (1.0 + rng.normal(0, 0.0015))
            wf = (v / r) * (1.0 + rng.normal(0, 0.0015))
            if torquetalk_on:
                scale = fw.fast_step(noisy_t, wr, wf, request, ctrl_dt)
                if fw.low_grip and first_flag_t is None:
                    first_flag_t = t
            else:
                scale = 1.0
        applied = request * scale
        fz = scooter.rear_load(accel)
        kappa = (w * r - v) / max(v, 0.5)
        fx = tyre.force(kappa, fz, state)
        w_dot = (applied - fx * r) / scooter.j_rear
        w = max(0.0, w + w_dot * dt)
        accel = (fx - scooter.resistive_force(v)) / scooter.mass
        v = max(0.0, v + accel * dt)
        x += v * dt
        if i % 10 == 0:
            for k, val in (("t", t), ("v", v), ("wheel_v", w * r), ("kappa", kappa), ("torque", applied),
                           ("scale", scale), ("mu", state.mu), ("flag", 1.0 if (torquetalk_on and fw.low_grip) else 0.0),
                           ("fx", fx)):
                log[k].append(val)
        if v <= 0.05:
            break
    out = {k: np.array(vals) for k, vals in log.items()}
    out["first_flag_t"] = first_flag_t
    return out


# ------------------------------------------------------- GripPing scenario: cruise -> wet -> regen
def simulate_cruise_regen(tyre: BiDiTyre, scooter: Scooter, mode: str, v0: float = 13.9, mu_patch: float = 0.25,
                          patch_from_m: float = 20.0, patch_to_m: float = 70.0, close_after_entry_s: float = 0.4,
                          regen_decel_g: float = 0.18, duration_s: float = 5.0, dt: float = 0.0002, seed: int = 5,
                          table=None) -> dict:
    """mode: 'none' (no protection) | 'reactive' (TorqueTalk Grip-Aware Regen) | 'gripping' (GripPing + reactive)."""
    from .firmware import TorqueTalk
    from .gripping import GripPing, ping_table
    rng = np.random.default_rng(seed)
    pp = tyre.p
    state = TyreState(wear=0.3, pressure_ratio=1.0, temperature_c=25.0, mu=0.9)
    r = tyre.rolling_radius(state)
    fw = TorqueTalk(pp)
    fw.a = 1.0 / (pp["slip_stiffness_norm_new"] * tyre.stiffness_ratio(state.wear) * 0.977)   # learnt on earlier rides
    fw.d = 0.0
    gp = GripPing(table or pp.get("ping_table") or ping_table(), pp["rolling_radius_m"])
    v, x, w, accel = v0, 0.0, v0 / r, 0.0
    t_req = -regen_decel_g * scooter.mass * G * r
    entry_t, close_t = None, None
    applied, scale, add, preset = 0.0, 1.0, 0.0, 1.0
    log = {k: [] for k in ("t", "v", "wheel_v", "kappa", "torque", "mu_true", "mu_est", "ping")}
    first_flag = None
    for i in range(int(duration_s / dt)):
        t = i * dt
        state.mu = mu_patch if patch_from_m <= x <= patch_to_m else 0.9
        if state.mu < 0.9 and entry_t is None:
            entry_t = t
        if entry_t is not None and close_t is None and t >= entry_t + close_after_entry_s:
            close_t = t
        if close_t is None:                                    # cruise: hold speed
            base = scooter.resistive_force(v) * r + 400.0 * (v0 - v) * r
            request = base
        else:                                                  # throttle closed: regen ramps in over 150 ms
            ramp = min((t - close_t) / 0.15, 1.0)
            request = t_req * ramp
            base = request
        if i % 5 == 0:                                         # firmware at 1 kHz
            wr = w * (1 + rng.normal(0, 0.0015)); wf = (v / r) * (1 + rng.normal(0, 0.0015))
            slip = wr / wf - 1.0 - fw.d
            regen = request < 0
            add = gp.step(slip, fw.a, base, regen, v, 0.001) if mode == "gripping" else 0.0
            if regen and mode in ("reactive", "gripping"):
                if mode == "gripping" and close_t is not None and t - close_t < 0.001 + 1e-9:
                    preset = gp.regen_preset(t_req)
                scale = fw.fast_step(applied, wr, wf, request, 0.001)
                if fw.low_grip and first_flag is None:
                    first_flag = t
            else:
                scale = 1.0
        eff_scale = min(scale, preset) if (mode == "gripping" and request < 0) else scale
        applied = (request * eff_scale if request < 0 else request) + add
        fz = scooter.rear_load(accel)
        kappa = (w * r - v) / max(v, 0.5)
        fx = tyre.force(kappa, fz, state)
        w = max(0.0, w + (applied - fx * r) / scooter.j_rear * dt)
        accel = (fx - scooter.resistive_force(v)) / scooter.mass
        v = max(0.0, v + accel * dt); x += v * dt
        if i % 10 == 0:
            for k, val in (("t", t), ("v", v), ("wheel_v", w * r), ("kappa", kappa), ("torque", applied),
                           ("mu_true", state.mu), ("mu_est", gp.mu_est), ("ping", add)):
                log[k].append(val)
    out = {k: np.array(vv) for k, vv in log.items()}
    out.update(entry_t=entry_t, close_t=close_t, first_flag=first_flag, pings=gp.pings, preset=preset, R_hist=list(gp.history))
    return out

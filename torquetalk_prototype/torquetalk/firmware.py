"""TorqueTalk on-device algorithm — reference implementation.

Written the way it would run on a scooter's motor controller / VCU:
  * plain float arithmetic, fixed-size state, no allocation in the hot path,
  * no numpy, no I/O; the Rust port in firmware_rs/ mirrors this file line by line.

Inputs it gets (all already on an EV 2W):     motor torque estimate, rear-wheel speed
                                               (motor encoder), front-wheel speed (ABS ring),
                                               ambient temperature, regen torque request.
Outputs:                                       wear code + wear %, pressure alert,
                                               low-grip flag + regen scale factor.

Three loops:
  slow_step()  50 Hz  — recursive least squares on  k = a*f + d
                        (k = measured slip, f = Fx/Fz). Slip stiffness Cx/Fz = 1/a,
                        rolling-radius offset d -> pressure monitor.
  end_ride()   per ride — temperature-compensated Cx -> wear-code change-point detector.
  fast_step()  1 kHz — Grip-Aware Regen: slip vs. tyre-file envelope -> regen scale.
"""
from __future__ import annotations

import math

G = 9.81

# ---- tuning constants (identical in firmware_rs/src/lib.rs) ----
RLS_LAMBDA = 1.0             # full memory within a ride (estimator re-opened every ride)
PRESS_ALPHA = 1.0 / 1000.0   # fast radius-offset tracker, ~25 s at typical gating rate
GATE_MIN_SPEED = 4.0         # m/s
GATE_MAX_FORCE = 0.22        # |Fx/Fz| — stay in the linear part of the tyre curve
GATE_MAX_ACCEL = 2.5         # m/s^2
GATE_MAX_SLIP = 0.05         # reject samples during wheel spin / lock (outlier guard)
MIN_RIDE_SAMPLES = 1500      # gated samples needed for a valid ride estimate
ACC_TAU = 0.10               # s, derivative filter time constant
WEAR_WIN = 12                # rides per comparison window
WEAR_GAP = 20                # rides between the two windows (spans a code transition)
WEAR_STEP_THRESH = math.log(1.06)  # 6 % jump in compensated slip stiffness = code event
PRESSURE_THRESH = 0.0025     # rolling-radius offset rise (~12 % pressure loss)
PRESSURE_PERSIST_S = 30.0
PRESSURE_MIN_SAMPLES = 500
HIST_MAX = 1024
P0_A = 100.0                # initial RLS covariance on a (weak prior: data info ~ sum f^2 ~ 100)
P0_D = 1.0                  # initial RLS covariance on the radius offset d


class TorqueTalk:
    def __init__(self, passport: dict, mass: float = 200.0, rear_share: float = 0.62,
                 cg_height: float = 0.55, wheelbase: float = 1.30, j_rear: float = 0.50):
        self.pp = passport
        self.r = passport["rolling_radius_m"]
        self.mass, self.rear_share, self.h, self.L, self.j = mass, rear_share, cg_height, wheelbase, j_rear
        cx0 = passport["slip_stiffness_norm_new"]
        # RLS state  theta = [a, d],  P = 2x2 covariance
        self.a, self.d = 1.0 / cx0, 0.0
        self.p11, self.p12, self.p22 = P0_A, 0.0, P0_D
        self.n_gated = 0
        # derivative filters
        self.prev_v = self.prev_wr = None
        self.acc_f = self.alpha_f = 0.0
        # pressure monitor
        self.d_ref = None
        self.d_fast = 0.0
        self.pressure_timer = 0.0
        self.pressure_alert = False
        self.pressure_loss_est = 0.0
        # wear tracker
        self.hist: list[float] = []       # ln(Cx/Fz) compensated, one per valid ride
        self.cx_new = None                # learnt Code-0 baseline
        self.code = 0
        self.max_code = 0
        self.code_events: list[dict] = []
        self.rides_since_event = 0
        self.wear_est = 0.0
        self.passport_mismatch = False
        self.odo = 0.0                    # metres travelled on this tyre (from the front wheel)
        self.anchors = [(0.0, 0.0)]       # (odometer, designed wear) — new tyre + each code read
        self.tread = passport["tread_depth_mm"] * 1e-3
        # fast loop (grip-aware regen)
        self.scale = 1.0
        self.low_grip = False
        self.hold = 0.0
        self.k_filt = 0.0
        self.mu_est = None
        self.ride_index = 0

    # ------------------------------------------------------------------ helpers
    def _rear_load(self, acc: float) -> float:
        return self.mass * G * self.rear_share + self.mass * acc * self.h / self.L

    def _filt_derivs(self, v: float, wr: float, dt: float) -> None:
        k = dt / (ACC_TAU + dt)
        if self.prev_v is not None:
            self.acc_f += k * ((v - self.prev_v) / dt - self.acc_f)
            self.alpha_f += k * ((wr - self.prev_wr) / dt - self.alpha_f)
        self.prev_v, self.prev_wr = v, wr

    def start_ride(self) -> None:
        self.p11, self.p12, self.p22 = P0_A, 0.0, P0_D   # re-open the estimator each ride
        self.n_gated = 0
        self.prev_v = self.prev_wr = None
        self.acc_f = self.alpha_f = 0.0
        self.pressure_timer = 0.0
        self.d_fast = self.d_ref if self.d_ref is not None else self.d

    # --------------------------------------------------------------- 50 Hz loop
    def slow_step(self, motor_torque: float, w_rear: float, w_front: float, dt: float) -> None:
        v = w_front * self.r
        self.odo += v * dt
        self._filt_derivs(v, w_rear, dt)
        if v < GATE_MIN_SPEED or abs(self.acc_f) > GATE_MAX_ACCEL or self.low_grip:
            return
        fz = self._rear_load(self.acc_f)
        r_eff = self.r - self.tread * self.wear_est          # worn tyre has a smaller lever arm
        f = ((motor_torque - self.j * self.alpha_f) / r_eff) / fz
        if abs(f) > GATE_MAX_FORCE:
            return
        k = w_rear / w_front - 1.0
        if abs(k - self.d) > GATE_MAX_SLIP:      # wheel spin / lock is not the linear tyre region
            return
        # --- 2-parameter RLS:  k = a*f + d ---
        x1, x2 = f, 1.0
        px1 = self.p11 * x1 + self.p12 * x2
        px2 = self.p12 * x1 + self.p22 * x2
        denom = RLS_LAMBDA + x1 * px1 + x2 * px2
        g1, g2 = px1 / denom, px2 / denom
        err = k - (self.a * x1 + self.d * x2)
        self.a += g1 * err
        self.d += g2 * err
        self.p11 = (self.p11 - g1 * px1) / RLS_LAMBDA
        self.p12 = (self.p12 - g1 * px2) / RLS_LAMBDA
        self.p22 = (self.p22 - g2 * px2) / RLS_LAMBDA
        self.n_gated += 1
        # --- pressure monitor: fast tracker of the rolling-radius offset d ---
        self.d_fast += PRESS_ALPHA * ((k - self.a * f) - self.d_fast)
        if self.d_ref is not None and self.n_gated > PRESSURE_MIN_SAMPLES:
            rise = self.d_fast - self.d_ref
            self.pressure_timer = self.pressure_timer + dt if rise > PRESSURE_THRESH else 0.0
            if self.pressure_timer >= PRESSURE_PERSIST_S and not self.pressure_alert:
                self.pressure_alert = True
                self.pressure_loss_est = rise / self.pp["radius_loss_per_unit_pressure_loss"]

    # ------------------------------------------------------------- per ride
    def end_ride(self, ambient_c: float) -> dict:
        self.ride_index += 1
        out = {"ride": self.ride_index, "valid": False, "cx": None, "code": self.code, "event": None}
        if self.n_gated < MIN_RIDE_SAMPLES or self.a <= 0:
            return out
        cx = 1.0 / self.a
        tc = self.pp["temperature_coefficient_per_degC"]
        cx_comp = cx / math.exp(tc * (ambient_c - self.pp["reference_temperature_degC"]))
        out.update(valid=True, cx=cx_comp, d=self.d)
        # rolling-radius reference tracks slow wear, frozen while a pressure alert is active
        if not self.pressure_alert:
            self.d_ref = self.d if self.d_ref is None else self.d_ref + 0.3 * (self.d - self.d_ref)
        self.hist.append(math.log(cx_comp))
        if len(self.hist) > HIST_MAX:
            self.hist.pop(0)
        self.rides_since_event += 1
        n = len(self.hist)
        if self.cx_new is None and n >= WEAR_WIN:
            self.cx_new = math.exp(sum(self.hist[:WEAR_WIN]) / WEAR_WIN)
            nominal = self.pp["slip_stiffness_norm_new"]
            self.passport_mismatch = abs(self.cx_new / nominal - 1.0) > 0.15
        if self.pp.get("stiffness_curve"):
            # continuous wear signature (ANSYS-measured curve): read wear directly, stages = thresholds
            if self.cx_new is not None:
                ratio = math.exp(sum(self.hist[-WEAR_WIN:]) / min(WEAR_WIN, n)) / self.cx_new
                self.code = 0                      # invert over the whole life
                self.wear_est = self._invert_wear(ratio)
                new_code = sum(1 for s in self.pp["wear_code_steps"] if self.wear_est >= s["wear"])
                new_code = max(new_code, self.max_code)          # stages never go backwards
                if new_code > self.max_code:
                    ev = {"code": new_code, "ride": self.ride_index, "jump": 0.0}
                    self.code_events.append(ev)
                    out["event"] = ev
                self.max_code = self.code = new_code
            out["code"] = self.code
            out["wear_est"] = self.wear_est
            return out
        # change-point test (parametric step code): recent window vs window before the gap
        need = 2 * WEAR_WIN + WEAR_GAP
        if self.code < len(self.pp["wear_code_steps"]) and self.rides_since_event >= need and n >= need:
            recent = sum(self.hist[-WEAR_WIN:]) / WEAR_WIN
            older = sum(self.hist[-need:-need + WEAR_WIN]) / WEAR_WIN
            if recent - older > WEAR_STEP_THRESH:
                self.code += 1
                self.rides_since_event = 0
                ev = {"code": self.code, "ride": self.ride_index, "jump": math.exp(recent - older) - 1.0}
                self.code_events.append(ev)
                self.anchors.append((self.odo, self.pp["wear_code_steps"][self.code - 1]["wear"]))
                out["event"] = ev
        out["code"] = self.code
        if self.code == 0:
            # before the first code: read wear from the passport stiffness curve
            if self.cx_new is not None:
                ratio = math.exp(sum(self.hist[-WEAR_WIN:]) / min(WEAR_WIN, n)) / self.cx_new
                self.wear_est = self._invert_wear(ratio)
        else:
            # after a code: the code is a hard anchor; the odometer interpolates between anchors
            (d0, w0), (d1, w1) = self.anchors[-2], self.anchors[-1]
            rate = (w1 - w0) / max(d1 - d0, 1.0)
            self.wear_est = min(1.0, max(w1, w1 + rate * (self.odo - d1)))
        out["wear_est"] = self.wear_est
        return out

    def _invert_wear(self, ratio: float) -> float:
        """Read wear % from the passport curve, constrained to the stage the code says we are in."""
        steps = self.pp["wear_code_steps"]
        lo = 0.0 if self.code == 0 else steps[self.code - 1]["wear"]
        hi = steps[self.code]["wear"] if self.code < len(steps) else 1.0
        curve = self.pp.get("stiffness_curve")
        if curve:                                       # continuous signature: search the whole life
            lo, hi = 0.0, 1.0
        best, best_err = lo, 1e9
        for i in range(41):
            w = lo + (hi - lo) * i / 40
            if curve:                                   # FEA-measured signature from the passport
                r = curve[-1][1]
                for (w0, r0), (w1, r1) in zip(curve, curve[1:]):
                    if w <= w1:
                        r = r0 + (r1 - r0) * (w - w0) / (w1 - w0)
                        break
            else:
                r = 1.0 + self.pp["gradual_stiffening_per_life"] * w
                for s in steps:
                    if w >= s["wear"]:
                        r += s["step"]
            err = abs(r - ratio)
            if err < best_err:
                best, best_err = w, err
        return best

    # ------------------------------------------------------------- 1 kHz loop
    def fast_step(self, applied_torque: float, w_rear: float, w_front: float,
                  regen_request: float, dt: float) -> float:
        """Grip-Aware Regen. Returns the scale (0..1) to apply to the regen torque request."""
        env = self.pp["grip_envelope"]
        lim = self.pp["regen_limiter"]
        v = w_front * self.r
        if v < 1.0 or regen_request >= 0.0:
            self.scale = min(1.0, self.scale + lim["release_rate_per_s"] * dt)
            self.low_grip = False
            return self.scale
        k = w_rear / w_front - 1.0 - self.d                    # bias-corrected slip
        self.k_filt += (dt / (0.005 + dt)) * (k - self.k_filt)  # 5 ms filter
        fz = self._rear_load(-abs(applied_torque) / self.r / self.mass)
        f = (applied_torque / self.r) / fz
        k_exp = self.a * f                                     # what a gripping tyre would do
        excess = abs(self.k_filt) / max(abs(k_exp), 0.004)
        if abs(f) > env["min_force_ratio_for_check"] and (
                excess > env["slip_excess_ratio_alarm"] or abs(self.k_filt) > env["absolute_slip_alarm"]):
            if not self.low_grip:
                self.scale = min(self.scale, lim["initial_cut_scale"])
                self.mu_est = abs(f) / 1.0
            self.low_grip = True
            self.hold = lim["hold_time_s"]
        target = lim["target_slip"]
        if self.low_grip:
            if abs(self.k_filt) > 1.4 * target:
                self.scale = max(0.0, self.scale - 4.0 * dt)
            elif abs(self.k_filt) < 0.8 * target:
                self.scale = min(1.0, self.scale + lim["release_rate_per_s"] * dt)
            if abs(self.k_filt) < target:
                self.hold -= dt
                if self.hold <= 0.0:
                    self.low_grip = False
        else:
            self.scale = min(1.0, self.scale + lim["release_rate_per_s"] * dt)
        return self.scale

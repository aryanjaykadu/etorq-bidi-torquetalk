//! TorqueTalk firmware core — the code that would run on a scooter's motor controller.
//!
//! * `#![no_std]`: no operating system, no heap, no external crates.
//! * Single-precision `f32` throughout (Cortex-M4F / M7 FPU friendly).
//! * Fixed-size state: the whole `TorqueTalk` struct is a few hundred bytes.
//!
//! Mirrors `torquetalk/firmware.py` (the reference implementation) line by line.
//! Loops:  `slow_step` 50 Hz · `end_ride` once per ride · `fast_step` 1 kHz.
#![no_std]

// ---- tuning constants (identical to firmware.py) ----
const G: f32 = 9.81;
const RLS_LAMBDA: f32 = 1.0;
const PRESS_ALPHA: f32 = 1.0 / 1000.0;
const GATE_MIN_SPEED: f32 = 4.0;
const GATE_MAX_FORCE: f32 = 0.22;
const GATE_MAX_ACCEL: f32 = 2.5;
const GATE_MAX_SLIP: f32 = 0.05;
const MIN_RIDE_SAMPLES: u32 = 1500;
const ACC_TAU: f32 = 0.10;
const WEAR_WIN: usize = 12;
const WEAR_GAP: usize = 20;
const NEED: usize = 2 * WEAR_WIN + WEAR_GAP;
const HIST_LEN: usize = 64; // ring buffer, >= NEED
const PRESSURE_THRESH: f32 = 0.0025;
const PRESSURE_PERSIST_S: f32 = 30.0;
const PRESSURE_MIN_SAMPLES: u32 = 500;
const P0_A: f32 = 100.0;
const P0_D: f32 = 1.0;
const MAX_CODES: usize = 4;

// ------------------------------------------------------------------ small maths (no libm)
/// e^x, range-reduced, ~1e-7 relative error over the range used here.
pub fn expf(x: f32) -> f32 {
    let x = if x > 80.0 { 80.0 } else if x < -80.0 { -80.0 } else { x };
    let k = (x * core::f32::consts::LOG2_E + if x >= 0.0 { 0.5 } else { -0.5 }) as i32;
    let r = x - (k as f32) * core::f32::consts::LN_2;
    // Taylor to r^7 on |r| <= ln2/2
    let p = 1.0 + r * (1.0 + r * (0.5 + r * (1.0 / 6.0 + r * (1.0 / 24.0 + r * (1.0 / 120.0 + r * (1.0 / 720.0 + r / 5040.0))))));
    p * f32::from_bits(((k + 127) as u32) << 23)
}

/// ln(x) for x > 0 via exponent split + atanh series.
pub fn lnf(x: f32) -> f32 {
    let bits = x.to_bits();
    let e = ((bits >> 23) & 0xff) as i32 - 127;
    let m = f32::from_bits((bits & 0x007f_ffff) | 0x3f80_0000); // mantissa in [1,2)
    let (m, e) = if m > core::f32::consts::SQRT_2 { (m * 0.5, e + 1) } else { (m, e) };
    let s = (m - 1.0) / (m + 1.0);
    let s2 = s * s;
    let series = 2.0 * s * (1.0 + s2 * (1.0 / 3.0 + s2 * (1.0 / 5.0 + s2 * (1.0 / 7.0 + s2 / 9.0))));
    series + (e as f32) * core::f32::consts::LN_2
}

fn absf(x: f32) -> f32 { if x < 0.0 { -x } else { x } }
fn minf(a: f32, b: f32) -> f32 { if a < b { a } else { b } }
fn maxf(a: f32, b: f32) -> f32 { if a > b { a } else { b } }

// ------------------------------------------------------------------ configuration
#[derive(Clone, Copy)]
pub struct WearStep { pub wear: f32, pub step: f32 }

/// Tyre Parameter File (the "Tyre Passport" loaded from the molded QR code).
#[derive(Clone, Copy)]
pub struct TyreFile {
    pub rolling_radius_m: f32,
    pub tread_depth_mm: f32,
    pub slip_stiffness_norm_new: f32,
    pub gradual_stiffening_per_life: f32,
    pub steps: [WearStep; MAX_CODES],
    pub n_steps: usize,
    pub temp_coeff_per_c: f32,
    pub ref_temp_c: f32,
    pub radius_loss_per_unit_pressure_loss: f32,
    pub slip_excess_ratio_alarm: f32,
    pub absolute_slip_alarm: f32,
    pub min_force_ratio_for_check: f32,
    pub target_slip: f32,
    pub initial_cut_scale: f32,
    pub release_rate_per_s: f32,
    pub hold_time_s: f32,
    /// optional FEA-measured stiffness signature (wear, Cx ratio); n_curve = 0 -> parametric model
    pub curve: [(f32, f32); 16],
    pub n_curve: usize,
}

/// Vehicle constants from the OEM calibration.
#[derive(Clone, Copy)]
pub struct Vehicle { pub mass: f32, pub rear_share: f32, pub cg_height: f32, pub wheelbase: f32, pub j_rear: f32 }

impl Default for Vehicle {
    fn default() -> Self { Vehicle { mass: 200.0, rear_share: 0.62, cg_height: 0.55, wheelbase: 1.30, j_rear: 0.50 } }
}

#[derive(Clone, Copy, Default, Debug)]
pub struct RideReport { pub valid: bool, pub cx_comp: f32, pub code: u8, pub new_code_event: bool, pub wear_est: f32 }

// ------------------------------------------------------------------ the firmware
pub struct TorqueTalk {
    tf: TyreFile,
    veh: Vehicle,
    // RLS  k = a*f + d
    pub a: f32, pub d: f32,
    p11: f32, p12: f32, p22: f32,
    pub n_gated: u32,
    // derivative filters
    have_prev: bool, prev_v: f32, prev_wr: f32, acc_f: f32, alpha_f: f32,
    // pressure
    d_ref: f32, have_d_ref: bool, pub d_fast: f32, pressure_timer: f32,
    pub pressure_alert: bool, pub pressure_loss_est: f32,
    // wear
    hist: [f32; HIST_LEN], hist_head: usize, hist_n: usize,
    cx_new: f32, have_cx_new: bool, first_sum: f32, first_n: usize,
    pub code: u8, max_code: u8, rides_since_event: usize, pub wear_est: f32, pub passport_mismatch: bool,
    pub odo: f32, anchors: [(f32, f32); MAX_CODES + 1], n_anchors: usize,
    // fast loop
    pub scale: f32, pub low_grip: bool, hold: f32, k_filt: f32,
}

impl TorqueTalk {
    pub fn new(tf: TyreFile, veh: Vehicle) -> Self {
        let mut anchors = [(0.0f32, 0.0f32); MAX_CODES + 1];
        anchors[0] = (0.0, 0.0);
        TorqueTalk {
            tf, veh,
            a: 1.0 / tf.slip_stiffness_norm_new, d: 0.0, p11: P0_A, p12: 0.0, p22: P0_D, n_gated: 0,
            have_prev: false, prev_v: 0.0, prev_wr: 0.0, acc_f: 0.0, alpha_f: 0.0,
            d_ref: 0.0, have_d_ref: false, d_fast: 0.0, pressure_timer: 0.0, pressure_alert: false, pressure_loss_est: 0.0,
            hist: [0.0; HIST_LEN], hist_head: 0, hist_n: 0, cx_new: 0.0, have_cx_new: false, first_sum: 0.0, first_n: 0,
            code: 0, max_code: 0, rides_since_event: 0, wear_est: 0.0, passport_mismatch: false,
            odo: 0.0, anchors, n_anchors: 1,
            scale: 1.0, low_grip: false, hold: 0.0, k_filt: 0.0,
        }
    }

    fn rear_load(&self, acc: f32) -> f32 {
        self.veh.mass * G * self.veh.rear_share + self.veh.mass * acc * self.veh.cg_height / self.veh.wheelbase
    }

    pub fn start_ride(&mut self) {
        self.p11 = P0_A; self.p12 = 0.0; self.p22 = P0_D;
        self.n_gated = 0;
        self.have_prev = false;
        self.acc_f = 0.0; self.alpha_f = 0.0;
        self.pressure_timer = 0.0;
        self.d_fast = if self.have_d_ref { self.d_ref } else { self.d };
    }

    /// 50 Hz: slip-signature estimator + pressure monitor.
    pub fn slow_step(&mut self, motor_torque: f32, w_rear: f32, w_front: f32, dt: f32) {
        let r = self.tf.rolling_radius_m;
        let v = w_front * r;
        self.odo += v * dt;
        let kf = dt / (ACC_TAU + dt);
        if self.have_prev {
            self.acc_f += kf * ((v - self.prev_v) / dt - self.acc_f);
            self.alpha_f += kf * ((w_rear - self.prev_wr) / dt - self.alpha_f);
        }
        self.prev_v = v; self.prev_wr = w_rear; self.have_prev = true;
        if v < GATE_MIN_SPEED || absf(self.acc_f) > GATE_MAX_ACCEL || self.low_grip { return; }
        let fz = self.rear_load(self.acc_f);
        let r_eff = r - self.tf.tread_depth_mm * 1e-3 * self.wear_est;
        let f = ((motor_torque - self.veh.j_rear * self.alpha_f) / r_eff) / fz;
        if absf(f) > GATE_MAX_FORCE { return; }
        let k = w_rear / w_front - 1.0;
        if absf(k - self.d) > GATE_MAX_SLIP { return; } // wheel spin / lock: not the linear region
        // 2-parameter RLS
        let (x1, x2) = (f, 1.0f32);
        let px1 = self.p11 * x1 + self.p12 * x2;
        let px2 = self.p12 * x1 + self.p22 * x2;
        let denom = RLS_LAMBDA + x1 * px1 + x2 * px2;
        let (g1, g2) = (px1 / denom, px2 / denom);
        let err = k - (self.a * x1 + self.d * x2);
        self.a += g1 * err;
        self.d += g2 * err;
        self.p11 = (self.p11 - g1 * px1) / RLS_LAMBDA;
        self.p12 = (self.p12 - g1 * px2) / RLS_LAMBDA;
        self.p22 = (self.p22 - g2 * px2) / RLS_LAMBDA;
        self.n_gated += 1;
        // pressure monitor
        self.d_fast += PRESS_ALPHA * ((k - self.a * f) - self.d_fast);
        if self.have_d_ref && self.n_gated > PRESSURE_MIN_SAMPLES {
            let rise = self.d_fast - self.d_ref;
            self.pressure_timer = if rise > PRESSURE_THRESH { self.pressure_timer + dt } else { 0.0 };
            if self.pressure_timer >= PRESSURE_PERSIST_S && !self.pressure_alert {
                self.pressure_alert = true;
                self.pressure_loss_est = rise / self.tf.radius_loss_per_unit_pressure_loss;
            }
        }
    }

    fn hist_get_from_end(&self, i: usize) -> f32 {
        // i = 1 -> most recent
        self.hist[(self.hist_head + HIST_LEN - i) % HIST_LEN]
    }

    fn mean_from_end(&self, start: usize, len: usize) -> f32 {
        // mean of entries [start, start+len) counted from the end (1 = most recent)
        let mut s = 0.0;
        for i in start..start + len { s += self.hist_get_from_end(i); }
        s / len as f32
    }

    /// Once per ride: temperature-compensated stiffness -> wear-code detector + wear %.
    pub fn end_ride(&mut self, ambient_c: f32) -> RideReport {
        let mut rep = RideReport { code: self.code, wear_est: self.wear_est, ..Default::default() };
        if self.n_gated < MIN_RIDE_SAMPLES || self.a <= 0.0 { return rep; }
        let cx = 1.0 / self.a;
        let cx_comp = cx / expf(self.tf.temp_coeff_per_c * (ambient_c - self.tf.ref_temp_c));
        rep.valid = true; rep.cx_comp = cx_comp;
        if !self.pressure_alert {
            if self.have_d_ref { self.d_ref += 0.3 * (self.d - self.d_ref); } else { self.d_ref = self.d; self.have_d_ref = true; }
        }
        let lc = lnf(cx_comp);
        self.hist[self.hist_head] = lc;
        self.hist_head = (self.hist_head + 1) % HIST_LEN;
        if self.hist_n < HIST_LEN { self.hist_n += 1; }
        if self.first_n < WEAR_WIN { self.first_sum += lc; self.first_n += 1; }
        self.rides_since_event += 1;
        if !self.have_cx_new && self.first_n == WEAR_WIN {
            self.cx_new = expf(self.first_sum / WEAR_WIN as f32);
            self.have_cx_new = true;
            self.passport_mismatch = absf(self.cx_new / self.tf.slip_stiffness_norm_new - 1.0) > 0.15;
        }
        if self.tf.n_curve >= 2 {
            // continuous wear signature (ANSYS-measured curve): read wear directly, stages = thresholds
            if self.have_cx_new {
                let n = if self.hist_n < WEAR_WIN { self.hist_n } else { WEAR_WIN };
                let ratio = expf(self.mean_from_end(1, n)) / self.cx_new;
                self.code = 0;
                self.wear_est = self.invert_wear(ratio);
                let mut new_code = 0u8;
                for s in &self.tf.steps[..self.tf.n_steps] { if self.wear_est >= s.wear { new_code += 1; } }
                if new_code < self.max_code { new_code = self.max_code; }
                if new_code > self.max_code { rep.new_code_event = true; }
                self.max_code = new_code;
                self.code = new_code;
            }
            rep.code = self.code;
            rep.wear_est = self.wear_est;
            return rep;
        }
        if (self.code as usize) < self.tf.n_steps && self.rides_since_event >= NEED && self.hist_n >= NEED {
            let recent = self.mean_from_end(1, WEAR_WIN);
            let older = self.mean_from_end(NEED - WEAR_WIN + 1, WEAR_WIN);
            if recent - older > lnf(1.06) {
                self.code += 1;
                self.rides_since_event = 0;
                let w = self.tf.steps[self.code as usize - 1].wear;
                self.anchors[self.n_anchors] = (self.odo, w);
                self.n_anchors += 1;
                rep.new_code_event = true;
            }
        }
        rep.code = self.code;
        if self.code == 0 {
            if self.have_cx_new {
                let n = if self.hist_n < WEAR_WIN { self.hist_n } else { WEAR_WIN };
                let ratio = expf(self.mean_from_end(1, n)) / self.cx_new;
                self.wear_est = self.invert_wear(ratio);
            }
        } else {
            let (d0, w0) = self.anchors[self.n_anchors - 2];
            let (d1, w1) = self.anchors[self.n_anchors - 1];
            let rate = (w1 - w0) / maxf(d1 - d0, 1.0);
            self.wear_est = minf(1.0, maxf(w1, w1 + rate * (self.odo - d1)));
        }
        rep.wear_est = self.wear_est;
        rep
    }

    /// Replay hook: run the per-ride logic from a stored ride summary.
    pub fn end_ride_from_summary(&mut self, cx_raw: f32, d: f32, n_gated: u32, odo: f32, ambient_c: f32) -> RideReport {
        self.a = 1.0 / cx_raw; self.d = d; self.n_gated = n_gated; self.odo = odo;
        self.end_ride(ambient_c)
    }

    fn invert_wear(&self, ratio: f32) -> f32 {
        let steps = &self.tf.steps[..self.tf.n_steps];
        let lo = if self.code == 0 { 0.0 } else { steps[self.code as usize - 1].wear };
        let hi = if (self.code as usize) < self.tf.n_steps { steps[self.code as usize].wear } else { 1.0 };
        // continuous signature: search the whole life
        let (lo, hi) = if self.tf.n_curve >= 2 { (0.0, 1.0) } else { (lo, hi) };
        let (mut best, mut best_err) = (lo, f32::MAX);
        for i in 0..=40 {
            let w = lo + (hi - lo) * i as f32 / 40.0;
            let r = if self.tf.n_curve >= 2 {
                // FEA-measured signature from the passport (piecewise linear)
                let c = &self.tf.curve[..self.tf.n_curve];
                let mut v = c[self.tf.n_curve - 1].1;
                for k in 0..self.tf.n_curve - 1 {
                    if w <= c[k + 1].0 {
                        v = c[k].1 + (c[k + 1].1 - c[k].1) * (w - c[k].0) / (c[k + 1].0 - c[k].0);
                        break;
                    }
                }
                v
            } else {
                let mut r = 1.0 + self.tf.gradual_stiffening_per_life * w;
                for s in steps { if w >= s.wear { r += s.step; } }
                r
            };
            let e = absf(r - ratio);
            if e < best_err { best = w; best_err = e; }
        }
        best
    }

    /// 1 kHz: Grip-Aware Regen. Returns the scale (0..1) for the regen torque request.
    pub fn fast_step(&mut self, applied_torque: f32, w_rear: f32, w_front: f32, regen_request: f32, dt: f32) -> f32 {
        let r = self.tf.rolling_radius_m;
        let v = w_front * r;
        if v < 1.0 || regen_request >= 0.0 {
            self.scale = minf(1.0, self.scale + self.tf.release_rate_per_s * dt);
            self.low_grip = false;
            return self.scale;
        }
        let k = w_rear / w_front - 1.0 - self.d;
        self.k_filt += (dt / (0.005 + dt)) * (k - self.k_filt);
        let fz = self.rear_load(-absf(applied_torque) / r / self.veh.mass);
        let f = (applied_torque / r) / fz;
        let k_exp = self.a * f;
        let excess = absf(self.k_filt) / maxf(absf(k_exp), 0.004);
        if absf(f) > self.tf.min_force_ratio_for_check
            && (excess > self.tf.slip_excess_ratio_alarm || absf(self.k_filt) > self.tf.absolute_slip_alarm) {
            if !self.low_grip { self.scale = minf(self.scale, self.tf.initial_cut_scale); }
            self.low_grip = true;
            self.hold = self.tf.hold_time_s;
        }
        let target = self.tf.target_slip;
        if self.low_grip {
            if absf(self.k_filt) > 1.4 * target {
                self.scale = maxf(0.0, self.scale - 4.0 * dt);
            } else if absf(self.k_filt) < 0.8 * target {
                self.scale = minf(1.0, self.scale + self.tf.release_rate_per_s * dt);
            }
            if absf(self.k_filt) < target {
                self.hold -= dt;
                if self.hold <= 0.0 { self.low_grip = false; }
            }
        } else {
            self.scale = minf(1.0, self.scale + self.tf.release_rate_per_s * dt);
        }
        self.scale
    }
}

/// Size of the complete firmware state in bytes (for the README / MCU budget).
pub const STATE_BYTES: usize = core::mem::size_of::<TorqueTalk>();

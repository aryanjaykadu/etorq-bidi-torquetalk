// TorqueTalk firmware core — C++ (header-only, float, no heap, no STL).
// Mirrors firmware_rs/src/lib.rs and torquetalk/firmware.py (curve / continuous wear-signature mode).
// Loops: slowStep() 50 Hz · endRide() once per ride · fastStep() 1 kHz.
#pragma once
#include <math.h>
#include <stdint.h>

namespace tt {

constexpr float G = 9.81f, RLS_LAMBDA = 1.0f, PRESS_ALPHA = 1.0f / 1000.0f;
constexpr float GATE_MIN_SPEED = 4.0f, GATE_MAX_FORCE = 0.22f, GATE_MAX_ACCEL = 2.5f, GATE_MAX_SLIP = 0.05f;
constexpr uint32_t MIN_RIDE_SAMPLES = 1500, PRESSURE_MIN_SAMPLES = 500;
constexpr float ACC_TAU = 0.10f, PRESSURE_THRESH = 0.0025f, PRESSURE_PERSIST_S = 30.0f;
constexpr float P0_A = 100.0f, P0_D = 1.0f;
constexpr int WEAR_WIN = 12, HIST_LEN = 64, MAX_STAGES = 4, MAX_CURVE = 16;

struct TyreFile {
  float rolling_radius_m, tread_depth_mm, slip_stiffness_norm_new;
  float stage_wear[MAX_STAGES]; int n_stages;
  float curve_w[MAX_CURVE], curve_r[MAX_CURVE]; int n_curve;
  float temp_coeff_per_c, ref_temp_c, radius_loss_per_unit_pressure_loss;
  float slip_excess_ratio_alarm, absolute_slip_alarm, min_force_ratio_for_check;
  float target_slip, initial_cut_scale, release_rate_per_s, hold_time_s;
};
struct Vehicle { float mass = 200.f, rear_share = 0.62f, cg_height = 0.55f, wheelbase = 1.30f, j_rear = 0.50f; };
struct RideReport { bool valid = false; float cx_comp = 0; uint8_t stage = 0; bool new_stage = false; float wear_est = 0; };

class TorqueTalk {
 public:
  // RLS state k = a*f + d (public for telemetry)
  float a, d, d_fast = 0, scale = 1, wear_est = 0, pressure_loss_est = 0, odo = 0;
  uint32_t n_gated = 0; uint8_t stage = 0; bool low_grip = false, pressure_alert = false, passport_mismatch = false;

  TorqueTalk(const TyreFile& tf, const Vehicle& v = Vehicle()) : tf_(tf), veh_(v) {
    a = 1.0f / tf.slip_stiffness_norm_new; d = 0.0f;
  }

  void startRide() {
    p11_ = P0_A; p12_ = 0; p22_ = P0_D; n_gated = 0; have_prev_ = false; acc_f_ = alpha_f_ = 0;
    pressure_timer_ = 0; d_fast = have_d_ref_ ? d_ref_ : d;
  }

  // 50 Hz: slip-signature estimator + pressure monitor
  void slowStep(float motor_torque, float w_rear, float w_front, float dt) {
    const float r = tf_.rolling_radius_m, v = w_front * r;
    odo += v * dt;
    const float kf = dt / (ACC_TAU + dt);
    if (have_prev_) { acc_f_ += kf * ((v - prev_v_) / dt - acc_f_); alpha_f_ += kf * ((w_rear - prev_wr_) / dt - alpha_f_); }
    prev_v_ = v; prev_wr_ = w_rear; have_prev_ = true;
    if (v < GATE_MIN_SPEED || fabsf(acc_f_) > GATE_MAX_ACCEL || low_grip) return;
    const float fz = rearLoad(acc_f_), r_eff = r - tf_.tread_depth_mm * 1e-3f * wear_est;
    const float f = ((motor_torque - veh_.j_rear * alpha_f_) / r_eff) / fz;
    if (fabsf(f) > GATE_MAX_FORCE) return;
    const float k = w_rear / w_front - 1.0f;
    if (fabsf(k - d) > GATE_MAX_SLIP) return;
    const float px1 = p11_ * f + p12_, px2 = p12_ * f + p22_, den = RLS_LAMBDA + f * px1 + px2;
    const float g1 = px1 / den, g2 = px2 / den, err = k - (a * f + d);
    a += g1 * err; d += g2 * err;
    p11_ = (p11_ - g1 * px1) / RLS_LAMBDA; p12_ = (p12_ - g1 * px2) / RLS_LAMBDA; p22_ = (p22_ - g2 * px2) / RLS_LAMBDA;
    n_gated++;
    d_fast += PRESS_ALPHA * ((k - a * f) - d_fast);
    if (have_d_ref_ && n_gated > PRESSURE_MIN_SAMPLES) {
      const float rise = d_fast - d_ref_;
      pressure_timer_ = rise > PRESSURE_THRESH ? pressure_timer_ + dt : 0.0f;
      if (pressure_timer_ >= PRESSURE_PERSIST_S && !pressure_alert) {
        pressure_alert = true; pressure_loss_est = rise / tf_.radius_loss_per_unit_pressure_loss;
      }
    }
  }

  // once per ride: temperature-compensated stiffness -> wear % against the ANSYS curve -> stage
  RideReport endRide(float ambient_c) {
    RideReport rep; rep.stage = stage; rep.wear_est = wear_est;
    if (n_gated < MIN_RIDE_SAMPLES || a <= 0.0f) return rep;
    const float cx_comp = (1.0f / a) / expf(tf_.temp_coeff_per_c * (ambient_c - tf_.ref_temp_c));
    rep.valid = true; rep.cx_comp = cx_comp;
    if (!pressure_alert) { if (have_d_ref_) d_ref_ += 0.3f * (d - d_ref_); else { d_ref_ = d; have_d_ref_ = true; } }
    const float lc = logf(cx_comp);
    hist_[hist_head_] = lc; hist_head_ = (hist_head_ + 1) % HIST_LEN; if (hist_n_ < HIST_LEN) hist_n_++;
    if (first_n_ < WEAR_WIN) { first_sum_ += lc; first_n_++; }
    if (!have_cx_new_ && first_n_ == WEAR_WIN) {
      cx_new_ = expf(first_sum_ / WEAR_WIN); have_cx_new_ = true;
      passport_mismatch = fabsf(cx_new_ / tf_.slip_stiffness_norm_new - 1.0f) > 0.15f;
    }
    if (have_cx_new_) {
      const int n = hist_n_ < WEAR_WIN ? hist_n_ : WEAR_WIN;
      float s = 0; for (int i = 1; i <= n; i++) s += hist_[(hist_head_ + HIST_LEN - i) % HIST_LEN];
      wear_est = invertWear(expf(s / n) / cx_new_);
      uint8_t st = 0; for (int i = 0; i < tf_.n_stages; i++) if (wear_est >= tf_.stage_wear[i]) st++;
      if (st < max_stage_) st = max_stage_;
      if (st > max_stage_) rep.new_stage = true;
      max_stage_ = stage = st;
    }
    rep.stage = stage; rep.wear_est = wear_est;
    return rep;
  }

  // replay hook (PC cross-check): per-ride logic from a stored ride summary
  RideReport endRideFromSummary(float cx_raw, float d_, uint32_t n, float odo_, float ambient_c) {
    a = 1.0f / cx_raw; d = d_; n_gated = n; odo = odo_; return endRide(ambient_c);
  }

  // 1 kHz: Grip-Aware Regen. Returns scale 0..1 for the regen torque request.
  float fastStep(float applied_torque, float w_rear, float w_front, float regen_request, float dt) {
    const float r = tf_.rolling_radius_m, v = w_front * r;
    if (v < 1.0f || regen_request >= 0.0f) { scale = fminf(1.0f, scale + tf_.release_rate_per_s * dt); low_grip = false; return scale; }
    const float k = w_rear / w_front - 1.0f - d;
    k_filt_ += (dt / (0.005f + dt)) * (k - k_filt_);
    const float fz = rearLoad(-fabsf(applied_torque) / r / veh_.mass), f = (applied_torque / r) / fz;
    const float excess = fabsf(k_filt_) / fmaxf(fabsf(a * f), 0.004f);
    if (fabsf(f) > tf_.min_force_ratio_for_check && (excess > tf_.slip_excess_ratio_alarm || fabsf(k_filt_) > tf_.absolute_slip_alarm)) {
      if (!low_grip) scale = fminf(scale, tf_.initial_cut_scale);
      low_grip = true; hold_ = tf_.hold_time_s;
    }
    const float tgt = tf_.target_slip;
    if (low_grip) {
      if (fabsf(k_filt_) > 1.4f * tgt) scale = fmaxf(0.0f, scale - 4.0f * dt);
      else if (fabsf(k_filt_) < 0.8f * tgt) scale = fminf(1.0f, scale + tf_.release_rate_per_s * dt);
      if (fabsf(k_filt_) < tgt) { hold_ -= dt; if (hold_ <= 0.0f) low_grip = false; }
    } else {
      scale = fminf(1.0f, scale + tf_.release_rate_per_s * dt);
    }
    return scale;
  }

 private:
  TyreFile tf_; Vehicle veh_;
  float p11_ = P0_A, p12_ = 0, p22_ = P0_D;
  bool have_prev_ = false; float prev_v_ = 0, prev_wr_ = 0, acc_f_ = 0, alpha_f_ = 0;
  float d_ref_ = 0; bool have_d_ref_ = false; float pressure_timer_ = 0;
  float hist_[HIST_LEN] = {0}; int hist_head_ = 0, hist_n_ = 0;
  float cx_new_ = 0; bool have_cx_new_ = false; float first_sum_ = 0; int first_n_ = 0; uint8_t max_stage_ = 0;
  float hold_ = 0, k_filt_ = 0;

  float rearLoad(float acc) const { return veh_.mass * G * veh_.rear_share + veh_.mass * acc * veh_.cg_height / veh_.wheelbase; }

  float curve(float w) const {
    float v = tf_.curve_r[tf_.n_curve - 1];
    for (int k = 0; k < tf_.n_curve - 1; k++)
      if (w <= tf_.curve_w[k + 1]) { v = tf_.curve_r[k] + (tf_.curve_r[k + 1] - tf_.curve_r[k]) * (w - tf_.curve_w[k]) / (tf_.curve_w[k + 1] - tf_.curve_w[k]); break; }
    return v;
  }
  float invertWear(float ratio) const {
    float best = 0, be = 1e30f;
    for (int i = 0; i <= 40; i++) { const float w = i / 40.0f, e = fabsf(curve(w) - ratio); if (e < be) { be = e; best = w; } }
    return best;
  }
};

}  // namespace tt

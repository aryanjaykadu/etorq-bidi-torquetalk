// GripPing — on-device C++ (float, fixed state). Mirrors torquetalk/gripping.py.
// step() at 1 kHz returns the torque to ADD to the motor command (the probe doublet).
#pragma once
#include <math.h>
#include <stdint.h>

namespace gp {

constexpr float PING_PERIOD = 0.5f, PING_F = 0.15f, T_BASE = 0.020f, T_PLUS = 0.060f, T_MINUS = 0.060f,
                T_SETTLE = 0.030f, MEAS_LAST = 0.020f, CRUISE_MAX_F = 0.12f, G = 9.81f;
constexpr float GP_EPS = 1e-4f;   // timer tolerance (parity with the Python reference)
constexpr int MAX_SPEEDS = 8, MAX_MU = 12;

struct PingTable { int n_speeds, n_mu; float speeds_kmh[MAX_SPEEDS]; float mu[MAX_MU]; float R[MAX_SPEEDS][MAX_MU]; };

class GripPing {
 public:
  float mu_est = 0.9f, mu_age = 99.f, last_R = 1.f; uint32_t pings = 0;
  float rb_[3] = {1.f, 1.f, 1.f}; uint32_t nr_ = 0;     // last three ping ratios

  GripPing(const PingTable& tb, float radius, float mass = 200.f, float rear_share = 0.62f, float v_min = 4.f)
      : tb_(tb), r_(radius), m_(mass), share_(rear_share), vmin_(v_min) {}

  float step(float slip, float a_hat, float base_torque, bool regen, float v, float dt) {
    const float fz = m_ * G * share_;
    mu_age += dt;
    const bool cruising = !regen && v > vmin_ && fabsf(base_torque / r_ / fz) < CRUISE_MAX_F;
    if (!cruising) { st_ = IDLE; t_ = 0; return 0; }
    since_ += dt; v_last_ = v;
    if (st_ == IDLE) {
      if (since_ >= PING_PERIOD - GP_EPS) { st_ = BASE; t_ = 0; kb_ = 0; nb_ = 0; }
      return 0;
    }
    t_ += dt;
    switch (st_) {
      case BASE:
        kb_ += slip; nb_++;
        if (t_ >= T_BASE - GP_EPS) { dT_ = PING_F * fz * r_; st_ = PLUS; t_ = 0; kp_ = 0; np_ = 0; }
        return 0;
      case PLUS:
        if (t_ > T_PLUS - MEAS_LAST + GP_EPS) { kp_ += slip; np_++; }
        if (t_ >= T_PLUS - GP_EPS) { st_ = MINUS; t_ = 0; return -dT_; }
        return dT_;
      case MINUS:
        if (t_ >= T_MINUS - GP_EPS) { st_ = SETTLE; t_ = 0; return 0; }
        return -dT_;
      case SETTLE:
        if (t_ >= T_SETTLE - GP_EPS) {
          const float dk = kp_ / (np_ ? np_ : 1) - kb_ / (nb_ ? nb_ : 1);
          const float expected = a_hat * PING_F;
          last_R = expected > 0 ? dk / expected : 1.f;
          // "quick to fear, slow to trust": a single low-grip ping acts at once; higher grip needs the
          // median of the last three pings (rejects a lone optimistic outlier). R rises as grip falls.
          rb_[nr_ % 3] = last_R; nr_++;
          {
            const int n = nr_ < 3 ? (int)nr_ : 3;
            float med;
            if (n == 1) med = rb_[0];
            else if (n == 2) med = 0.5f * (rb_[0] + rb_[1]);
            else { const float a = rb_[0], b = rb_[1], c = rb_[2]; med = fmaxf(fminf(a, b), fminf(fmaxf(a, b), c)); }
            mu_est = muFromR(last_R > med ? last_R : med, v);
          }
          mu_age = 0; pings++; st_ = IDLE; since_ = 0;
        }
        return 0;
      default: return 0;
    }
  }

  float regenPreset(float request_torque, float margin = 0.85f) const {
    if (mu_age > 1.f || request_torque >= 0) return 1.f;
    const float f_allowed = margin * mu_est * m_ * G * share_ * 0.9f;
    const float s = f_allowed * r_ / fabsf(request_torque);
    return s < 0.05f ? 0.05f : (s > 1.f ? 1.f : s);
  }

  float muFromR(float R, float v) const {
    float kmh = v * 3.6f;
    if (kmh < tb_.speeds_kmh[0]) kmh = tb_.speeds_kmh[0];
    if (kmh > tb_.speeds_kmh[tb_.n_speeds - 1]) kmh = tb_.speeds_kmh[tb_.n_speeds - 1];
    int j = 0; while (j < tb_.n_speeds - 2 && kmh > tb_.speeds_kmh[j + 1]) j++;
    const float f = (kmh - tb_.speeds_kmh[j]) / (tb_.speeds_kmh[j + 1] - tb_.speeds_kmh[j]);
    float col[MAX_MU];
    for (int i = 0; i < tb_.n_mu; i++) col[i] = tb_.R[j][i] + f * (tb_.R[j + 1][i] - tb_.R[j][i]);
    if (R >= col[0]) return tb_.mu[0];
    for (int i = 0; i < tb_.n_mu - 1; i++)
      if (col[i] >= R && R >= col[i + 1]) return tb_.mu[i] + (tb_.mu[i + 1] - tb_.mu[i]) * (col[i] - R) / (col[i] - col[i + 1]);
    return tb_.mu[tb_.n_mu - 1];
  }

 private:
  enum State { IDLE, BASE, PLUS, MINUS, SETTLE };
  PingTable tb_; float r_, m_, share_, vmin_;
  State st_ = IDLE; float t_ = 0, since_ = 0, kb_ = 0, kp_ = 0, dT_ = 0, v_last_ = 10.f; int nb_ = 0, np_ = 0;
};

}  // namespace gp

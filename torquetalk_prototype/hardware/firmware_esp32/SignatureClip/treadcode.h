// TreadCode decoder — on-device C++ (float, fixed buffers, no heap). Mirrors torquetalk/treadcode.py.
// push(): per accelerometer sample (band-pass -> envelope -> wheel-angle bin).  decode(): ~1 Hz.
// useMotorSignal(): Sensorless Signature — feed the FOC voltage command v_q instead of an accelerometer
//   (2-stage band-pass, adaptive canceller for EMF harmonics, warm-up, gating, all motor orders notched).
// Memory: 2 x 720 floats (bins) + codebook (16 x 34 bytes). Matched filter is sparse (edges only).
#pragma once
#include <math.h>
#include <stdint.h>

namespace tc {

constexpr int BINS = 720, N_PITCH = 34, MAX_CODES = 16, N_HIDDEN = 6, N_ORDERS = 6, HALF_W = 5, MAX_AFC = 4, MAX_NOTCH = 16;
constexpr float LENGTHS[3] = {0.85f, 1.00f, 1.15f};
constexpr int HIDDEN[N_HIDDEN] = {2, 8, 13, 19, 25, 30};
constexpr int ORDERS[N_ORDERS] = {23, 46, 69, 92, 115, 138};
constexpr float TC_2PI = 6.28318530718f, TC_WIDTH = 1.5f;
constexpr float MARGIN_MIN = 0.08f, WEAR_MIN = 0.03f;

struct Result { int id = -1; int wear_stage = 0; float score = 0, margin = 0, wear_margin = 0, revs = 0; bool accepted = false; };

class Decoder {
 public:
  Decoder(const uint8_t (*book)[N_PITCH], int n_codes, float fs, float f_lo = 250.f, float f_hi = 700.f)
      : book_(book), n_(n_codes) {
    const float f0 = sqrtf(f_lo * f_hi), bw = log2f(f_hi / f_lo), w0 = TC_2PI * f0 / fs;
    const float alpha = sinf(w0) * sinhf(logf(2.f) / 2.f * bw * w0 / sinf(w0)), a0 = 1 + alpha;
    b0_ = alpha / a0; b2_ = -alpha / a0; a1_ = -2 * cosf(w0) / a0; a2_ = (1 - alpha) / a0;
    ke_ = 1 - expf(-1.f / (fs * 0.0008f));
    for (int c = 0; c < n_; c++) for (int w = 0; w < 2; w++) norm_[c][w] = templateNorm(c, w);
    reset();
  }
  void reset() {
    for (int i = 0; i < BINS; i++) { acc_[i] = 0; cnt_[i] = 0; }
    have0_ = false; revs_ = 0; env_ = 0; seen_ = 0;
    for (int k = 0; k < 2; k++) zs_[k][0] = zs_[k][1] = 0;
    for (int k = 0; k < MAX_AFC; k++) afcw_[k][0] = afcw_[k][1] = 0;
  }

  // Sensorless Signature: motor-signal path (mirrors torquetalk/sensorless.py make_decoder)
  void useMotorSignal(int pole_pairs, int warmup = 320, float mu = 0.002f) {
    stages_ = 2; warm_ = (uint32_t)warmup; mu_ = mu;
    n_notch_ = 0; for (int k = 1; k <= MAX_NOTCH - 1 && pole_pairs * k <= BINS / 2 - 15; k++) notch_[n_notch_++] = pole_pairs * k;
    n_afc_ = 2; afc_[0] = 6 * pole_pairs; afc_[1] = 12 * pole_pairs;
    reset();
  }

  // valid = false: filters keep running but nothing is binned (e.g. 30 ms after a current-command step)
  void push(float a, float theta, bool valid = true) {
    float y = a;
    for (int k = 0; k < stages_; k++) {
      const float x = y;
      y = b0_ * x + zs_[k][0];
      zs_[k][0] = -a1_ * y + zs_[k][1];   // b1 = 0
      zs_[k][1] = b2_ * x - a2_ * y;
    }
    float m = fmodf(theta, TC_2PI); if (m < 0) m += TC_2PI;
    if (n_afc_) {
      float c[MAX_AFC], s[MAX_AFC];
      for (int k = 0; k < n_afc_; k++) { c[k] = cosf(afc_[k] * m); s[k] = sinf(afc_[k] * m); y -= afcw_[k][0] * c[k] + afcw_[k][1] * s[k]; }
      for (int k = 0; k < n_afc_; k++) { afcw_[k][0] += mu_ * y * c[k]; afcw_[k][1] += mu_ * y * s[k]; }
    }
    env_ += ke_ * (fabsf(y) - env_);
    if (++seen_ <= warm_ || !valid) return;
    int b = (int)(m / TC_2PI * BINS) % BINS;
    acc_[b] += env_; cnt_[b] += 1;
    if (!have0_) { theta0_ = theta; have0_ = true; }
    revs_ = (theta - theta0_) / TC_2PI;
  }

  Result decode() {
    float p[BINS];
    profile(p);
    // best (score, id, wear, shift) and runner-ups
    float best = -9, best_other_id = -9; int bid = -1, bw = 0;
    float sc[MAX_CODES][2];
    for (int c = 0; c < n_; c++) for (int w = 0; w < 2; w++) sc[c][w] = bestShiftScore(p, c, w);
    for (int c = 0; c < n_; c++) for (int w = 0; w < 2; w++) if (sc[c][w] > best) { best = sc[c][w]; bid = c; bw = w; }
    for (int c = 0; c < n_; c++) if (c != bid) for (int w = 0; w < 2; w++) if (sc[c][w] > best_other_id) best_other_id = sc[c][w];
    Result r; r.id = bid; r.wear_stage = bw; r.score = best; r.margin = best - best_other_id;
    r.wear_margin = best - sc[bid][1 - bw]; r.revs = revs_;
    r.accepted = r.margin >= MARGIN_MIN && r.wear_margin >= WEAR_MIN;
    return r;
  }

 private:
  const uint8_t (*book_)[N_PITCH]; int n_;
  float b0_, b2_, a1_, a2_, zs_[2][2] = {{0, 0}, {0, 0}}, env_ = 0, ke_;
  int stages_ = 1, n_notch_ = N_ORDERS, n_afc_ = 0;
  int notch_[MAX_NOTCH] = {23, 46, 69, 92, 115, 138}, afc_[MAX_AFC] = {0, 0, 0, 0};
  float afcw_[MAX_AFC][2] = {}, mu_ = 0.002f;
  uint32_t warm_ = 0, seen_ = 0;
  float acc_[BINS]; uint32_t cnt_[BINS];
  bool have0_ = false; float theta0_ = 0, revs_ = 0;
  float norm_[MAX_CODES][2];

  int edges(int c, int w, float* out) const {   // edge angles in bins
    float len[N_PITCH], tot = 0;
    for (int i = 0; i < N_PITCH; i++) { len[i] = LENGTHS[book_[c][i]]; tot += len[i]; }
    int n = 0; float start = 0;
    for (int i = 0; i < N_PITCH; i++) {
      const float pitch = 360.f * len[i] / tot;
      out[n++] = start / 360.f * BINS;
      if (w) for (int h = 0; h < N_HIDDEN; h++) if (HIDDEN[h] == i) out[n++] = (start + 0.5f * pitch) / 360.f * BINS;
      start += pitch;
    }
    return n;
  }
  static float g(float d) { return expf(-0.5f * (d / TC_WIDTH) * (d / TC_WIDTH)); }

  float templateNorm(int c, int w) const {     // ||t - mean(t)|| of the full Gaussian-blob template
    float e[N_PITCH + N_HIDDEN]; const int n = edges(c, w, e);
    float t[BINS]; float s = 0;
    for (int i = 0; i < BINS; i++) {
      float v = 0;
      for (int k = 0; k < n; k++) { float d = fmodf(i - e[k] + BINS * 1.5f, (float)BINS) - BINS * 0.5f; v += g(d); }
      t[i] = v; s += v;
    }
    const float mean = s / BINS; float nn = 0;
    for (int i = 0; i < BINS; i++) { const float d = t[i] - mean; nn += d * d; }
    return sqrtf(nn);
  }

  void profile(float* p) const {
    float mean = 0;
    for (int i = 0; i < BINS; i++) { p[i] = cnt_[i] ? acc_[i] / cnt_[i] : 0.f; mean += p[i]; }
    mean /= BINS;
    for (int i = 0; i < BINS; i++) p[i] -= mean;
    for (int o = 0; o < n_notch_; o++) {          // notch motor-locked orders
      float cc = 0, ss = 0;
      for (int i = 0; i < BINS; i++) { const float a = TC_2PI * notch_[o] * i / BINS; cc += p[i] * cosf(a); ss += p[i] * sinf(a); }
      cc *= 2.f / BINS; ss *= 2.f / BINS;
      for (int i = 0; i < BINS; i++) { const float a = TC_2PI * notch_[o] * i / BINS; p[i] -= cc * cosf(a) + ss * sinf(a); }
    }
    float nn = 0; for (int i = 0; i < BINS; i++) nn += p[i] * p[i];
    nn = sqrtf(nn); if (nn > 0) for (int i = 0; i < BINS; i++) p[i] /= nn;
  }

  // circular correlation of the (zero-mean, unit) profile with the sparse template, max over shifts
  float bestShiftScore(const float* p, int c, int w) const {
    float e[N_PITCH + N_HIDDEN]; const int n = edges(c, w, e);
    int ei[N_PITCH + N_HIDDEN]; float wk[N_PITCH + N_HIDDEN][2 * HALF_W + 1];
    for (int k = 0; k < n; k++) {
      ei[k] = (int)floorf(e[k]); const float fr = e[k] - ei[k];
      for (int d = -HALF_W; d <= HALF_W; d++) wk[k][d + HALF_W] = g(d - fr);
    }
    float best = -9;
    for (int s = 0; s < BINS; s++) {              // template shifted by s bins
      float acc = 0;
      for (int k = 0; k < n; k++) {
        const int base = ei[k] + s;
        for (int d = -HALF_W; d <= HALF_W; d++) acc += wk[k][d + HALF_W] * p[(base + d + 2 * BINS) % BINS];
      }
      if (acc > best) best = acc;
    }
    return best / norm_[c][w];
  }
};

}  // namespace tc

// Virtual Equa Lab — firmware-in-the-loop digital twin of the Equa Lab (TyreLab) desk rig.
//
// The rig's real on-device code runs unmodified in closed loop with simulated physics:
//   firmware : treadcode.h (Signature decoder), gripping.h (Feel), the TyreLab.ino supervisory logic (ported 1:1)
//   physics  : test wheel + motor (FOC current loop as a 0.5 ms lag, torque limit), drum at set surface speed,
//              tyre longitudinal force from the brush/Fiala model with the FEA slip stiffness and a relaxation length,
//              accelerometer = tread-edge impacts (the molded codebook) through a damped resonance + noise,
//              AS5600 angle noise, wheel-speed filter, drum encoder quantisation.
// Modes:
//   calibrate  -> runs the rig's ping-table calibration on virtual surfaces, writes pingtable_virtual.h
//   scenario   -> dry read + Feel tracking + wet surface + regen test (Feel on and off), writes CSV + JSON
// Build (MSVC): cl /O2 /EHsc /std:c++17 virtual_lab.cpp      Run: virtual_lab calibrate ; virtual_lab scenario
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <random>
#include <string>
#include <vector>
#include <algorithm>
#include "../firmware_esp32/TyreLab/treadcode.h"
#include "../firmware_esp32/TyreLab/codebook.h"
#include "../firmware_esp32/TyreLab/gripping.h"
#if __has_include("pingtable_virtual.h")
#include "pingtable_virtual.h"
#define HAVE_VTABLE 1
#endif
#include "../firmware_esp32/TyreLab/pingtable_rig.h"

// ---------------- rig constants (same as TyreLab.ino)
constexpr float WHEEL_R = 0.050f, FZ_RIG = 30.0f, KT = 0.40f, I_MAX = 1.5f;
constexpr float RIG_A_HAT = 1.0f / 14.0f;
constexpr double PI2 = 6.283185307179586;
// ---------------- physics parameters
constexpr double DT = 1e-4;                 // 10 kHz physics
constexpr double J_WHEEL = 2.2e-4;          // kg m^2, GBM5208 rotor + cast wheel + hub
constexpr double CK_NORM = 12.5;            // C_kappa / Fz from the full-tyre FEA (Equa, balance tread)
constexpr double RELAX = 0.015;             // m, tread relaxation length at rig scale
constexpr double TAU_I = 5e-4;              // s, current-loop lag
constexpr double ACC_FS = 3200.0;
constexpr double F_RES = 520.0, TAU_RES = 0.0025;   // cast-PU tread impact resonance

struct Surface { const char* name; double mu; };

static double fiala(double ck, double mu, double fz, double kappa) {
  const double s = std::fabs(kappa) / (1 + std::fabs(kappa));
  const double t = std::min(ck * s / (3 * mu * fz), 1.0);
  return (kappa >= 0 ? 1 : -1) * mu * fz * (3 * t - 3 * t * t + t * t * t);
}

struct Rig {
  // state
  double theta = 0.3, omega = 0, kappa_lag = 0, torque = 0, t = 0;
  double drum_v = 2.0, mu = 0.9;
  // sensors
  std::mt19937 rng{7};
  std::normal_distribution<double> n01{0, 1};
  double wheel_v_filt = 0;
  // accelerometer: superposed decaying resonances from tread-edge impacts
  std::vector<double> edges_rad;  std::vector<std::pair<double, double>> ringing;   // (start time, amplitude)
  double next_acc = 0;
  int code = 3, wear = 0;

  void setTyre(int c, int w) {
    code = c; wear = w; edges_rad.clear();
    float e[tc::N_PITCH + tc::N_HIDDEN]; float len[tc::N_PITCH], tot = 0;
    for (int i = 0; i < tc::N_PITCH; i++) { len[i] = tc::LENGTHS[TREADCODE_BOOK[c][i]]; tot += len[i]; }
    double a = 0;
    for (int i = 0; i < tc::N_PITCH; i++) {
      const double p = PI2 * len[i] / tot;
      edges_rad.push_back(a);
      if (w) for (int h = 0; h < tc::N_HIDDEN; h++) if (tc::HIDDEN[h] == i) edges_rad.push_back(a + 0.5 * p);
      a += p;
    }
    (void)e;
  }
  // one physics step; returns true when an accelerometer sample is ready in *acc
  bool step(double torque_cmd, double* acc) {
    torque += (std::clamp(torque_cmd, -(double)(KT * I_MAX), (double)(KT * I_MAX)) - torque) * DT / TAU_I;
    const double v = std::max(drum_v, 0.05);
    const double kappa = (omega * WHEEL_R - v) / v;
    kappa_lag += (kappa - kappa_lag) * v / RELAX * DT;                                 // tyre relaxation
    const double fx = fiala(CK_NORM * FZ_RIG, mu, FZ_RIG, kappa_lag);
    const double rr = 0.012 * FZ_RIG;
    const double prev = theta;
    omega += (torque - fx * WHEEL_R - rr * WHEEL_R * (omega > 0 ? 1 : -1)) / J_WHEEL * DT;
    theta += omega * DT; t += DT;
    // tread edges entering the contact patch
    const double a0 = std::fmod(prev, PI2), a1 = a0 + (theta - prev);
    for (double e : edges_rad)
      for (double k = 0; k <= 1; k++) {
        const double ee = e + k * PI2;
        if (ee > a0 && ee <= a1) ringing.push_back({t, (v / 2.0) * (1 + 0.15 * n01(rng))});
      }
    if (t + 1e-12 >= next_acc) {
      next_acc += 1.0 / ACC_FS;
      double s = 0;
      for (auto& r : ringing) { const double dt = t - r.first; s += r.second * std::exp(-dt / TAU_RES) * std::sin(PI2 * F_RES * dt); }
      ringing.erase(std::remove_if(ringing.begin(), ringing.end(), [&](auto& r) { return t - r.first > 8 * TAU_RES; }), ringing.end());
      s += 0.35 * n01(rng);                                        // drum texture + sensor noise
      s += 0.3 * std::sin(11 * 6 * theta);                         // motor cogging (11 pole pairs x 6)
      *acc = s;
      return true;
    }
    return false;
  }
  // what the firmware sees at 1 kHz
  double measuredSlip(double bias = 0) {
    const double wv = omega * WHEEL_R * (1 + 0.002 * n01(rng));
    wheel_v_filt += (wv - wheel_v_filt) * 0.2;                     // SimpleFOC velocity LPF
    const double dv = drum_v * (1 + 0.001 * n01(rng));             // drum encoder
    return dv > 0.2 ? wheel_v_filt / dv - 1.0 - bias : 0.0;
  }
};

// ---------------- the TyreLab.ino supervisory loop, ported 1:1 (1 kHz)
struct Firmware {
  tc::Decoder treadcode{TREADCODE_BOOK, TREADCODE_N, 3200.0f};
  gp::GripPing ping;
  bool grippingOn = true, regenTest = false;
  double regenF = 0.25;                       // regen request as a fraction of Fz (the rig's r command uses 0.25)
  double regenStart = 0, regenScale = 1, torqueCmd = 0;
  tc::Result last;
  explicit Firmware(const gp::PingTable& tb) : ping(tb, WHEEL_R, FZ_RIG / (gp::G * 0.62f), 0.62f, 0.8f) {}
  double loop1k(double t, double slip, double drumSpeed) {
    double base = 0, request = 0;
    if (regenTest) {
      const double tt = t - regenStart;
      request = -regenF * FZ_RIG * WHEEL_R * std::min(tt / 0.15, 1.0);
      base = request;
      if (tt > 3.0) regenTest = false;
    }
    const double add = grippingOn ? ping.step((float)slip, RIG_A_HAT, (float)base, request < 0, (float)drumSpeed, 0.001f) : 0.0;
    if (request < 0) {
      if (t - regenStart < 0.002) regenScale = grippingOn ? ping.regenPreset((float)(-regenF * FZ_RIG * WHEEL_R)) : 1.0;
      if (std::fabs(slip) > 0.08) regenScale = std::max(0.05, regenScale - 4.0 * 0.001);
    } else regenScale = 1.0;
    torqueCmd = (request < 0 ? request * regenScale : base) + add;
    return torqueCmd;
  }
};

// ---------------- calibration: the rig procedure, virtually
static int calibrate() {
  const float speeds[5] = {3.6f, 5.4f, 7.2f, 9.0f, 10.8f};
  const float mus[6] = {0.18f, 0.26f, 0.35f, 0.55f, 0.9f, 1.1f};
  float R[5][6];
  for (int si = 0; si < 5; si++)
    for (int mi = 0; mi < 6; mi++) {
      Rig rig; rig.setTyre(3, 0); rig.drum_v = speeds[si] / 3.6; rig.mu = mus[mi]; rig.omega = rig.drum_v / WHEEL_R;
      Firmware fw(PING_TABLE_RIG);
      std::vector<float> rs; uint32_t seen = 0; double acc;
      for (long k = 0; k < (long)(20.0 / DT); k++) {
        rig.step(fw.torqueCmd, &acc);
        if (k % 10 == 0) fw.loop1k(rig.t, rig.measuredSlip(), rig.drum_v);
        if (fw.ping.pings != seen) { seen = fw.ping.pings; if (rig.t > 1.0) rs.push_back(fw.ping.last_R); }
      }
      std::sort(rs.begin(), rs.end());                             // trimmed mean of the middle 50 %
      double sum = 0; int n = 0;
      for (size_t q = rs.size() / 4; q < rs.size() * 3 / 4; q++) { sum += rs[q]; n++; }
      R[si][mi] = n ? (float)(sum / n) : 1.f;
      printf("cal v=%.1f km/h mu=%.2f  R=%.3f  (%zu pings)\n", speeds[si], mus[mi], R[si][mi], rs.size());
    }
  // R must fall as grip rises (firmware interpolates R -> mu): pool-adjacent-violators per speed row
  for (int si = 0; si < 5; si++) {
    std::vector<std::pair<double, int>> blocks;  // (mean, count)
    for (int mi = 0; mi < 6; mi++) {
      blocks.push_back({R[si][mi], 1});
      while (blocks.size() > 1 && blocks[blocks.size() - 2].first < blocks.back().first) {
        auto b = blocks.back(); blocks.pop_back();
        auto& a = blocks.back(); a.first = (a.first * a.second + b.first * b.second) / (a.second + b.second); a.second += b.second;
      }
    }
    int mi = 0;
    for (auto& b : blocks) for (int c = 0; c < b.second; c++) R[si][mi++] = (float)b.first + 1e-4f * (5 - mi);   // strictly decreasing
  }
  FILE* f = fopen("pingtable_virtual.h", "w");
  fprintf(f, "// Feel ping table calibrated on the VIRTUAL Equa Lab (virtual_lab calibrate). Same procedure as the real rig.\n");
  fprintf(f, "#pragma once\n#include \"../firmware_esp32/TyreLab/gripping.h\"\nstatic const gp::PingTable PING_TABLE_VIRTUAL = {\n  5, 6,\n");
  fprintf(f, "  {3.6f, 5.4f, 7.2f, 9.0f, 10.8f},\n  {0.18f, 0.26f, 0.35f, 0.55f, 0.9f, 1.1f},\n  {\n");
  for (int si = 0; si < 5; si++) {
    fprintf(f, "    {");
    for (int mi = 0; mi < 6; mi++) fprintf(f, "%.4ff%s", R[si][mi], mi < 5 ? ", " : "");
    fprintf(f, "},\n");
  }
  fprintf(f, "  }\n};\n");
  fclose(f);
  printf("wrote pingtable_virtual.h\n");
  return 0;
}

// ---------------- scenario
static void runScenario(const gp::PingTable& tb, bool feel, const char* tag, FILE* js, bool first) {
  Rig rig; rig.setTyre(3, 1);                 // tyre #3, past 50 % wear (hidden grooves open)
  rig.drum_v = 2.0; rig.mu = 0.9; rig.omega = rig.drum_v / WHEEL_R;
  Firmware fw(tb); fw.grippingOn = feel; fw.regenF = 0.55;     // hard regen: more than the wet surface can carry
  std::string csv = std::string("virtual_lab_") + tag + ".csv";
  FILE* f = fopen(csv.c_str(), "w");
  fprintf(f, "t,mu_true,mu_est,slip,torque,regen_scale,code_id,code_wear,code_margin,accepted\n");
  double acc, lockT = -1, peakSlipWet = 0; int lockId = -1, lockWear = -1;
  std::vector<std::pair<double, double>> muErr;   // (mu_true, mu_est) once settled
  const double T_END = 40.0;
  for (long k = 0; k < (long)(T_END / DT); k++) {
    const double t = rig.t;
    if (t >= 22.0) rig.mu = 0.45;               // wet painted surface from 22 s
    if (t >= 32.0 && !fw.regenTest && fw.regenStart < 1) { fw.regenTest = true; fw.regenStart = t; }
    if (rig.step(fw.torqueCmd, &acc)) fw.treadcode.push((float)acc, (float)rig.theta);
    if (k % 10 == 0) {
      const double slip = rig.measuredSlip();
      fw.loop1k(t, slip, rig.drum_v);
      if (fw.regenTest) peakSlipWet = std::max(peakSlipWet, std::fabs((rig.omega * WHEEL_R - rig.drum_v) / rig.drum_v));
      if (k % 200 == 0) {
        if (k % 20000 == 0 && t > 1.0) {        // decode every 2 s, as the rig does
          fw.last = fw.treadcode.decode();
          if (fw.last.accepted && lockT < 0) { lockT = t; lockId = fw.last.id; lockWear = fw.last.wear_stage; }
        }
        fprintf(f, "%.3f,%.3f,%.3f,%.5f,%.4f,%.3f,%d,%d,%.4f,%d\n", t, rig.mu, fw.ping.mu_est, slip, fw.torqueCmd, fw.regenScale,
                fw.last.id, fw.last.wear_stage, fw.last.margin, (int)fw.last.accepted);
        if ((t > 12 && t < 22) || (t > 27 && t < 32)) muErr.push_back({rig.mu, fw.ping.mu_est});
      }
    }
  }
  fclose(f);
  double e_dry = 0, e_wet = 0; int nd = 0, nw = 0;
  for (auto& p : muErr) { if (p.first > 0.6) { e_dry += std::fabs(p.second - p.first); nd++; } else { e_wet += std::fabs(p.second - p.first); nw++; } }
  fprintf(js, "%s  \"%s\": {\"feel\": %s, \"signature_lock_s\": %.2f, \"signature_id\": %d, \"signature_wear\": %d, "
              "\"mu_err_dry\": %.3f, \"mu_err_wet\": %.3f, \"pings\": %u, \"wet_regen_peak_slip_pct\": %.2f}",
          first ? "" : ",\n", tag, feel ? "true" : "false", lockT, lockId, lockWear, (feel && nd) ? e_dry / nd : -1, (feel && nw) ? e_wet / nw : -1,
          fw.ping.pings, 100 * peakSlipWet);
  printf("[%s] Signature lock %.1f s -> id %d wear %d | mu error dry %.3f wet %.3f | wet regen peak slip %.2f %%\n",
         tag, lockT, lockId, lockWear, nd ? e_dry / nd : -1, nw ? e_wet / nw : -1, 100 * peakSlipWet);
}

int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "scenario";
  if (mode == "calibrate") return calibrate();
#ifdef HAVE_VTABLE
  const gp::PingTable& tb = PING_TABLE_VIRTUAL;
  const char* src = "pingtable_virtual.h (virtual calibration)";
#else
  const gp::PingTable& tb = PING_TABLE_RIG;
  const char* src = "pingtable_rig.h (placeholder)";
#endif
  printf("Virtual Equa Lab: firmware-in-the-loop, ping table = %s\n", src);
  FILE* js = fopen("virtual_lab_summary.json", "w");
  fprintf(js, "{\n \"ping_table\": \"%s\",\n \"tyre\": \"codebook #3, 50 %% worn\",\n \"runs\": {\n", src);
  runScenario(tb, true, "feel_on", js, true);
  runScenario(tb, false, "feel_off", js, false);
  fprintf(js, "\n }\n}\n");
  fclose(js);
  return 0;
}

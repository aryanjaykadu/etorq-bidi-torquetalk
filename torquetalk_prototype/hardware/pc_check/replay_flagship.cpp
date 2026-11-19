// PC cross-check: on-device C++ TreadCode + GripPing vs the Python reference (same recorded streams).
// Build (MSVC): cl /O2 /EHsc /std:c++17 replay_flagship.cpp
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include <chrono>
#include "../firmware_esp32/TorqueTalk/treadcode.h"
#include "../firmware_esp32/TorqueTalk/codebook.h"
#include "../firmware_esp32/TorqueTalk/pingtable.h"

static std::vector<std::vector<double>> rows(const std::string& p) {
  std::vector<std::vector<double>> o; std::ifstream in(p); std::string l; std::getline(in, l);
  while (std::getline(in, l)) { std::vector<double> r; std::stringstream ss(l); std::string c; while (std::getline(ss, c, ',')) r.push_back(atof(c.c_str())); o.push_back(r); }
  return o;
}
static double jnum(const std::string& s, const std::string& key, size_t from) {
  size_t i = s.find("\"" + key + "\"", from); i = s.find(':', i); return atof(s.c_str() + i + 1);
}

int main(int argc, char** argv) {
  const std::string dir = argc > 1 ? argv[1] : "../../results/flagship_check";
  std::ifstream jf(dir + "/reference.json"); std::stringstream js; js << jf.rdbuf(); const std::string ref = js.str();
  bool ok = true;
  printf("Flagship on-device C++ cross-check  (TreadCode decoder %zu B, GripPing %zu B)\n", sizeof(tc::Decoder), sizeof(gp::GripPing));
  size_t pos = ref.find("\"treadcode\"");
  for (int k = 0; k < 3; k++) {
    pos = ref.find("\"file\"", pos + 1);
    const int id = (int)jnum(ref, "id", pos), wear = (int)jnum(ref, "wear_stage", pos);
    const double score = jnum(ref, "score", pos), margin = jnum(ref, "margin", pos), fs = jnum(ref, "fs", pos);
    auto s = rows(dir + "/treadcode_" + std::to_string(k) + ".csv");
    tc::Decoder d(TREADCODE_BOOK, TREADCODE_N, (float)fs);
    for (auto& r : s) d.push((float)r[0], (float)r[1]);
    auto t0 = std::chrono::high_resolution_clock::now();
    tc::Result res = d.decode();
    double ms = std::chrono::duration<double, std::milli>(std::chrono::high_resolution_clock::now() - t0).count();
    const bool pass = res.id == id && res.wear_stage == wear && fabs(res.score - score) < 0.01 && fabs(res.margin - margin) < 0.01 && res.accepted;
    ok &= pass;
    printf("[treadcode %d] C++ id %d wear %d score %.4f margin %.4f accepted %d | Python id %d wear %d score %.4f margin %.4f | decode %.1f ms  %s\n",
           k, res.id, res.wear_stage, res.score, res.margin, res.accepted, id, wear, score, margin, ms, pass ? "PASS" : "FAIL");
  }
  pos = ref.find("\"sensorless\"");
  for (int k = 0; k < 2; k++) {
    pos = ref.find("\"file\"", pos + 1);
    const int id = (int)jnum(ref, "id", pos), wear = (int)jnum(ref, "wear_stage", pos);
    const double score = jnum(ref, "score", pos), margin = jnum(ref, "margin", pos), fs = jnum(ref, "fs", pos);
    auto s = rows(dir + "/sensorless_" + std::to_string(k) + ".csv");
    static tc::Decoder d(TREADCODE_BOOK, TREADCODE_N, 3200.0f);
    d.useMotorSignal(23);
    for (auto& r : s) d.push((float)r[0], (float)r[1], r[2] > 0.5);
    tc::Result res = d.decode();
    const bool pass = res.id == id && res.wear_stage == wear && fabs(res.score - score) < 0.01 && fabs(res.margin - margin) < 0.01 && res.accepted;
    ok &= pass;
    printf("[sensorless %d] v_q input: C++ id %d wear %d score %.4f margin %.4f accepted %d | Python id %d wear %d score %.4f margin %.4f  %s\n",
           k, res.id, res.wear_stage, res.score, res.margin, res.accepted, id, wear, score, margin, pass ? "PASS" : "FAIL");
    (void)fs;
  }
  auto g = rows(dir + "/gripping.csv");
  gp::GripPing p(PING_TABLE, 0.2335f);
  double maxadd = 0, maxmu = 0;
  for (auto& r : g) {
    const float add = p.step((float)r[0], (float)r[1], (float)r[2], r[3] > 0.5, (float)r[4], (float)r[5]);
    maxadd = fmax(maxadd, fabs(add - r[6])); maxmu = fmax(maxmu, fabs(p.mu_est - r[7]));
  }
  const bool pg = maxadd < 1e-2 && maxmu < 2e-3; ok &= pg;
  printf("[gripping  ] %zu steps  max |torque diff| %.2e N.m  max |mu diff| %.2e  pings %u  %s\n", g.size(), maxadd, maxmu, p.pings, pg ? "PASS" : "FAIL");
  printf("%s\n", ok ? "ALL CHECKS PASSED: on-device C++ reproduces the Python reference." : "SOME CHECKS FAILED");
  return ok ? 0 : 1;
}

// PC cross-check of the C++ core against the Python reference (same recorded sensor streams).
// Build: cl /O2 /EHsc /std:c++17 replay_cpp.cpp   Run: replay_cpp ..\..\results\rust_check
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include "../firmware_esp32/TorqueTalk/passport.h"

static std::vector<std::vector<double>> rows(const std::string& path) {
  std::vector<std::vector<double>> out; std::ifstream in(path); std::string line; std::getline(in, line);
  while (std::getline(in, line)) { std::vector<double> r; std::stringstream ss(line); std::string c; while (std::getline(ss, c, ',')) r.push_back(atof(c.c_str())); out.push_back(r); }
  return out;
}

int main(int argc, char** argv) {
  std::string dir = argc > 1 ? argv[1] : "../../results/rust_check";
  bool ok = true;
  printf("TorqueTalk C++ core (ESP32 build) - state %zu bytes\n", sizeof(tt::TorqueTalk));
  // 1. fast loop
  auto fast = rows(dir + "/fast_loop.csv");
  tt::TorqueTalk fw(PASSPORT); double maxe = 0; int flagmis = 0;
  for (auto& r : fast) { double s = fw.fastStep(r[0], r[1], r[2], r[3], r[4]); maxe = fmax(maxe, fabs(s - r[5])); if (fabs((fw.low_grip ? 1 : 0) - r[6]) > 0.5) flagmis++; }
  bool p1 = maxe < 2e-3 && flagmis <= 2; ok &= p1;
  printf("[fast loop ] %zu steps  max |scale diff| %.2e  flag mismatches %d  %s\n", fast.size(), maxe, flagmis, p1 ? "PASS" : "FAIL");
  // 2. slow loop
  auto slow = rows(dir + "/slow_loop.csv"); auto rides = rows(dir + "/rides.csv");
  tt::TorqueTalk fw2(PASSPORT); size_t idx = 0; double wcx = 0, wd = 0; int nr = slow.empty() ? 0 : (int)slow.back()[0] + 1;
  for (int ride = 0; ride < nr; ride++) {
    fw2.startRide();
    while (idx < slow.size() && (int)slow[idx][0] == ride) { auto& r = slow[idx++]; fw2.slowStep(r[1], r[2], r[3], r[4]); }
    wcx = fmax(wcx, fabs((1.0 / fw2.a) / rides[ride][5] - 1.0)); wd = fmax(wd, fabs(fw2.d - rides[ride][6]));
    fw2.endRide(rides[ride][1]);
  }
  bool p2 = wcx < 5e-3 && wd < 2e-4; ok &= p2;
  printf("[slow loop ] %d rides, %zu samples  worst Cx diff %.3f%%  worst offset diff %.1e  %s\n", nr, idx, 100 * wcx, wd, p2 ? "PASS" : "FAIL");
  // 3. per-ride logic over the whole life
  tt::TorqueTalk fw3(PASSPORT); int stagemis = 0; double ww = 0; std::string ev;
  for (auto& r : rides) {
    if (r[3] < 0.5) continue;
    auto rep = fw3.endRideFromSummary(r[5], r[6], (uint32_t)r[7], r[8], r[1]);
    if (rep.new_stage) { char b[32]; snprintf(b, 32, "(%d, %d) ", rep.stage, (int)r[0] + 1); ev += b; }
    if (rep.stage != (int)r[4]) stagemis++;
    ww = fmax(ww, fabs(rep.wear_est - r[9]));
  }
  bool p3 = stagemis == 0 && ww < 0.01; ok &= p3;
  printf("[ride logic] %zu rides  stage events %s stage mismatches %d  worst wear diff %.2f%%  %s\n", rides.size(), ev.c_str(), stagemis, 100 * ww, p3 ? "PASS" : "FAIL");
  printf("%s\n", ok ? "ALL CHECKS PASSED: C++ (ESP32) core reproduces the Python reference." : "SOME CHECKS FAILED");
  return ok ? 0 : 1;
}

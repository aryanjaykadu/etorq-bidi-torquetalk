// TorqueTalk box — ESP32 (DevKitC / any ESP32-WROOM-32) firmware
// Runs the TorqueTalk core (torquetalk_core.h, cross-checked against the Python reference).
//
// MODE_HIL     : sensor values arrive over USB serial from the PC simulator (hardware-in-the-loop test).
// MODE_VEHICLE : real sensors on the scooter (see hardware/WIRING.md). Phone dashboard on Wi-Fi "TorqueTalk".
//
// Serial protocol (HIL, 921600 baud, one line per sample):
//   F,<applied_torque>,<w_rear>,<w_front>,<regen_request>,<dt>   -> replies  S,<scale>,<low_grip>
//   L,<motor_torque>,<w_rear>,<w_front>,<dt>                     -> no reply (50 Hz estimator)
//   R  (start ride)            E,<ambient_c>  (end ride)  -> replies  P,<valid>,<cx>,<stage>,<wear_est>,<pressure_alert>
//   Q  (query status)          -> replies  Q,<a>,<d>,<n_gated>,<stage>,<wear_est>,<pressure_alert>
//   X  (reset firmware state)  -> replies  X,ok
#include <Arduino.h>
#include <WiFi.h>
#include <WebServer.h>
#include "passport.h"

#define MODE_HIL 1
#define MODE_VEHICLE 2
#ifndef TT_MODE
#define TT_MODE MODE_HIL
#endif

// ----------------------------------------------------------------- pins (VEHICLE mode)
const int PIN_HALL_REAR = 34;    // one hub-motor hall line via 10k/20k divider (5 V -> 3.3 V)
const int PIN_HALL_FRONT = 35;   // US1881/A3144 hall switch facing magnets on the front disc
const int PIN_I_BATT = 32;       // ACS758-100B output via divider (bidirectional battery current)
const int PIN_V_BATT = 33;       // battery voltage divider (e.g. 72 V -> 3.0 V)
const int PIN_NTC = 39;          // 10k NTC ambient sensor (10k pull-up to 3.3 V)
const int PIN_REGEN_OUT = 25;    // regen-limit command to controller (PWM -> RC filter -> 0..3.3 V)
const int PIN_LED = 2;

// vehicle calibration (set for the scooter on test)
const float MOTOR_POLE_PAIRS = 23.0f;       // hub motor: rising edges of one hall line per rev
const float FRONT_MAGNETS = 6.0f;
const float DRIVE_EFFICIENCY = 0.85f;
const float I_ZERO_V = 1.65f, I_V_PER_A = 0.010f;   // ACS758-100B after divider (check on bench)
const float V_DIV = 0.0417f;                      // ADC volts per battery volt
const float SAMPLE_DT_FAST = 0.001f, SAMPLE_DT_SLOW = 0.02f;

tt::TorqueTalk fw(PASSPORT);
WebServer web(80);

volatile uint32_t rearLastUs = 0, rearPeriodUs = 0, frontLastUs = 0, frontPeriodUs = 0;
void IRAM_ATTR isrRear()  { uint32_t t = micros(); rearPeriodUs = t - rearLastUs;  rearLastUs = t; }
void IRAM_ATTR isrFront() { uint32_t t = micros(); frontPeriodUs = t - frontLastUs; frontLastUs = t; }

static float omegaFromPeriod(uint32_t periodUs, uint32_t lastUs, float pulsesPerRev) {
  if (periodUs == 0 || micros() - lastUs > 300000) return 0.0f;     // stopped
  return (2.0f * PI / pulsesPerRev) / (periodUs * 1e-6f);
}

static float readAmbientC() {
  const float v = analogReadMilliVolts(PIN_NTC) / 1000.0f;
  const float r = 10000.0f * v / fmaxf(3.3f - v, 0.01f);
  return 1.0f / (1.0f / 298.15f + logf(r / 10000.0f) / 3950.0f) - 273.15f;
}

static String statusJson() {
  char b[320];
  snprintf(b, sizeof(b),
           "{\"stage\":%u,\"wear\":%.3f,\"cx\":%.3f,\"pressure_alert\":%d,\"pressure_loss\":%.3f,"
           "\"low_grip\":%d,\"regen_scale\":%.3f,\"n\":%lu,\"odo_km\":%.3f,\"mismatch\":%d}",
           fw.stage, fw.wear_est, 1.0f / fw.a, fw.pressure_alert, fw.pressure_loss_est, fw.low_grip, fw.scale,
           (unsigned long)fw.n_gated, fw.odo / 1000.0f, fw.passport_mismatch);
  return String(b);
}

static const char PAGE[] PROGMEM = R"HTML(<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>TorqueTalk</title><style>body{margin:0;background:#0E1013;color:#F1F3F6;font:16px Segoe UI,Roboto,sans-serif;padding:16px}
h1{font:800 22px Arial;margin:0 0 4px}.y{color:#FFC20E}.c{color:#22C7E8}.m{color:#A3ACB8;font-size:13px}
.k{background:#171B21;border:1px solid #242A32;border-radius:12px;padding:14px;margin:10px 0}.v{font:800 30px Arial}</style></head>
<body><h1>E-TORQ <span class=y>BiDi</span> + <span class=c>TorqueTalk</span></h1><div class=m>live from the motor controller · no tyre sensors</div>
<div class=k><div class=m>WEAR STAGE</div><div class="v y" id=s>–</div><div class=m id=w></div></div>
<div class=k><div class=m>PRESSURE</div><div class="v" id=p>–</div></div>
<div class=k><div class=m>GRIP-AWARE REGEN</div><div class="v c" id=g>–</div></div>
<div class=m id=x></div><script>
async function t(){try{const d=await (await fetch('/status')).json();
s.textContent='Stage '+d.stage;w.textContent='~'+Math.round(d.wear*100)+' % worn · Cx/Fz '+d.cx.toFixed(2);
p.textContent=d.pressure_alert?'LOW (~'+Math.round(d.pressure_loss*100)+' %)':'OK';
g.textContent=d.low_grip?'LOW GRIP · regen '+Math.round(d.regen_scale*100)+' %':'Normal';
x.textContent=d.odo_km.toFixed(1)+' km on this tyre · '+d.n+' samples'+(d.mismatch?' · PASSPORT MISMATCH':'');}catch(e){}}
setInterval(t,500);t();</script></body></html>)HTML";

void setup() {
  Serial.begin(921600);
  pinMode(PIN_LED, OUTPUT);
  fw.startRide();
#if TT_MODE == MODE_VEHICLE
  pinMode(PIN_HALL_REAR, INPUT);
  pinMode(PIN_HALL_FRONT, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_HALL_REAR), isrRear, RISING);
  attachInterrupt(digitalPinToInterrupt(PIN_HALL_FRONT), isrFront, RISING);
  analogReadResolution(12);
  ledcAttach(PIN_REGEN_OUT, 20000, 10);           // 20 kHz PWM, 10-bit (Arduino-ESP32 core 3.x API)
  WiFi.softAP("TorqueTalk", "etorq-bidi");
  web.on("/", []() { web.send_P(200, "text/html", PAGE); });
  web.on("/status", []() { web.send(200, "application/json", statusJson()); });
  web.begin();
  Serial.println("TorqueTalk VEHICLE mode. Wi-Fi: TorqueTalk / etorq-bidi -> http://192.168.4.1");
#else
  Serial.println("TorqueTalk HIL mode ready");
#endif
}

#if TT_MODE == MODE_HIL
static char line[160];
static int len = 0;
static float field(char*& p) { float v = strtof(p, &p); if (*p == ',') p++; return v; }

void loop() {
  while (Serial.available()) {
    const char ch = Serial.read();
    if (ch != '\n') { if (len < (int)sizeof(line) - 1) line[len++] = ch; continue; }
    line[len] = 0; len = 0;
    char* p = line + 2;
    switch (line[0]) {
      case 'F': { float t = field(p), wr = field(p), wf = field(p), rq = field(p), dt = field(p);
                  const float s = fw.fastStep(t, wr, wf, rq, dt);
                  Serial.printf("S,%.6f,%d\n", s, fw.low_grip); digitalWrite(PIN_LED, fw.low_grip); break; }
      case 'L': { float t = field(p), wr = field(p), wf = field(p), dt = field(p); fw.slowStep(t, wr, wf, dt); break; }
      case 'R': fw.startRide(); break;
      case 'X': fw = tt::TorqueTalk(PASSPORT); fw.startRide(); Serial.println("X,ok"); break;   // factory reset
      case 'E': { const tt::RideReport r = fw.endRide(field(p));
                  Serial.printf("P,%d,%.5f,%u,%.4f,%d\n", r.valid, r.cx_comp, r.stage, r.wear_est, fw.pressure_alert); break; }
      case 'Q': Serial.printf("Q,%.7f,%.7f,%lu,%u,%.4f,%d\n", fw.a, fw.d, (unsigned long)fw.n_gated, fw.stage, fw.wear_est, fw.pressure_alert); break;
    }
  }
}
#else
// VEHICLE mode: 1 kHz fast loop, 50 Hz slow loop, ride = ignition-on to 3 min standstill
static uint32_t nextFastUs = 0, slowCount = 0, stillMs = 0;
static bool riding = true;

void loop() {
  web.handleClient();
  const uint32_t now = micros();
  if ((int32_t)(now - nextFastUs) < 0) return;
  nextFastUs = now + 1000;

  const float wr = omegaFromPeriod(rearPeriodUs, rearLastUs, MOTOR_POLE_PAIRS);
  const float wf = omegaFromPeriod(frontPeriodUs, frontLastUs, FRONT_MAGNETS);
  const float amps = (analogReadMilliVolts(PIN_I_BATT) / 1000.0f - I_ZERO_V) / I_V_PER_A;
  const float volts = analogReadMilliVolts(PIN_V_BATT) / 1000.0f / V_DIV;
  // wheel torque from electrical power (motoring: x efficiency, regen: / efficiency)
  const float pElec = volts * amps;
  const float torque = wr > 2.0f ? (pElec >= 0 ? pElec * DRIVE_EFFICIENCY : pElec / DRIVE_EFFICIENCY) / wr : 0.0f;
  const float regenRequest = torque < 0 ? torque : 0.0f;   // controller is regenerating

  const float scale = fw.fastStep(torque, wr, wf > 0.1f ? wf : 0.1f, regenRequest, SAMPLE_DT_FAST);
  ledcWrite(PIN_REGEN_OUT, (uint32_t)(scale * 1023));       // 3.3 V = full regen allowed
  digitalWrite(PIN_LED, fw.low_grip);

  if (++slowCount >= 20) {                                   // 50 Hz
    slowCount = 0;
    if (riding && wf > 0.1f) fw.slowStep(torque, wr, wf, SAMPLE_DT_SLOW);
    stillMs = (wf < 0.1f) ? stillMs + 20 : 0;
    if (riding && stillMs > 180000) {                        // 3 min stopped -> ride ends
      const tt::RideReport r = fw.endRide(readAmbientC());
      Serial.printf("ride end: valid %d cx %.3f stage %u wear %.3f\n", r.valid, r.cx_comp, r.stage, r.wear_est);
      riding = false;
    }
    if (!riding && wf > 1.0f) { fw.startRide(); riding = true; }
  }
}
#endif

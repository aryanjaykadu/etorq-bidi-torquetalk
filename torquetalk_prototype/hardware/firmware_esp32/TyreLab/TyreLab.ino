// TyreLab — desktop tyre rig firmware (ESP32 + SimpleFOC)
// A BLDC-driven test wheel with a cast TreadCode tread rolls on a motor-driven drum ("road").
// On-device: FOC current control · TreadCode decoding (ADXL345 @ 3.2 kHz) · GripPing · Grip-Aware Regen
// Phone dashboard: Wi-Fi "TyreLab" / etorq-bidi -> http://192.168.4.1
//
// Serial commands (115200):  s<m/s> drum speed · g GripPing on/off · r regen test · x reset TreadCode
//                            c calibration ping report on/off · ? status
#include <Arduino.h>
#include <SPI.h>
#include <Wire.h>
#include <WiFi.h>
#include <WebServer.h>
#include <SimpleFOC.h>
#include "treadcode.h"
#include "codebook.h"
#include "gripping.h"
#include "pingtable_rig.h"

// ------------------------------------------------------------------ rig geometry / calibration
const float WHEEL_R = 0.050f;          // test wheel rolling radius (m)
const float DRUM_R = 0.060f;           // drum radius (m)
const float FZ_RIG = 30.0f;            // normal load from the dead weight on the swing arm (N)
const float KT = 0.40f;                // test-wheel motor torque constant (N.m/A) — GBM5208-class gimbal motor
const float I_MAX = 1.5f;              // current limit (A)
const int POLE_PAIRS = 11;
const float DRUM_COUNTS_PER_REV = 4 * 11 * 30.0f;   // JGB37-520 encoder (11 PPR, quadrature, 30:1)

// ------------------------------------------------------------------ pins
// SimpleFOCShield v2 on ESP32: PWM A/B/C, enable, inline current sense on two phases
const int PIN_PWM_A = 25, PIN_PWM_B = 26, PIN_PWM_C = 27, PIN_EN = 14, PIN_IA = 36, PIN_IB = 39;
const int PIN_SDA = 21, PIN_SCL = 22;                                  // AS5600 (I2C)
const int PIN_ADXL_CS = 5, PIN_SCK = 18, PIN_MISO = 19, PIN_MOSI = 23;    // ADXL345 (SPI)
const int PIN_DRUM_PWM_F = 32, PIN_DRUM_PWM_R = 33, PIN_DRUM_ENC_A = 34, PIN_DRUM_ENC_B = 35;  // BTS7960 + encoder
const int PIN_LED = 2;

BLDCMotor motor(POLE_PAIRS);
BLDCDriver3PWM driver(PIN_PWM_A, PIN_PWM_B, PIN_PWM_C, PIN_EN);
MagneticSensorI2C sensor(AS5600_I2C);
InlineCurrentSense cs(0.01f, 50.0f, PIN_IA, PIN_IB);
WebServer web(80);

tc::Decoder treadcode(TREADCODE_BOOK, TREADCODE_N, 3200.0f);
// GripPing scaled to the rig: "mass" chosen so m*g*share = FZ_RIG
gp::GripPing ping(PING_TABLE_RIG, WHEEL_R, FZ_RIG / (gp::G * 0.62f), 0.62f, 0.8f);   // probe above 0.8 m/s drum speed
const float RIG_A_HAT = 1.0f / 14.0f;   // fixed normaliser; the rig ping table is calibrated with the same value

volatile int32_t drumCount = 0;
void IRAM_ATTR drumIsr() { drumCount += (digitalRead(PIN_DRUM_ENC_B) == digitalRead(PIN_DRUM_ENC_A)) ? 1 : -1; }

// ------------------------------------------------------------------ state
float drumTarget = 2.0f, drumSpeed = 0, wheelSpeed = 0, slip = 0, torqueCmd = 0, regenScale = 1;
bool grippingOn = true, regenTest = false, calReport = false;
uint32_t regenStartMs = 0;
tc::Result lastCode;
float slipBias = 0;

// ------------------------------------------------------------------ ADXL345 (raw SPI, FIFO stream @ 3200 Hz)
static void adxlWrite(uint8_t reg, uint8_t v) { digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(reg & 0x3F); SPI.transfer(v); digitalWrite(PIN_ADXL_CS, HIGH); }
static uint8_t adxlRead(uint8_t reg) { digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(0x80 | reg); uint8_t v = SPI.transfer(0); digitalWrite(PIN_ADXL_CS, HIGH); return v; }
static float adxlZ() {  // one FIFO entry -> Z acceleration (g)
  digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(0xC0 | 0x32);
  uint8_t b[6]; for (int i = 0; i < 6; i++) b[i] = SPI.transfer(0);
  digitalWrite(PIN_ADXL_CS, HIGH);
  return (int16_t)(b[4] | (b[5] << 8)) * 0.0039f;
}
static void adxlInit() {
  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_ADXL_CS);
  SPI.beginTransaction(SPISettings(5000000, MSBFIRST, SPI_MODE3));
  pinMode(PIN_ADXL_CS, OUTPUT); digitalWrite(PIN_ADXL_CS, HIGH);
  adxlWrite(0x31, 0x0B);   // DATA_FORMAT: full resolution, +-16 g
  adxlWrite(0x2C, 0x0F);   // BW_RATE: 3200 Hz
  adxlWrite(0x38, 0x80);   // FIFO_CTL: stream mode
  adxlWrite(0x2D, 0x08);   // POWER_CTL: measure
}

// TreadCode task (core 0): drain the FIFO, give each sample an interpolated wheel angle
static volatile float wheelAngleShared = 0;
void treadTask(void*) {
  float prevAngle = wheelAngleShared;
  uint32_t lastDecode = millis();
  for (;;) {
    const int n = adxlRead(0x39) & 0x3F;
    const float angNow = wheelAngleShared;
    for (int i = 0; i < n; i++) {
      const float a = adxlZ();
      const float th = prevAngle + (angNow - prevAngle) * (i + 1) / n;
      treadcode.push(a, th);
    }
    prevAngle = angNow;
    if (millis() - lastDecode > 2000) { const tc::Result r = treadcode.decode(); if (r.revs > 5) lastCode = r; lastDecode = millis(); }
    vTaskDelay(pdMS_TO_TICKS(4));
  }
}

// ------------------------------------------------------------------ drum (road) speed loop
static void drumControl(float dt) {
  static int32_t lastCount = 0; static float integ = 0;
  const int32_t c = drumCount; const float rev = (c - lastCount) / DRUM_COUNTS_PER_REV; lastCount = c;
  drumSpeed += 0.2f * (rev * TWO_PI * DRUM_R / dt - drumSpeed);           // filtered surface speed
  const float e = drumTarget - drumSpeed; integ = constrain(integ + e * dt, -2.f, 2.f);
  const float u = constrain(0.25f * drumTarget + 0.3f * e + 0.4f * integ, 0.f, 1.f);
  ledcWrite(PIN_DRUM_PWM_F, (uint32_t)(u * 1023)); ledcWrite(PIN_DRUM_PWM_R, 0);
}

static String statusJson() {
  char b[400];
  snprintf(b, sizeof(b),
           "{\"tyre_id\":%d,\"wear_stage\":%d,\"accepted\":%d,\"margin\":%.3f,\"revs\":%.0f,\"mu_est\":%.2f,\"pings\":%u,"
           "\"slip\":%.4f,\"drum\":%.2f,\"wheel\":%.2f,\"torque\":%.3f,\"regen_scale\":%.2f,\"gripping\":%d,\"regen_test\":%d}",
           lastCode.id, lastCode.wear_stage, lastCode.accepted, lastCode.margin, lastCode.revs, ping.mu_est,
           (unsigned)ping.pings, slip, drumSpeed, wheelSpeed, torqueCmd, regenScale, grippingOn, regenTest);
  return String(b);
}

static const char PAGE[] PROGMEM = R"HTML(<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>TyreLab</title><style>body{margin:0;background:#0E1013;color:#F1F3F6;font:16px Segoe UI,Roboto,sans-serif;padding:16px}
h1{font:800 22px Arial;margin:0}.y{color:#FFC20E}.c{color:#22C7E8}.m{color:#A3ACB8;font-size:13px}
.k{background:#171B21;border:1px solid #242A32;border-radius:12px;padding:14px;margin:10px 0}.v{font:800 28px Arial}</style></head><body>
<h1>Tyre<span class=y>Lab</span> · <span class=c>the motor listens</span></h1><div class=m>TreadCode · GripPing · Grip-Aware Regen — all on this ESP32</div>
<div class=k><div class=m>TREADCODE: WHICH TYRE IS THIS?</div><div class="v y" id=t>reading…</div><div class=m id=t2></div></div>
<div class=k><div class=m>GRIPPING: ROAD GRIP</div><div class="v c" id=g>–</div><div class=m id=g2></div></div>
<div class=k><div class=m>ROLLING</div><div class=v id=s>–</div></div><script>
async function u(){try{const d=await(await fetch('/status')).json();
t.textContent=d.accepted?('Tyre #'+d.tyre_id+' · '+(d.wear_stage?'≥50 % worn':'new tread')):'reading… ('+Math.round(d.revs)+' rev)';
t2.textContent='match margin '+d.margin.toFixed(3)+(d.accepted?' · genuine E-TORQ':'');
g.textContent='μ ≈ '+d.mu_est.toFixed(2);g2.textContent=d.pings+' pings · GripPing '+(d.gripping?'on':'off')+(d.regen_test?' · REGEN TEST, scale '+Math.round(d.regen_scale*100)+' %':'');
s.textContent=d.drum.toFixed(2)+' m/s · slip '+(d.slip*100).toFixed(1)+' %';}catch(e){}}setInterval(u,400);u();</script></body></html>)HTML";

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT);
  Wire.begin(PIN_SDA, PIN_SCL, 400000);
  sensor.init(&Wire);
  motor.linkSensor(&sensor);
  driver.voltage_power_supply = 12; driver.init();
  motor.linkDriver(&driver);
  cs.linkDriver(&driver);
  motor.torque_controller = TorqueControlType::foc_current;
  motor.controller = MotionControlType::torque;
  motor.current_limit = I_MAX;
  motor.init(); cs.init(); motor.linkCurrentSense(&cs);
  motor.initFOC();
  pinMode(PIN_DRUM_ENC_A, INPUT); pinMode(PIN_DRUM_ENC_B, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_DRUM_ENC_A), drumIsr, CHANGE);
  ledcAttach(PIN_DRUM_PWM_F, 20000, 10); ledcAttach(PIN_DRUM_PWM_R, 20000, 10);
  adxlInit();
  xTaskCreatePinnedToCore(treadTask, "treadcode", 8192, nullptr, 1, nullptr, 0);
  WiFi.softAP("TyreLab", "etorq-bidi");
  web.on("/", []() { web.send_P(200, "text/html", PAGE); });
  web.on("/status", []() { web.send(200, "application/json", statusJson()); });
  web.begin();
  Serial.println("TyreLab ready: s<m/s> g r x c ?   |  Wi-Fi TyreLab -> http://192.168.4.1");
}

void loop() {
  motor.loopFOC();                                  // FOC current loop, as fast as possible
  static uint32_t next = micros();
  if ((int32_t)(micros() - next) < 0) { motor.move(torqueCmd / KT); return; }
  next += 1000;                                     // ---- 1 kHz supervisory loop
  const float dt = 0.001f;
  wheelAngleShared = sensor.getAngle();   // cumulative wheel angle (rad) for TreadCode
  wheelSpeed = sensor.getVelocity() * WHEEL_R;
  drumControl(dt);
  slip = (drumSpeed > 0.2f) ? wheelSpeed / drumSpeed - 1.0f - slipBias : 0.0f;
  // base command: free rolling (0), or a braking "regen" ramp during the regen test
  float base = 0, request = 0;
  if (regenTest) {
    const float tt = (millis() - regenStartMs) / 1000.0f;
    request = -0.25f * FZ_RIG * WHEEL_R * fminf(tt / 0.15f, 1.0f);   // 0.25·Fz braking force, ramped in 150 ms
    base = request;
    if (tt > 3.0f) regenTest = false;
  }
  const float add = grippingOn ? ping.step(slip, RIG_A_HAT, base, request < 0, drumSpeed, dt) : 0.0f;
  if (request < 0) {
    if (millis() - regenStartMs < 2) regenScale = grippingOn ? ping.regenPreset(-0.25f * FZ_RIG * WHEEL_R) : 1.0f;
    // simple reactive guard on the rig: back off when slip runs past 8 %
    if (fabsf(slip) > 0.08f) regenScale = fmaxf(0.05f, regenScale - 4.0f * dt);
  } else {
    regenScale = 1.0f;
  }
  torqueCmd = (request < 0 ? request * regenScale : base) + add;
  digitalWrite(PIN_LED, ping.mu_est < 0.4f);
  if (calReport && ping.mu_age == 0.0f) Serial.printf("ping R=%.4f v=%.2f\n", ping.last_R, drumSpeed);

  web.handleClient();
  while (Serial.available()) {
    const char c = Serial.read();
    if (c == 's') drumTarget = Serial.parseFloat();
    if (c == 'g') grippingOn = !grippingOn;
    if (c == 'r') { regenTest = true; regenStartMs = millis(); }
    if (c == 'x') treadcode.reset();
    if (c == 'c') calReport = !calReport;
    if (c == '?') Serial.println(statusJson());
  }
}

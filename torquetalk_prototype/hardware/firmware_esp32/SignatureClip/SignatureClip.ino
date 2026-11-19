// Signature Clip — a pocket reader for the tyre's molded barcode (Signature / TreadCode).
// Clips to the scooter's swing-arm. No connection to the scooter at all.
//
//   Seeed XIAO ESP32-S3 (FPU, dual core, BLE)  ·  ADXL345 accelerometer (SPI, 3200 Hz FIFO)
//   A3144 hall switch + one 6x3 mm magnet stuck on the rim  ->  one pulse per wheel revolution
//   400 mAh LiPo on the XIAO's charger pads  ·  3D-printed clip (cad: hardware/signature_clip/)
//
// Wheel angle: samples are buffered and, when the next rim pulse arrives, each one gets its angle by
// linear interpolation between the two pulses (validated: validate_clip.py). Then the same decoder as
// the scooter firmware (treadcode.h) runs on core 0 and the result goes out over BLE to the Equa app.
//
// BLE: service 0000e9a0-…; characteristic RESULT (notify, JSON), COMMAND (write: "reset").
#include <Arduino.h>
#include <SPI.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLE2902.h>
#include "treadcode.h"
#include "codebook.h"

// ------------------------------------------------------------------ pins (XIAO ESP32-S3)
const int PIN_SCK = 7, PIN_MISO = 8, PIN_MOSI = 9, PIN_ADXL_CS = 4;   // D8, D9, D10, D3
const int PIN_HALL = 2;                                                 // D1, A3144 open-collector -> pull-up
const int PIN_LED = 21;                                                 // user LED (active low)

#define SVC_UUID "0000e9a0-5eed-4e9a-8c1e-5163a7c0de01"
#define RES_UUID "0000e9a1-5eed-4e9a-8c1e-5163a7c0de01"
#define CMD_UUID "0000e9a2-5eed-4e9a-8c1e-5163a7c0de01"

constexpr float FS = 3200.0f;
constexpr float WHEEL_C = 2.0f * 3.14159265f * 0.2335f;   // 90/90-12 rolling circumference (m), for speed display
constexpr uint32_t STALE_US = 2000000;                      // no pulse for 2 s -> wheel stopped

tc::Decoder dec(TREADCODE_BOOK, TREADCODE_N, FS);

// ------------------------------------------------------------------ sample + pulse rings (core 1 -> core 0)
struct Sample { float a; uint32_t t; };
constexpr int S_RING = 8192;                  // 2.5 s of samples: > one revolution down to ~3 km/h
static Sample sRing[S_RING];
static volatile uint32_t sHead = 0;
constexpr int P_RING = 64;
static volatile uint32_t pRing[P_RING];
static volatile uint32_t pHead = 0;
void IRAM_ATTR hallIsr() {
  const uint32_t now = micros();
  if (pHead && now - pRing[(pHead - 1) % P_RING] < 40000) return;   // debounce: < 40 ms = > 65 km/h, ignore
  pRing[pHead % P_RING] = now; pHead++;
}

// ------------------------------------------------------------------ ADXL345 (same driver as the rig)
static void adxlWrite(uint8_t reg, uint8_t v) { digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(reg & 0x3F); SPI.transfer(v); digitalWrite(PIN_ADXL_CS, HIGH); }
static uint8_t adxlRead(uint8_t reg) { digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(0x80 | reg); uint8_t v = SPI.transfer(0); digitalWrite(PIN_ADXL_CS, HIGH); return v; }
static float adxlZ() {
  digitalWrite(PIN_ADXL_CS, LOW); SPI.transfer(0xC0 | 0x32);
  uint8_t b[6]; for (int i = 0; i < 6; i++) b[i] = SPI.transfer(0);
  digitalWrite(PIN_ADXL_CS, HIGH);
  return (int16_t)(b[4] | (b[5] << 8)) * 0.0039f;
}
static void adxlInit() {
  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_ADXL_CS);
  SPI.beginTransaction(SPISettings(5000000, MSBFIRST, SPI_MODE3));
  pinMode(PIN_ADXL_CS, OUTPUT); digitalWrite(PIN_ADXL_CS, HIGH);
  adxlWrite(0x31, 0x0B); adxlWrite(0x2C, 0x0F); adxlWrite(0x38, 0x80); adxlWrite(0x2D, 0x08);
}

// ------------------------------------------------------------------ BLE
BLECharacteristic* resChar = nullptr;
static volatile bool resetReq = false, connected = false;
class SrvCb : public BLEServerCallbacks {
  void onConnect(BLEServer*) override { connected = true; }
  void onDisconnect(BLEServer* s) override { connected = false; s->getAdvertising()->start(); }
};
class CmdCb : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) override { if (c->getValue() == "reset") resetReq = true; }
};

// ------------------------------------------------------------------ decode task (core 0)
// state: 0 idle (wheel stopped) · 1 reading · 2 locked (same accepted answer twice in a row)
static int state = 0;
void decodeTask(void*) {
  uint32_t sTail = 0, pTail = 0, lastDecode = 0, lastPulse = 0;
  int lockId = -1, lockWear = -1, agree = 0;
  float speed = 0;
  for (;;) {
    if (resetReq) { dec.reset(); state = 0; agree = 0; lockId = -1; resetReq = false; }
    // a new revolution closed: give every sample between the last two pulses its wheel angle
    while (pHead - pTail >= 2) {
      const uint32_t t0 = pRing[pTail % P_RING], t1 = pRing[(pTail + 1) % P_RING];
      const float rev = (float)pTail, span = (float)(t1 - t0);
      if (sHead - sTail > S_RING) sTail = sHead - S_RING;            // overrun guard (very slow wheel)
      while (sTail != sHead) {
        const Sample& s = sRing[sTail % S_RING];
        if ((int32_t)(s.t - t1) > 0) break;                          // belongs to the next revolution
        if ((int32_t)(s.t - t0) >= 0) dec.push(s.a, tc::TC_2PI * (rev + (s.t - t0) / span));
        sTail++;
      }
      speed = WHEEL_C / (span * 1e-6f) * 3.6f;
      lastPulse = t1; pTail++;
      if (state == 0) state = 1;
    }
    if (state && micros() - lastPulse > STALE_US && pHead - pTail < 2) { state = state == 2 ? 2 : 0; speed = 0; }
    if (millis() - lastDecode > 2000 && state == 1) {
      lastDecode = millis();
      const tc::Result r = dec.decode();
      if (r.revs < 5) continue;
      if (r.accepted && r.id == lockId && r.wear_stage == lockWear) agree++; else agree = r.accepted ? 1 : 0;
      if (r.accepted) { lockId = r.id; lockWear = r.wear_stage; }
      if (agree >= 2) state = 2;
      char js[200];
      snprintf(js, sizeof(js), "{\"state\":%d,\"id\":%d,\"wear\":%d,\"accepted\":%d,\"margin\":%.3f,\"wmargin\":%.3f,\"revs\":%.0f,\"kmh\":%.1f}",
               state, r.id, r.wear_stage, r.accepted, r.margin, r.wear_margin, r.revs, speed);
      Serial.println(js);
      if (resChar) { resChar->setValue(js); if (connected) resChar->notify(); }
    }
    digitalWrite(PIN_LED, state == 2 ? LOW : ((millis() / 250) & 1) && state == 1 ? LOW : HIGH);
    vTaskDelay(pdMS_TO_TICKS(5));
  }
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_LED, OUTPUT); digitalWrite(PIN_LED, HIGH);
  pinMode(PIN_HALL, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_HALL), hallIsr, FALLING);
  adxlInit();
  BLEDevice::init("Equa Signature Clip");
  BLEServer* srv = BLEDevice::createServer();
  srv->setCallbacks(new SrvCb());
  BLEService* svc = srv->createService(SVC_UUID);
  resChar = svc->createCharacteristic(RES_UUID, BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  resChar->addDescriptor(new BLE2902());
  resChar->setValue("{\"state\":0}");
  BLECharacteristic* cmd = svc->createCharacteristic(CMD_UUID, BLECharacteristic::PROPERTY_WRITE);
  cmd->setCallbacks(new CmdCb());
  svc->start();
  BLEAdvertising* adv = BLEDevice::getAdvertising();
  adv->addServiceUUID(SVC_UUID); adv->setScanResponse(true);
  BLEDevice::startAdvertising();
  xTaskCreatePinnedToCore(decodeTask, "signature", 16384, nullptr, 1, nullptr, 0);
  Serial.println("Equa Signature Clip ready (BLE: 'Equa Signature Clip')");
}

// core 1: drain the accelerometer FIFO; time-stamp each sample (FIFO entries are 1/3200 s apart)
void loop() {
  const int n = adxlRead(0x39) & 0x3F;
  if (n) {
    const uint32_t now = micros();
    for (int i = 0; i < n; i++) {
      const float a = adxlZ();
      sRing[sHead % S_RING] = {a, now - (uint32_t)((n - 1 - i) * (1e6f / FS))};
      sHead++;
    }
  }
  delayMicroseconds(1500);
}

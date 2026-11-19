# Signature Clip: build guide

A pocket reader for the tread's molded barcode. It clips to any scooter's swing-arm, needs no wiring into the scooter, and sends the result to the **Equa app** on a phone over Bluetooth. Total cost is about ₹1,500.

## What it does

1. An **ADXL345** on the swing-arm feels every groove edge hit the road (3200 samples/s).
2. A **hall switch** sees one small **magnet on the rim** once per revolution, which gives the wheel angle (linear in between pulses).
3. The **XIAO ESP32-S3** runs the same Signature decoder as the scooter firmware (`treadcode.h`, cross-checked against Python).
4. After two identical accepted reads it **locks** and notifies the app: tyre ID, wear stage (new / past 50 %), or "not a genuine Equa tread".

Validated in simulation (`validate_clip.py`): **100 %** correct ID + wear in 8 s at normal road noise, 60–90 % at double noise (it just keeps reading), **0 wrong reads accepted**.

## Bill of materials

| Part | Qty | Approx. ₹ |
|---|---|---|
| Seeed XIAO ESP32-S3 (FPU, dual core, BLE, LiPo charger) | 1 | 750 |
| ADXL345 breakout (GY-291) | 1 | 180 |
| A3144 hall switch | 1 | 15 |
| Neodymium magnet 6×3 mm + epoxy | 1 | 20 |
| LiPo 400 mAh (402535) | 1 | 250 |
| Slide switch, 10 kΩ resistor, 4-core cable 30 cm | 1 | 60 |
| PETG print (body, lid, hall boom) ~35 g | 1 | 60 |
| 4.8 mm cable ties ×2, 3M VHB pad | 1 | 40 |
| **Total** | | **~₹1,375** |

## Wiring

| XIAO pin | GPIO | Goes to |
|---|---|---|
| D8 | 7 | ADXL345 SCL (SPI SCK) |
| D9 | 8 | ADXL345 SDO (MISO) |
| D10 | 9 | ADXL345 SDA (MOSI) |
| D3 | 4 | ADXL345 CS |
| D1 | 2 | A3144 OUT (10 kΩ pull-up to 3V3) |
| 3V3 / GND | | ADXL345 VCC / GND, A3144 VCC / GND |
| BAT+ / BAT− pads | | LiPo through the slide switch |

## Print and assemble

1. `python build_clip.py` (CadQuery) → `out/clip_body.stl`, `clip_lid.stl`, `hall_boom.stl`, `signature_clip.step`. PETG, 0.2 mm, 4 walls, 30 % gyroid.
2. Screw the ADXL345 to the two bosses on the body floor (M2.5). **Rigid mounting matters**: the impacts must reach the sensor.
3. Glue the magnet to the inside of the rim with epoxy. Set the hall boom so the A3144 passes it at **4–6 mm**.
4. Strap the body to the swing-arm with two cable ties over the VHB pad, as close to the axle as possible.

## Flash and use

```bash
cd torquetalk_prototype/hardware
python make_passport_header.py                    # syncs treadcode.h + codebook.h
arduino-cli compile --fqbn esp32:esp32:XIAO_ESP32S3 firmware_esp32/SignatureClip
arduino-cli upload  --fqbn esp32:esp32:XIAO_ESP32S3 -p COMx firmware_esp32/SignatureClip
```

Open the **Equa app** (`torquetalk_prototype/app/index.html`, served over HTTPS or localhost) in Chrome on Android, tap **Connect Signature Clip**, and ride. The LED blinks while reading and stays on when locked. The serial monitor (115200) prints every decode as JSON.

## Limits (honest)

- Reading needs real riding (the tread must hit the road). On a stand nothing happens.
- Speed above ~65 km/h is ignored by the hall debounce, and below ~3 km/h the sample buffer is shorter than one revolution.
- Nothing here has been measured on a real tyre yet. The first real test is on **Equa Lab** with cast Signature wheels.

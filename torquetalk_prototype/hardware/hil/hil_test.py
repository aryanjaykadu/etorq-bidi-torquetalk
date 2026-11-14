"""Hardware-in-the-loop test: the PC simulates the scooter, the real ESP32 runs TorqueTalk.

  python hil_test.py COM5          # real board flashed in MODE_HIL (USB serial, 921600 baud)
  python hil_test.py --fake        # protocol self-test with a software stand-in for the board

Tests
  1. open-loop replay of the recorded 1 kHz Grip-Aware Regen inputs -> board output must match the reference
  2. closed loop: wet painted marking at 50 km/h with Sport regen; physics on the PC, decisions on the board
  3. 50 Hz estimator: 3 recorded rides streamed to the board -> per-ride Cx must match the reference
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from torquetalk.firmware import TorqueTalk                       # noqa: E402
from torquetalk.physics import BiDiTyre, Scooter, load_passport, simulate_wet_regen  # noqa: E402

CHECK = ROOT / "results" / "rust_check"


class FakeBoard:
    """Speaks the board's serial protocol using the Python reference (for testing this script)."""
    def __init__(self):
        self.fw = TorqueTalk(load_passport()); self.fw.start_ride(); self.out = []

    def write(self, data: bytes):
        for ln in data.decode().strip().splitlines():
            p = ln.split(","); c = p[0]; v = [float(x) for x in p[1:]]
            if c == "F":
                s = self.fw.fast_step(*v); self.out.append(f"S,{s:.6f},{int(self.fw.low_grip)}")
            elif c == "L":
                self.fw.slow_step(*v)
            elif c == "R":
                self.fw.start_ride()
            elif c == "E":
                r = self.fw.end_ride(v[0])
                self.out.append(f"P,{int(r['valid'])},{r.get('cx') or 0:.5f},{r['code']},{r.get('wear_est', 0):.4f},{int(self.fw.pressure_alert)}")
            elif c == "X":
                self.fw = TorqueTalk(load_passport()); self.fw.start_ride(); self.out.append("X,ok")
            elif c == "Q":
                self.out.append(f"Q,{self.fw.a:.7f},{self.fw.d:.7f},{self.fw.n_gated},{self.fw.code},{self.fw.wear_est:.4f},{int(self.fw.pressure_alert)}")

    def readline(self) -> bytes:
        return (self.out.pop(0) + "\n").encode() if self.out else b""

    def reset_input_buffer(self): self.out.clear()


class Board:
    def __init__(self, port):
        if port == "--fake":
            self.s = FakeBoard()
        else:
            import serial  # pyserial
            self.s = serial.Serial(port, 921600, timeout=2)
            time.sleep(2.0); self.s.reset_input_buffer()

    def send(self, line: str): self.s.write((line + "\n").encode())

    def ask(self, line: str, prefix: str) -> list[str]:
        self.send(line)
        for _ in range(50):
            r = self.s.readline().decode(errors="ignore").strip()
            if r.startswith(prefix):
                return r.split(",")[1:]
        raise TimeoutError(f"no {prefix} reply to {line}")


class BoardFirmwareProxy:
    """Looks like torquetalk.firmware.TorqueTalk to the physics simulator; decisions come from the board."""
    def __init__(self, board): self.b = board; self.low_grip = False

    def fast_step(self, applied, wr, wf, req, dt):
        s, lg = self.b.ask(f"F,{applied:.6f},{wr:.6f},{wf:.6f},{req:.6f},{dt}", "S")
        self.low_grip = lg == "1"
        return float(s)


def main(port):
    b = Board(port); ok = True
    # 1 -------------------------------------------------------------------------
    rows = list(csv.DictReader(open(CHECK / "fast_loop.csv")))
    b.ask("X", "X"); t0 = time.time(); worst = 0.0; mism = 0
    for r in rows:
        s, lg = b.ask(f"F,{r['applied']},{r['w_rear']},{r['w_front']},{r['request']},{r['dt']}", "S")
        worst = max(worst, abs(float(s) - float(r["scale"]))); mism += (lg != r["low_grip"])
    p = worst < 2e-3 and mism <= 2; ok &= p
    print(f"[1 open-loop regen ] {len(rows)} steps in {time.time() - t0:.1f}s  max diff {worst:.2e}  flag mismatches {mism}  {'PASS' if p else 'FAIL'}")
    # 2 -------------------------------------------------------------------------
    pp = load_passport(); tyre, sc = BiDiTyre(pp), Scooter()
    b2 = Board(port) if port == "--fake" else b
    b2.ask("X", "X")
    res = simulate_wet_regen(tyre, sc, lambda: BoardFirmwareProxy(b2), torquetalk_on=True, duration_s=3.0)
    locked = bool(((res["wheel_v"] < 0.2 * res["v"].clip(0.1)) & (res["v"] > 1.0)).any())
    p = not locked and res["first_flag_t"] is not None; ok &= p
    print(f"[2 closed-loop wet ] board flagged low grip at {res['first_flag_t']} s, peak slip {-100 * res['kappa'].min():.1f} %, wheel lock: {locked}  {'PASS' if p else 'FAIL'}")
    # 3 -------------------------------------------------------------------------
    b3 = Board(port) if port == "--fake" else b
    slow = list(csv.DictReader(open(CHECK / "slow_loop.csv")))
    rides = list(csv.DictReader(open(CHECK / "rides.csv")))
    worst = 0.0
    b3.ask("X", "X")
    for ride in range(3):
        b3.send("R")
        for r in slow:
            if int(r["ride"]) == ride:
                b3.send(f"L,{r['motor_torque']},{r['w_rear']},{r['w_front']},{r['dt']}")
        a = float(b3.ask("Q", "Q")[0])
        worst = max(worst, abs((1 / a) / float(rides[ride]["cx_raw"]) - 1))
        b3.ask(f"E,{rides[ride]['ambient_c']}", "P")
    p = worst < 5e-3; ok &= p
    print(f"[3 estimator       ] 3 rides streamed  worst per-ride Cx diff {100 * worst:.3f} %  {'PASS' if p else 'FAIL'}")
    print("HIL: ALL PASSED" if ok else "HIL: FAILURES")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "--fake"))

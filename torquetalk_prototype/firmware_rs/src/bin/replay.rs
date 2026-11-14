//! Cross-check harness (runs on the PC, uses std).
//! Feeds the exact sensor streams the Python reference saw into the no_std Rust firmware
//! and compares outputs.  Usage:  cargo run --release --bin replay -- <results/rust_check dir> <tyre_passport.json>
use std::fs;
use std::time::Instant;
use torquetalk_fw::{TorqueTalk, TyreFile, Vehicle, WearStep, STATE_BYTES};

fn num_after(json: &str, key: &str, from: usize) -> Option<(f32, usize)> {
    let pat = format!("\"{}\"", key);
    let i = json[from..].find(&pat)? + from + pat.len();
    let colon = json[i..].find(':')? + i + 1;
    let rest = &json[colon..];
    let start = rest.find(|c: char| c == '-' || c.is_ascii_digit())?;
    let end = rest[start..].find(|c: char| !(c == '-' || c == '.' || c == 'e' || c == 'E' || c == '+' || c.is_ascii_digit())).unwrap_or(rest.len() - start);
    Some((rest[start..start + end].parse().ok()?, colon + start + end))
}

fn load_passport(path: &str) -> TyreFile {
    let j = fs::read_to_string(path).expect("passport");
    let g = |k: &str| num_after(&j, k, 0).unwrap_or_else(|| panic!("missing {}", k)).0;
    let mut steps = [WearStep { wear: 1.0, step: 0.0 }; 4];
    let mut n = 0;
    let mut pos = j.find("wear_code_steps").unwrap();
    while let Some((w, p)) = num_after(&j, "wear", pos) {
        if n >= 4 || p > j.find("temperature_coefficient").unwrap() { break; }
        let (s, p2) = num_after(&j, "step", p).unwrap();
        steps[n] = WearStep { wear: w, step: s };
        n += 1;
        pos = p2;
    }
    let mut curve = [(0.0f32, 0.0f32); 16];
    let mut n_curve = 0;
    if let Some(i) = j.find("\"stiffness_curve\"") {
        let s = &j[i..];
        let open = s.find('[').unwrap();
        let (mut depth, mut close) = (0i32, open);
        for (k, ch) in s[open..].char_indices() {
            if ch == '[' { depth += 1; }
            if ch == ']' { depth -= 1; if depth == 0 { close = open + k; break; } }
        }
        let nums: Vec<f32> = s[open..close].split(|c: char| !(c == '-' || c == '.' || c == 'e' || c == 'E' || c.is_ascii_digit()))
            .filter(|t| !t.is_empty()).filter_map(|t| t.parse().ok()).collect();
        for p in nums.chunks(2).take(16) { if p.len() == 2 { curve[n_curve] = (p[0], p[1]); n_curve += 1; } }
    }
    TyreFile {
        curve, n_curve,
        rolling_radius_m: g("rolling_radius_m"), tread_depth_mm: g("tread_depth_mm"),
        slip_stiffness_norm_new: g("slip_stiffness_norm_new"), gradual_stiffening_per_life: g("gradual_stiffening_per_life"),
        steps, n_steps: n, temp_coeff_per_c: g("temperature_coefficient_per_degC"), ref_temp_c: g("reference_temperature_degC"),
        radius_loss_per_unit_pressure_loss: g("radius_loss_per_unit_pressure_loss"),
        slip_excess_ratio_alarm: g("slip_excess_ratio_alarm"), absolute_slip_alarm: g("absolute_slip_alarm"),
        min_force_ratio_for_check: g("min_force_ratio_for_check"), target_slip: g("target_slip"),
        initial_cut_scale: g("initial_cut_scale"), release_rate_per_s: g("release_rate_per_s"), hold_time_s: g("hold_time_s"),
    }
}

fn rows(path: &str) -> Vec<Vec<f64>> {
    fs::read_to_string(path).expect(path).lines().skip(1)
        .map(|l| l.split(',').map(|x| x.trim().parse::<f64>().unwrap_or(0.0)).collect()).collect()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let dir = args.get(1).map(String::as_str).unwrap_or("../results/rust_check");
    let pp = args.get(2).map(String::as_str).unwrap_or("../tyre_passport.json");
    let tf = load_passport(pp);
    println!("TorqueTalk firmware (no_std core) — state size {} bytes, {} wear codes in passport", STATE_BYTES, tf.n_steps);
    let mut ok = true;

    // ---- 1. fast loop (1 kHz Grip-Aware Regen), open-loop replay ----
    let fast = rows(&format!("{}/fast_loop.csv", dir));
    let mut fw = TorqueTalk::new(tf, Vehicle::default());
    let (mut max_err, mut flag_mismatch) = (0.0f64, 0usize);
    let t0 = Instant::now();
    for r in &fast {
        let s = fw.fast_step(r[0] as f32, r[1] as f32, r[2] as f32, r[3] as f32, r[4] as f32) as f64;
        max_err = max_err.max((s - r[5]).abs());
        if (fw.low_grip as i32 as f64 - r[6]).abs() > 0.5 { flag_mismatch += 1; }
    }
    let us = t0.elapsed().as_secs_f64() * 1e6 / fast.len() as f64;
    let pass1 = max_err < 2e-3 && flag_mismatch <= 2;
    ok &= pass1;
    println!("[fast loop ] {} steps  max |scale diff| {:.2e}  low-grip flag mismatches {}  ({:.3} us/step on this PC)  {}",
             fast.len(), max_err, flag_mismatch, us, if pass1 { "PASS" } else { "FAIL" });

    // ---- 2. slow loop (50 Hz estimator) on the first rides of the tyre-life run ----
    let slow = rows(&format!("{}/slow_loop.csv", dir));
    let rides = rows(&format!("{}/rides.csv", dir));
    let mut fw = TorqueTalk::new(tf, Vehicle::default());
    let mut idx = 0usize;
    let mut worst_cx = 0.0f64;
    let mut worst_d = 0.0f64;
    let n_rides = slow.last().map(|r| r[0] as usize + 1).unwrap_or(0);
    for ride in 0..n_rides {
        fw.start_ride();
        while idx < slow.len() && slow[idx][0] as usize == ride {
            let r = &slow[idx];
            fw.slow_step(r[1] as f32, r[2] as f32, r[3] as f32, r[4] as f32);
            idx += 1;
        }
        let py = &rides[ride];
        worst_cx = worst_cx.max(((1.0 / fw.a) as f64 / py[5] - 1.0).abs());
        worst_d = worst_d.max((fw.d as f64 - py[6]).abs());
        fw.end_ride(py[1] as f32);
    }
    let pass2 = worst_cx < 5e-3 && worst_d < 2e-4;
    ok &= pass2;
    println!("[slow loop ] {} rides, {} samples  worst per-ride Cx diff {:.3}%  worst radius-offset diff {:.1e}  {}",
             n_rides, idx, 100.0 * worst_cx, worst_d, if pass2 { "PASS" } else { "FAIL" });

    // ---- 3. per-ride logic over the whole 500-ride life (wear code + wear %) ----
    let mut fw = TorqueTalk::new(tf, Vehicle::default());
    let (mut code_mismatch, mut wear_worst) = (0usize, 0.0f64);
    let mut events = Vec::new();
    for r in &rides {
        if r[3] < 0.5 { continue; }
        let rep = fw.end_ride_from_summary(r[5] as f32, r[6] as f32, r[7] as u32, r[8] as f32, r[1] as f32);
        if rep.new_code_event { events.push((rep.code, r[0] as usize + 1)); }
        if rep.code as f64 != r[4] { code_mismatch += 1; }
        wear_worst = wear_worst.max((rep.wear_est as f64 - r[9]).abs());
    }
    let pass3 = code_mismatch == 0 && wear_worst < 0.01;
    ok &= pass3;
    println!("[ride logic] {} rides  code events {:?} (code, ride#)  code mismatches {}  worst wear-% diff {:.2}  {}",
             rides.len(), events, code_mismatch, 100.0 * wear_worst, if pass3 { "PASS" } else { "FAIL" });

    println!("{}", if ok { "ALL CHECKS PASSED: Rust no_std firmware reproduces the Python reference." } else { "SOME CHECKS FAILED" });
    std::process::exit(if ok { 0 } else { 1 });
}

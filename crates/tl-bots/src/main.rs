//! `tl-bots [--players 4] [--deliveries 100] [--delay 150] [--jitter 30] [--loss 3] [--cut-every 60] [--seed 1]`
//!
//! Delay is milliseconds each way, loss is per cent each way, cut-every is seconds.

use tl_bots::run::{run, Scenario};

fn main() -> Result<(), String> {
    let mut s = Scenario::default();
    let mut args = std::env::args().skip(1);
    while let Some(name) = args.next() {
        let v: f64 = args.next().and_then(|v| v.parse().ok()).ok_or(format!("{name} needs a number"))?;
        match name.as_str() {
            "--players" => s.players = v as usize,
            "--deliveries" => s.deliveries_each = v as u64,
            "--delay" => s.line.delay_ms = v,
            "--jitter" => s.line.jitter_ms = v,
            "--loss" => s.line.loss = v / 100.0,
            "--cut-every" => s.cut_every_s = v,
            "--seed" => s.seed = v as u64,
            _ => return Err(format!("unknown option {name}")),
        }
    }
    println!("Against the stand-in server, not the real one. {s:?}");
    let r = run(&s);
    println!("{} deliveries in {:.0} s of game time, {} cuts, {} refusals", r.deliveries, r.seconds, r.cuts, r.refusals);
    if r.faults.is_empty() {
        return Ok(());
    }
    r.faults.iter().for_each(|f| println!("FAULT {f}"));
    std::process::exit(1)
}

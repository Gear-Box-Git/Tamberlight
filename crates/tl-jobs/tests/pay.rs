//! Every job on offer pays fairly for the time it takes. Times are estimates for a person, made from
//! the steps of a job, and money is net of what the player must spend. Run with `--nocapture` to see
//! the whole table.
mod common;
use common::content;
use tl_jobs::*;
use tl_market::{refine, Condition, Market, MarketSpec};

/// What an automated player that walks straight there took, in seconds, flights between the ports left
/// out. People take about twice as long. Time these again when a job's steps change.
const MEASURED: [(&str, f64); 18] = [
    ("courier_letters_down", 210.0),
    ("racing_round_the_ring", 109.0),
    ("racing_down_the_canyon", 130.0),
    ("racing_up_and_over", 164.0),
    ("investigation_the_missing_lamps", 127.0),
    ("investigation_who_cut_the_cable", 160.0),
    ("medical_too_much_sun", 198.0),
    ("medical_fall_on_pad_four", 213.0),
    ("repair_four_leaks", 123.0),
    ("repair_sparks_in_the_street", 54.0),
    ("repair_the_far_pad", 129.0),
    ("mining_first_glow", 315.0),
    ("mining_clean_breaks", 122.0),
    ("mining_rock_to_glass", 377.0),
    ("salvage_old_power_carts", 406.0),
    ("surveying_dark_lamps", 66.0),
    ("fuel_skimming_thin_and_clean", 182.0),
    ("fuel_skimming_a_breath_for_the_ring", 129.0),
];

// Minutes a person takes.

/// Taking the job and walking to where it starts.
const START: f64 = 1.0;
/// From one port to the other, door to door: take off, long burn, descent and landing. A Tern flown by
/// `tests/trip.rs` burns for under 4 minutes and comes down in about 6.
const FLIGHT: f64 = 10.0;
/// From one outpost or port to the next on the way, mostly on the same moon.
const HOP: f64 = 8.0;
/// Lifting off for work that stays by its own port.
const TAKE_OFF: f64 = 1.5;
/// Carrying one crate aboard, or off again.
const CARRY: f64 = 0.75;
/// Walking a load from the ship to whoever wants it.
const HAND_OVER: f64 = 1.5;
/// On a flight to the other port: getting to the pilot's seat, and out of it at the other end.
const BOARDING: f64 = 2.0;
/// Dock hands loading or unloading, or one visit to a shop.
const COUNTER: f64 = 1.0;

/// One `Do` step of `n`.
fn deed(verb: Verb, target: &str, n: u32) -> f64 {
    let each = f64::from(n);
    match verb {
        Verb::Scan => 0.4 * each,
        Verb::Sample if target == "lampstone" => 0.5 * each,
        Verb::Sample => 0.8 * each,
        // Questioning somebody, or walking samples over to a bench.
        Verb::Compare => 0.8 * each,
        Verb::Accuse => 0.5,
        // Warm it until it glows, then the drill.
        Verb::Crack => 1.4 * each,
        Verb::Fix => 0.8 * each,
        Verb::Test => 0.6 * each,
        Verb::Isolate => 2.0 * each,
        Verb::Cut => 1.2 * each,
        Verb::Treat => 1.2 * each,
        Verb::Board => 0.7 * each,
        Verb::Drop => 2.0 + 0.3 * each,
        // Done as the crate is set down.
        Verb::Stow => 0.1 * each,
        // Race gates, and gates flown low in the canyon.
        Verb::Pass => 0.25 * each,
        Verb::SlipPast => 0.2 * each,
        // Climbing to the layer and holding still at its markers, by the kilogram.
        Verb::Scoop => 1.0 + 0.005 * each,
        // Standing in the hangar while it runs across by itself.
        Verb::Pump => 0.5,
        // Flying up to something, or running to somebody.
        Verb::Reach => 1.5,
        Verb::Find => 1.0,
        Verb::Disable => 2.5,
        Verb::Repel => 1.5 * each,
        // The hold alongside, and the freighter's own crossing of 12 km or more.
        Verb::Take => 1.0,
        Verb::Arrive => 5.0,
        Verb::Guard => each,
        Verb::Buy | Verb::Sell => COUNTER,
        // Moving the crates to the furnace.
        Verb::Refine => 3.0,
        Verb::Talk | Verb::Report => 0.8 * each,
        Verb::Place | Verb::Fit | Verb::Warm => 1.0 * each,
        Verb::Secure | Verb::Hide | Verb::Feed => 0.6 * each,
        Verb::Heat | Verb::Breach => 1.0 * each,
        Verb::Seat => 0.3 * each,
        // Seconds held steady, and getting there.
        Verb::Hold => 0.5 + each / 60.0,
        Verb::Finish => 0.2,
        _ => panic!("no time for {verb:?}: add it to this table"),
    }
}

/// Credits for the fuel of one flight between the ports. A whole tank costs 200.
const FUEL_FLIGHT: i64 = 150;
const FUEL_LOCAL: i64 = 40;
/// Holding a ship still on its lift engines is thirsty.
const FUEL_SCOOP: i64 = 100;
/// Kilograms of lampstone from one seam.
const SEAM_KG: i64 = 150;
/// Trade tax in a calm area, hundredths of a percent.
const TAX: i64 = 200;

#[derive(Default)]
struct Sum {
    minutes: f64,
    measured: bool,
    pay: i64,
    income: i64,
    goods: i64,
    furnace: i64,
    fuel: i64,
}

impl Sum {
    fn net(&self) -> i64 {
        self.pay + self.income - self.goods - self.furnace - self.fuel
    }
    fn rate(&self) -> f64 {
        self.net() as f64 / self.minutes
    }
}

fn estimate(c: &Content, key: &str, d: &JobDef) -> Sum {
    let market = Market::new(MarketSpec::standard());
    let port = |site: &str| {
        let station = c.sites[site].station.as_str();
        // The shop at an outpost has what its town has.
        let row = include_str!("../../../data/market/outposts.ron").lines().find(|l| l.contains(&format!("(outpost: \"{station}\"")));
        match row.and_then(|l| l.split('"').nth(3)) {
            Some(town) => town,
            None if station == "corrin" => "corrin_ring",
            None => "vantry",
        }
    };
    // A job that starts and ends at different ports is one flight. The next job can fly back.
    let across = c.sites[&d.from].station != c.sites[&d.to].station;
    // A typical run is good but not the best.
    let percent = d.score.as_ref().map_or(100, |s| i64::from(s.tiers.get(1).unwrap_or(&s.tiers[0]).1));
    let mut s = Sum { minutes: START, pay: d.pay * percent / 100, ..Sum::default() };
    let sale = |place: &str, good: &str, kg: i64| market.quote_sell(place, good, kg, Condition::Clean, TAX).unwrap().net;
    let by_hand = d.crates > 0 && c.goods[&d.good].by_hand;
    let cargo = if by_hand { CARRY * f64::from(d.crates) } else { COUNTER };
    let (mut sells, mut melts, mut seams, mut flies, mut scoops) = (false, false, 0, false, false);
    let mut ore = "lampstone";
    for step in &d.steps {
        match &step.goal {
            Goal::Load => s.minutes += cargo,
            // The walk from the ship to whoever wants them.
            Goal::Deliver => s.minutes += cargo + HAND_OVER,
            Goal::Leave(_) => flies = true,
            Goal::Do(verb, target, n) => {
                s.minutes += deed(*verb, target, *n);
                match verb {
                    Verb::Buy => s.goods += market.quote_buy(port(&d.from), target, i64::from(*n)).unwrap().net,
                    Verb::Sell => {
                        sells = true;
                        s.income += sale(port(&d.to), target, i64::from(*n));
                    }
                    Verb::Refine => {
                        melts = true;
                        let methods = refine::methods_at(port(&d.from), target);
                        let melt = methods.iter().find(|m| m.key == "steady_melt").unwrap();
                        s.furnace += melt.fee(i64::from(*n));
                        // 12 kg of glass in a tonne of stone, less the method's losses.
                        s.income += sale(port(&d.from), "lampglass", i64::from(*n) * 12 * melt.recovery / 1_000_000);
                    }
                    Verb::Crack => {
                        seams += i64::from(*n);
                        ore = target;
                    }
                    Verb::Scoop => scoops = true,
                    _ => {}
                }
            }
            _ => {}
        }
    }
    // What was dug and not asked for is the player's to sell.
    if seams > 0 && !sells && !melts {
        let quote = |site: &str| market.quote_sell(port(site), ore, seams * SEAM_KG, Condition::Clean, TAX).ok();
        s.income += quote(&d.from).or_else(|| quote(&d.to)).map_or(0, |q| q.net);
    }
    if across {
        s.minutes += BOARDING;
        s.fuel = FUEL_FLIGHT + if scoops { FUEL_SCOOP } else { 0 };
    } else if flies {
        s.minutes += TAKE_OFF;
        s.fuel = if scoops { FUEL_SCOOP } else { FUEL_LOCAL };
    }
    // A job somebody has timed uses that instead of the table: twice what the automated player took.
    if let Some((_, seconds)) = MEASURED.iter().find(|m| m.0 == key) {
        (s.minutes, s.measured) = (2.0 * seconds / 60.0, true);
    }
    // Every other place the job leads to.
    let here = |near: tl_jobs::marks::Near| Some(near.station().to_owned()).filter(|n| !n.is_empty());
    let mut stops: Vec<(u8, String)> = c.marks.get(key).into_iter().flatten().filter_map(|m| Some((m.step, here(m.near)?))).collect();
    stops.extend(c.twists.get(key).into_iter().flat_map(|t| &t.choices).filter_map(|o| Some((o.step, here(o.near)?))));
    stops.sort_by_key(|s| s.0);
    let way = [&c.sites[&d.from].station].into_iter().chain(stops.iter().map(|s| &s.1)).chain([&c.sites[&d.to].station]);
    let mut way: Vec<&String> = way.collect();
    way.dedup();
    let hops = way.len() - 1;
    s.fuel += FUEL_LOCAL * hops.saturating_sub(usize::from(across)) as i64;
    s.minutes += if across { FLIGHT + HOP * (hops - 1) as f64 } else { HOP * hops as f64 };
    s
}

/// Credits a minute to aim for. Fighting pays a quarter more.
fn band(d: &JobDef) -> (f64, f64) {
    let (low, high) = match d.grade {
        Grade::Beginner => (150.0, 300.0),
        Grade::Skilled => (250.0, 450.0),
        Grade::Veteran => (350.0, 650.0),
        Grade::Expert => (500.0, 900.0),
    };
    let fighting = matches!(d.work, Work::BountyHunting | Work::Escort | Work::Piracy | Work::HiredSoldier);
    let more = if fighting { 1.25 } else { 1.0 };
    (low * more, high * more)
}

fn offered(c: &Content) -> impl Iterator<Item = (&String, &JobDef)> {
    // The first delivery is the tutorial, done once.
    c.jobs.iter().filter(|(_, d)| (d.open || d.trial) && !d.once)
}

#[test]
fn every_job_on_offer_pays_fairly_for_its_time() {
    let c = content();
    let mut wrong = Vec::new();
    println!("{:<38} {:<14} {:<8} {:>5} {:>5} {:>5} {:>6} {:>5} {:>4} {:>4} time", "key", "kind", "grade", "pay", "min", "cr/m", "income", "goods", "fee", "fuel");
    for (key, d) in offered(&c) {
        let s = estimate(&c, key, d);
        let (kind, grade) = (format!("{:?}", d.work), format!("{:?}", d.grade));
        println!("{key:<38} {kind:<14} {grade:<8} {:>5} {:>5.1} {:>5.0} {:>6} {:>5} {:>4} {:>4} {}", d.pay, s.minutes, s.rate(), s.income, s.goods, s.furnace, s.fuel, if s.measured { "measured" } else { "table" });
        // Wide, because the times are estimates: only a job far outside its band fails.
        let (low, high) = band(d);
        if s.rate() < low / 2.0 || s.rate() > high * 1.75 {
            wrong.push(format!("{key}: {:.0} credits a minute, and the band is {low:.0} to {high:.0}", s.rate()));
        }
    }
    assert!(wrong.is_empty(), "\n{}", wrong.join("\n"));
}

//! The desks at outposts that tell people something. A weather post says where the storm is, and when it will be
//! there. A relay or a radio passes on what the shops are short of and what is worth carrying between them. Only
//! words, to whoever asks: nothing here is saved.

use super::*;
use tl_core::story::{LocalNews, Said};
use tl_market::{Condition, Market};
use tl_world::ground;

/// How far ahead the weather is looked at, and how finely, minutes.
const AHEAD: u64 = 180;
const LOOK_EVERY: u64 = 2;
/// Less of a storm than this is only wind.
const BLOWS: f64 = 0.05;
/// So many of each kind of news, or nobody would read it.
const MOST: usize = 2;
/// What a small ship carries of one thing, kilograms, which is what prices are compared for.
const LOAD: i64 = 500;
/// A gain smaller than this on it hardly pays for the trip, credits.
const WORTH: i64 = 60;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Desk {
    Weather,
    News,
}

/// What this desk tells. The client offers the same: `NOTICES` in client/boot/hands.gd.
fn desk(point: &str) -> Option<Desk> {
    match point {
        "term_weather" => Some(Desk::Weather),
        "term_relay" | "term_radio" => Some(Desk::News),
        _ => None,
    }
}

pub(super) fn tells(point: &str) -> bool {
    desk(point).is_some()
}

impl<S: Storage> Game<S> {
    pub(super) fn read_notice(&mut self, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let what = desk(point).ok_or(Refusal::Invalid)?;
        let built = self.building(target).and_then(|i| scene().get(i)).ok_or(Refusal::Invalid)?;
        let p = built.place.point(point).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        if here.distance(p.at) > p.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        let (name, text) = match what {
            Desk::Weather => ("Weather post", weather(&self.world, &built.pose, self.tick)),
            Desk::News => ("Relay", self.deals.as_ref().map_or_else(|| QUIET.into(), |d| news(d.market(), self.jobs.content()))),
        };
        let line = Said { id: format!("notice_{}", point.trim_start_matches("term_")), who: "resident".into(), text };
        self.send(who, ToClient::Event(GameEvent::Local(LocalNews::Says { name: name.into(), line })));
        Ok(())
    }
}

const QUIET: &str = "Nothing on any channel. The shops have all they need.";

/// North, north-east and so on, from one place on a moon to another.
fn towards(from: DVec3, to: DVec3) -> &'static str {
    const WAYS: [&str; 8] = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"];
    let (east, north) = ground::compass(from.normalize_or(DVec3::Y));
    let way = to - from;
    let turns = way.dot(east).atan2(way.dot(north)) / std::f64::consts::TAU;
    WAYS[((turns * 8.0).round() as i64).rem_euclid(8) as usize]
}

/// Minutes until a storm gets to a place on a moon, and until the sky is clear there. `None` is not in sight.
fn storm_at(world: &World, body: u16, pos: DVec3, tick: Tick) -> (Option<u64>, Option<u64>) {
    let blows = |m: u64| world.weather(body, pos, Tick(tick.0 + m * 60 * SECOND)).storm > BLOWS;
    let mut minutes = (0..=AHEAD).step_by(LOOK_EVERY as usize);
    let comes = minutes.by_ref().find(|m| blows(*m));
    (comes, comes.and_then(|_| minutes.find(|m| !blows(*m))))
}

/// "in about 40 minutes". Nobody here would trust a forecast to the minute.
fn about(minutes: u64) -> String {
    match minutes {
        0..=4 => "in a few minutes".into(),
        m => format!("in about {} minutes", (m + 2) / 5 * 5),
    }
}

/// For a post on a moon with storms, its own sky first. Everywhere else hears about the moon that has them.
fn weather(world: &World, post: &Pose, tick: Tick) -> String {
    let home = world.body(body::VANTRY).and_then(|_| world.anchor(body::VANTRY));
    let here = world.change_frame(post, &Velocity::default(), FrameId::Body(body::ORU), tick).map(|p| p.0);
    let on_oru = here.filter(|p| world.body(body::ORU).is_some_and(|b| (p.pos.length() - b.radius).abs() < 20_000.0));
    let mut out = Vec::new();
    if let Some(p) = on_oru {
        out.push(match storm_at(world, body::ORU, p.pos, tick) {
            (Some(0), Some(m)) => format!("The storm is on top of us. It should be clear {}.", about(m)),
            (Some(0), None) => "The storm is on top of us, and there is no end to it on the screen.".into(),
            (Some(m), _) => format!("Clear here now. The storm gets to us {}.", about(m)),
            (None, _) => "Clear here for the next three hours.".into(),
        });
        if let Some(s) = world.nearest_storm(body::ORU, p.pos, tick) {
            let edge = ((s.centre - p.pos).length() - s.radius) / 1_000.0;
            if edge > 1.0 {
                out.push(format!("The storm's near edge is {edge:.0} km to the {}, and it stands {:.0} km high.", towards(p.pos, s.centre), s.top / 1_000.0));
            }
        }
    } else {
        out.push("No storm here. Oru has one.".into());
    }
    if let Some(city) = home.filter(|c| c.frame == FrameId::Body(body::ORU)) {
        out.push(match storm_at(world, body::ORU, city.pos, tick) {
            (Some(0), _) => "Vantry is in it: land on your instruments, or wait.".into(),
            (Some(m), _) => format!("It gets to Vantry {}.", about(m)),
            (None, _) => "Vantry stays clear for the next three hours.".into(),
        });
    }
    out.join(" ")
}

/// What the shops that players can use are short of, and the best thing to carry from one to another.
fn news(market: &Market, content: &Content) -> String {
    let places: Vec<_> = market.spec().places.iter().filter(|p| crate::deals::is_shop(&p.key)).collect();
    let named = |good: &str| content.goods.get(good).map_or_else(|| good.replace('_', " "), |g| g.name.to_lowercase());
    let name = |key: &str| places.iter().find(|p| p.key == key).map(|p| p.name.as_str());
    let short = market.shortages().into_iter().filter_map(|s| Some(format!("{} is short of {}.", name(&s.place)?, named(&s.good))));
    let mut out: Vec<String> = short.take(MOST).collect();
    let mut runs: Vec<(i64, String)> = Vec::new();
    for from in &places {
        for to in places.iter().filter(|p| p.key != from.key) {
            for good in from.shelves.iter().map(|s| s.good.as_str()).filter(|g| !to.banned.iter().any(|b| b == g)) {
                let (Ok(buy), Ok(sell)) = (market.quote_buy(&from.key, good, LOAD), market.quote_sell(&to.key, good, LOAD, Condition::Clean, crate::deals::CALM_TAX)) else { continue };
                let gain = sell.net - buy.gross;
                if gain > 0 {
                    let words = format!("{} from {} sells for more at {}: about {gain} credits on half a tonne.", sentence(&named(good)), from.name, to.name);
                    runs.push((gain, words));
                }
            }
        }
    }
    runs.sort_by(|a, b| b.cmp(a));
    if runs.first().is_some_and(|r| r.0 < WORTH) {
        out.push("Prices are much the same everywhere today, so carry what people are paid to carry.".into());
    } else {
        out.extend(runs.into_iter().filter(|r| r.0 >= WORTH).take(MOST).map(|r| r.1));
    }
    if out.is_empty() { QUIET.into() } else { out.join(" ") }
}

fn sentence(words: &str) -> String {
    let mut all = words.chars();
    all.next().map(|c| c.to_uppercase().chain(all).collect()).unwrap_or_default()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_post_in_the_way_of_the_storm_says_when_it_comes_and_when_it_goes() {
        let world = World::current();
        let (oru, tick) = (body::ORU, Tick(0));
        let storm = world.nearest_storm(oru, DVec3::X * 200_000.0, tick).unwrap();
        // It drifts west: just outside on that side it comes, and in its middle it is there.
        let (east, _) = ground::compass(storm.centre.normalize());
        let at = |side: f64| {
            let p = (storm.centre + east * storm.radius * side).normalize() * storm.centre.length();
            weather(&world, &Pose { frame: FrameId::Body(oru), pos: p, rot: DQuat::IDENTITY }, tick)
        };
        assert!(at(-1.4).starts_with("Clear here now. The storm gets to us in"), "{}", at(-1.4));
        assert!(at(0.0).starts_with("The storm is on top of us. It should be clear in about"), "{}", at(0.0));
        assert!(at(1.5).starts_with("Clear here for the next three hours. The storm's near edge is") && at(1.5).contains("to the west"), "{}", at(1.5));
    }

    #[test]
    fn a_relay_passes_on_what_is_short_and_what_pays() {
        let content = Content::load(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
        // The two cities have much the same prices. Sill Camp is far from both, and pays more for what it lacks.
        let mut cities = tl_market::MarketSpec::standard();
        cities.places.retain(|p| p.key != "sill_camp");
        let mut market = Market::new(cities);
        assert!(news(&market, &content).starts_with("Prices are much the same"), "{}", news(&market, &content));
        let have = market.stock("vantry", "cold_medicine").unwrap();
        market.run_down("vantry", "cold_medicine", have).unwrap();
        let said = news(&market, &content);
        assert!(said.contains("Vantry is short of cold medicine.") && said.contains("Cold medicine from Corrin Ring sells for more at Vantry"), "{said}");
        let said = news(&Market::new(tl_market::MarketSpec::standard()), &content);
        assert!(said.contains("sells for more at Sill Camp"), "{said}");
    }
}

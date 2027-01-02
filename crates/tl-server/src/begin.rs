//! How a new player begins: standing in Corrin's arrivals hall without a ship. They choose one of the jobs
//! in `data/jobs/starts.ron`, which brings a small ship of their own and is taken for them at once.

use super::*;
use std::sync::Mutex;
use tl_sim::room_to_stand;

/// Marks for people in the hall. `arrive_1` and so on are tried first, then these.
const HALL: &str = "corrin_hall";
/// The first looks down the length of the hall, with the lifts ahead. The other faces a pillar.
const MARKS: [&str; 2] = ["hall", "arrive"];
/// Metres between two people who have just arrived.
const APART: f64 = 1.5;

/// Where people can be put in a hall, best first, and whether each spot is clear, once that is known.
struct Floor(Vec<(FootState, Option<bool>)>);

impl Floor {
    fn new(hall: &Built) -> Self {
        let numbered = (1..).map_while(|i| hall.place.spawn(&format!("arrive_{i}")));
        let marks: Vec<_> = numbered.chain(MARKS.iter().filter_map(|m| hall.place.spawn(m))).map(|p| standing(&hall.out(p.at, p.rot()))).collect();
        // Beside the marks, in rings that grow. A ring round a mark near the wall reaches out through it.
        let rooms: Vec<_> = hall.place.volumes("interior").collect();
        let indoors = |f: &FootState| {
            let at = hall.pose.rot.inverse() * (f.pos - hall.pose.pos);
            rooms.iter().any(|r| (at - r.at).abs().cmplt(r.half).all())
        };
        let beside = (1..=6).flat_map(|ring| marks.iter().flat_map(move |f| (0..6 * ring).map(move |i| {
            let way = DQuat::from_rotation_y(f64::from(i) / f64::from(6 * ring) * std::f64::consts::TAU) * DVec3::X;
            FootState { pos: f.pos + f.basis * way * (APART * f64::from(ring)) + f.up() * 0.1, ..*f }
        })));
        let mut out: Vec<(FootState, Option<bool>)> = Vec::new();
        for f in marks.iter().copied().chain(beside).filter(indoors) {
            // Rings of neighbouring marks cross.
            if out.iter().all(|o| o.0.pos.distance(f.pos) > APART * 0.4) {
                out.push((f, None));
            }
        }
        Self(out)
    }
}

impl<S: Storage> Game<S> {
    /// A free spot in the hall where new players begin. `None` if there is no hall in this world.
    pub(super) fn arrivals(&self, who: AccountId) -> Option<FootState> {
        self.arrivals_in(who, scene().iter().position(|b| b.place.name == HALL)?)
    }

    /// A free spot in the hall of any port, or the emptiest when there is none.
    pub(super) fn arrivals_in(&self, who: AccountId, at: usize) -> Option<FootState> {
        let (hall, copy) = (&scene()[at], Some((at, self.copy_for(who, at).0)));
        let around = self.around();
        let here: Vec<_> = self.people.iter().filter(|(a, p)| **a != who && p.foot.frame == hall.pose.frame && !copies::parted(self.copies.of(**a), copy)).map(|(_, p)| p.foot.pos).collect();
        let nearest = |f: &FootState| here.iter().map(|p| p.distance(f.pos)).fold(f64::INFINITY, f64::min);
        static FLOORS: Mutex<BTreeMap<&str, Floor>> = Mutex::new(BTreeMap::new());
        let mut floors = FLOORS.lock().unwrap_or_else(|e| e.into_inner());
        let floor = floors.entry(&hall.place.name).or_insert_with(|| Floor::new(hall));
        // Which spots are clear of walls and furniture is tried once for each. Crates may lie about now.
        let empty = Around { world: &self.world, doors: &AllDoors::default(), ships: Vec::new(), crates: Vec::new(), tick: self.tick };
        let mut best: Option<(f64, FootState)> = None;
        for (f, clear) in &mut floor.0 {
            let room = nearest(f);
            if best.is_some_and(|b| b.0 >= room) || !*clear.get_or_insert_with(|| room_to_stand(f, &empty, true)) || !room_to_stand(f, &around, true) {
                continue;
            }
            best = Some((room, *f));
            if room >= APART {
                break;
            }
        }
        best.map(|b| b.1).or_else(|| floor.0.first().map(|f| f.0))
    }

    /// What they can choose from, or nothing once they have.
    pub(super) fn send_starts(&mut self, who: AccountId) {
        let starts = self.jobs.starts(who).into_iter().map(|s| s.key.clone()).collect();
        self.send(who, ToClient::Event(GameEvent::Begin { starts }));
    }

    pub(super) fn begin(&mut self, who: AccountId, ctx: Ctx, start: &str) -> Result<(), Refusal> {
        let ship = self.jobs.begin(ctx.clone(), who, start).map_err(|e| refusal("beginning", e))?;
        if self.ship(ship).is_some() {
            self.change_first_ship(who, start)?;
        } else {
            self.ready_first_ship(ship);
        }
        // Their first job is theirs already. If that fails they find it on the board.
        let job = self.jobs.content().starts.iter().find(|s| s.key == start).map(|s| s.job.clone());
        if let Some(offer) = self.jobs.offers(who).into_iter().find(|o| Some(&o.def) == job.as_ref()) {
            if let Err(e) = self.take_job(who, ctx, offer.id) {
                log("taking the first job", format!("{e:?}"));
            }
        }
        self.pass_on_notices();
        self.send_starts(who);
        self.send_screen(who);
        Ok(())
    }

    /// A new ship waits in the store under Corrin. Her owner calls her up at a ship desk, which costs nothing.
    fn ready_first_ship(&mut self, ship: ItemId) {
        if !self.store_ship(ship, body::CORRIN) {
            log("a new player's first ship", "it did not go into the store");
        }
    }
}

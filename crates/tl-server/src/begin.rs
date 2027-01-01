//! How a new player begins: standing in Corrin's arrivals hall without a ship. They choose one of the jobs
//! in `data/jobs/starts.ron`, which brings a small ship of their own and is taken for them at once.

use super::*;

/// Marks for people in the hall. `arrive_1` and so on are tried first, then these.
const HALL: &str = "corrin_hall";
/// The first looks down the length of the hall, with the lifts ahead. The other faces a pillar.
const MARKS: [&str; 2] = ["hall", "arrive"];
/// Metres between two people who have just arrived.
const APART: f64 = 1.5;

impl<S: Storage> Game<S> {
    /// A free spot in the hall where new players begin. `None` if there is no hall in this world.
    pub(super) fn arrivals(&self) -> Option<FootState> {
        self.arrivals_in(scene().iter().find(|b| b.place.name == HALL)?)
    }

    /// A free spot in the hall of any port.
    pub(super) fn arrivals_in(&self, hall: &Built) -> Option<FootState> {
        let numbered = (1..).map_while(|i| hall.place.spawn(&format!("arrive_{i}")));
        let marks: Vec<_> = numbered.chain(MARKS.iter().filter_map(|m| hall.place.spawn(m))).map(|p| standing(&hall.out(p.at, p.rot()))).collect();
        let around = self.around();
        let free = |f: &FootState| !self.people.values().any(|p| p.foot.frame == f.frame && p.foot.pos.distance(f.pos) < APART);
        // Everybody stands on the marks: beside them, in rings that grow.
        let beside = marks.iter().flat_map(|f| {
            (1..=6).flat_map(move |ring| (0..6 * ring).map(move |i| {
                let way = DQuat::from_rotation_y(f64::from(i) / f64::from(6 * ring) * std::f64::consts::TAU) * DVec3::X;
                FootState { pos: f.pos + f.basis * way * (APART * f64::from(ring)) + f.up() * 0.1, ..*f }
            }))
        });
        // A ring round a mark near the wall reaches out through it.
        let rooms: Vec<_> = hall.place.volumes("interior").collect();
        let indoors = |f: &FootState| {
            let at = hall.pose.rot.inverse() * (f.pos - hall.pose.pos);
            rooms.iter().any(|r| (at - r.at).abs().cmplt(r.half).all())
        };
        let found = marks.iter().copied().chain(beside).filter(free).find_map(|mut f| (indoors(&f) && make_room(&mut f, &around) && free(&f) && indoors(&f)).then_some(f));
        found.or_else(|| marks.first().copied())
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

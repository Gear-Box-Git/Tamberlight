//! Crates in the built places, with the real jobs and ledger and no network.

use glam::{DQuat, DVec3};
use std::{collections::BTreeMap, path::Path};
use tl_core::{
    msg::{GameEvent, Refusal},
    AccountId, EntityId, FrameId, ItemId, Pose, TxId,
};
use tl_jobs::{Content, Ctx, Fact, JobError, Jobs, Notice};
use tl_ledger::{derive_id, Fault, Holder, Ledger, MemoryStorage, Place as Held, MINT};
use tl_server::work::{Around, Hold, Work};
use tl_sim::place::Place;
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const NOW: u64 = 1_000;

fn root() -> std::path::PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../..")
}
fn content() -> Content {
    Content::load(&root().join("data")).unwrap()
}
fn origin(n: usize) -> Pose {
    // Two of Corrin's four hangars, as `corrin_hub.ron` has them.
    let (pos, yaw) = [(DVec3::new(0.0, 60.0, -63.0), 0.0), (DVec3::new(-63.0, 60.0, 0.0), 90.0)][n];
    Pose { frame: FrameId::Body(body::CORRIN), pos, rot: DQuat::from_rotation_y(f64::to_radians(yaw)) }
}
fn vantry(x: f64, y: f64, z: f64) -> Pose {
    Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY }
}
fn places() -> Vec<(Place, Pose)> {
    let read = |n: &str| Place::from_ron(&std::fs::read_to_string(root().join(format!("client/assets/places/{n}.ron"))).unwrap()).unwrap();
    vec![(read("corrin_hangar"), origin(0)), (read("corrin_hangar"), origin(1)), (read("vantry"), vantry(0.0, 0.0, 0.0))]
}

struct Rest {
    ships: BTreeMap<ItemId, EntityId>,
    people: BTreeMap<AccountId, Pose>,
    hold: Hold,
    seated: bool,
    doors: Option<f64>,
}
impl Around for Rest {
    fn ship(&self, item: ItemId) -> Option<EntityId> {
        self.ships.get(&item).copied()
    }
    fn ship_item(&self, ship: EntityId) -> Option<ItemId> {
        self.ships.iter().find(|(_, e)| **e == ship).map(|(i, _)| *i)
    }
    fn hold(&self, _: EntityId) -> Option<&Hold> {
        Some(&self.hold)
    }
    fn person(&self, who: AccountId) -> Option<Pose> {
        self.people.get(&who).copied()
    }
    fn hands_free(&self, _: AccountId) -> bool {
        !self.seated
    }
    fn open(&self, _: &str, _: &Pose, _: &str) -> Option<f64> {
        self.doors
    }
    fn apart(&self, a: &Pose, b: &Pose) -> f64 {
        if a.frame == b.frame { a.pos.distance(b.pos) } else { f64::INFINITY }
    }
}

struct Game {
    jobs: Jobs<MemoryStorage>,
    work: Work,
    rest: Rest,
    next: u64,
    told: Vec<(EntityId, GameEvent)>,
}

/// Starts a server. `first` is the number of the first ship, which differs from run to run.
fn open(disk: &MemoryStorage, first: u64) -> Result<Game, JobError> {
    open_with(disk, first, content())
}
fn open_with(disk: &MemoryStorage, first: u64, content: Content) -> Result<Game, JobError> {
    let mut jobs = Jobs::open(Ledger::open(disk.clone())?, content)?;
    let hold = Hold::from_json(&std::fs::read_to_string(root().join("client/assets/ships/tern/tern.json")).unwrap()).unwrap();
    let mut rest = Rest { ships: BTreeMap::new(), people: BTreeMap::new(), hold, seated: false, doors: Some(1.0) };
    let mut next = first;
    for who in [ANN, BOB] {
        rest.ships.insert(jobs.new_player(who)?, EntityId(next));
        next += 1;
    }
    let work = Work::new(jobs.content(), places()).unwrap();
    let mut g = Game { jobs, work, rest, next, told: Vec::new() };
    g.work.reload(&mut g.jobs, &g.rest, &mut g.next)?;
    g.work.drop_all(&mut g.jobs, &g.rest, NOW)?;
    g.hear()?;
    Ok(g)
}
fn tx(name: &str) -> Ctx {
    Ctx::new(TxId(derive_id(name, &[])), NOW)
}

impl Game {
    fn hear(&mut self) -> Result<(), JobError> {
        for n in self.jobs.take_notices() {
            self.told.extend(self.work.notice(&n, &mut self.jobs, &self.rest, &mut self.next)?);
        }
        Ok(())
    }
    fn aboard(&self, who: AccountId, x: f64, y: f64, z: f64) -> Pose {
        let ship = self.rest.ships[&self.jobs.player(who).unwrap().first_ship];
        Pose { frame: FrameId::Interior(ship), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY }
    }
    fn stand(&mut self, who: AccountId, at: Pose) {
        self.rest.people.insert(who, at);
    }
    fn take(&mut self, name: &str, who: AccountId, id: EntityId) -> Result<(), JobError> {
        let r = self.work.pick_up(&mut self.jobs, &self.rest, tx(name), who, id);
        self.hear()?;
        r
    }
    /// A new request if this one was carried out before, for example when the server put the crate down.
    fn take_again(&mut self, name: &str, who: AccountId, id: EntityId) -> Result<(), JobError> {
        let done = self.jobs.ledger_mut().applied(tx(name).tx)?.is_some();
        self.take(&if done { format!("{name} again") } else { name.into() }, who, id)
    }
    fn put(&mut self, name: &str, who: AccountId, at: Pose, strap: bool) -> Result<(), JobError> {
        let r = self.work.place(&mut self.jobs, &self.rest, tx(name), who, at, strap, &[]);
        self.hear()?;
        r
    }
    fn accept(&mut self, name: &str, who: AccountId, def: &str) -> Result<(), JobError> {
        let offer = self.jobs.offers(who).into_iter().find(|o| o.def == def).map(|o| o.id);
        let done = self.jobs.ledger_mut().applied(tx(name).tx)?.is_some();
        self.jobs.accept(tx(name), who, offer.filter(|_| !done).unwrap_or(0), 1, &[])?;
        self.hear()
    }
    fn the_crate(&self) -> (EntityId, tl_server::work::Crate) {
        let all: Vec<_> = self.work.crates().collect();
        assert_eq!(all.len(), 1, "{all:?}");
        (all[0].0, all[0].1.clone())
    }
    /// Every crate in the ledger has one body, in the place the ledger says.
    fn check(&mut self) {
        let mut bodies: BTreeMap<ItemId, tl_server::work::Crate> = BTreeMap::new();
        for (_, c) in self.work.crates() {
            assert!(bodies.insert(c.item, c.clone()).is_none(), "two bodies");
        }
        for (item, h) in self.jobs.ledger().items() {
            if self.rest.ships.contains_key(&item) || matches!(h.place, Held::Store(_)) || h.owner.0 < 2 {
                continue;
            }
            let c = bodies.remove(&item).unwrap_or_else(|| panic!("no body at {}", h.place));
            match &h.place {
                Held::Hands(who) => assert_eq!(c.held, Some(*who)),
                Held::Ship(s) => assert_eq!(c.pose.frame, FrameId::Interior(self.rest.ships[s])),
                _ => assert!(c.held.is_none() && matches!(c.pose.frame, FrameId::Body(_))),
            }
        }
        assert!(bodies.is_empty(), "bodies nobody owns: {bodies:?}");
        self.jobs.ledger_mut().audit().unwrap();
    }
}
fn refused(r: Result<(), JobError>) -> Refusal {
    match r {
        Err(JobError::Refused(r)) => r,
        other => panic!("expected a refusal, got {other:?}"),
    }
}
fn beside(p: &Pose) -> Pose {
    Pose { pos: p.pos + DVec3::X, ..*p }
}

const COUNTER: (f64, f64, f64) = (71.6, 1.4, 4.95);

/// The crate's part of the first delivery. Every step can be sent again.
fn deliver(g: &mut Game) -> Result<(), JobError> {
    let home = Pose { pos: DVec3::new(10.0, 0.0, 0.0), ..origin(1) }.out_of_frame(origin(1));
    g.stand(ANN, home);
    g.accept("sign", ANN, "first_delivery")?;
    let hold = g.aboard(ANN, 0.0, -2.05, -2.0);
    if g.jobs.ledger_mut().applied(tx("strap").tx)?.is_none() {
        let (id, c) = g.the_crate();
        if c.held.is_none() {
            g.stand(ANN, beside(&c.pose));
            g.take_again("lift", ANN, id)?;
        }
        g.stand(ANN, hold);
        g.put("strap", ANN, g.aboard(ANN, 1.5, -2.0, -1.8), true)?;
    }
    let ship = g.jobs.player(ANN).unwrap().first_ship;
    for fact in [Fact::Sat { who: ANN, ship }, Fact::Left { ship, station: "corrin" }, Fact::Landed { ship, station: "vantry" }] {
        g.jobs.report(fact)?;
    }
    if g.jobs.ledger_mut().applied(tx("counter").tx)?.is_none() {
        let (id, c) = g.the_crate();
        if c.held.is_none() {
            g.stand(ANN, if c.pose.frame == hold.frame { hold } else { beside(&c.pose) });
            g.take_again("unstrap", ANN, id)?;
        }
        g.stand(ANN, vantry(71.6, 0.3, 6.0));
        g.put("counter", ANN, vantry(COUNTER.0, COUNTER.1, COUNTER.2), false)?;
    }
    g.hear()
}

trait OutOf {
    fn out_of_frame(&self, origin: Pose) -> Pose;
}
impl OutOf for Pose {
    fn out_of_frame(&self, origin: Pose) -> Pose {
        Pose { rot: DQuat::IDENTITY, ..*self }.out_of(&origin)
    }
}

#[test]
fn the_first_crate_goes_from_hangar_to_counter_and_pays() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk, 1).unwrap();
    let before = g.jobs.ledger().credits(ANN);
    g.stand(ANN, Pose { pos: DVec3::new(10.0, 0.0, 0.0), ..origin(1) }.out_of_frame(origin(1)));
    g.accept("sign", ANN, "first_delivery").unwrap();
    let (id, c) = g.the_crate();
    // In the hangar she is standing in, not the first one.
    assert!(c.pose.into_frame(&origin(1), c.pose.frame).pos.distance(DVec3::new(18.4, 0.0, 3.2)) < 0.01);
    g.check();

    assert_eq!(refused(g.take("far", ANN, id)), Refusal::TooFar);
    g.stand(BOB, beside(&c.pose));
    assert_eq!(refused(g.take("bob", BOB, id)), Refusal::NotAllowed);
    assert_eq!(refused(g.take("none", ANN, EntityId(999))), Refusal::Gone);

    deliver(&mut g).unwrap();
    assert_eq!(g.work.crates().count(), 0);
    assert!(g.jobs.ledger().credits(ANN) > before, "paid");
    assert_eq!(g.jobs.jobs_of(ANN).count(), 0);
    g.check();
    // What is saved about it can go too.
    let records = g.work.records(&g.rest);
    assert_eq!(records.len(), 1);
}

#[test]
fn a_crash_at_any_save_neither_loses_nor_copies_the_crate() {
    let calm = MemoryStorage::default();
    let mut g = open(&calm, 1).unwrap();
    let opened = calm.commits();
    deliver(&mut g).unwrap();
    let (want, saves) = (g.jobs.ledger().credits(ANN), calm.commits() - opened);
    assert!(saves >= 6 && g.jobs.jobs_of(ANN).count() == 0, "delivered");
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for restart in [true, false] {
            for n in 0..saves {
                let disk = MemoryStorage::default();
                let mut g = open(&disk, 1).unwrap();
                disk.fail_after(n, fault);
                let _ = deliver(&mut g);
                disk.restart();
                if restart {
                    // Ships have other numbers after a restart.
                    g = open(&disk, 100).unwrap();
                    assert!(g.work.crates().all(|(_, c)| c.held.is_none()));
                } else {
                    g.jobs.update(NOW).unwrap();
                    g.hear().unwrap();
                }
                g.check();
                deliver(&mut g).unwrap_or_else(|e| panic!("{fault:?} at save {n}, restart {restart}: {e}"));
                g.check();
                assert_eq!(g.jobs.ledger().credits(ANN), want, "{fault:?} at save {n}, restart {restart}");
            }
        }
    }
}

/// Ann has signed for the first delivery and holds its crate.
fn holding(disk: &MemoryStorage) -> (Game, EntityId) {
    let mut g = open(disk, 1).unwrap();
    g.accept("sign", ANN, "first_delivery").unwrap();
    let (id, c) = g.the_crate();
    g.stand(ANN, beside(&c.pose));
    g.take("lift", ANN, id).unwrap();
    (g, id)
}

#[test]
fn a_repeated_request_changes_nothing() {
    let (mut g, id) = holding(&MemoryStorage::default());
    g.take("lift", ANN, id).unwrap();
    assert_eq!(g.work.carried_by(ANN), Some(id));
    let hold = g.aboard(ANN, 0.0, -2.05, -2.0);
    g.stand(ANN, hold);
    g.put("strap", ANN, hold, true).unwrap();
    let was = g.the_crate();
    g.put("strap", ANN, g.aboard(ANN, 0.0, -2.05, -4.0), true).unwrap();
    g.take("lift", ANN, id).unwrap();
    assert_eq!(g.the_crate(), was);
}

#[test]
fn crates_strap_into_bays_and_rest_on_floors() {
    let (mut g, id) = holding(&MemoryStorage::default());
    let hold = g.aboard(ANN, 0.0, -2.05, -2.0);
    g.stand(ANN, hold);
    let bay = DVec3::new(1.74, -2.25, -1.55);
    g.put("strap", ANN, g.aboard(ANN, 1.5, -1.5, -1.8), true).unwrap();
    let (_, c) = g.the_crate();
    assert!(c.strapped && c.pose.pos == bay, "{c:?}");
    // Let go of a metre up in the aisle, it lies on the deck.
    g.take("off", ANN, id).unwrap();
    g.put("loose", ANN, g.aboard(ANN, 0.0, -1.0, -2.5), false).unwrap();
    let (_, c) = g.the_crate();
    assert!(!c.strapped && (c.pose.pos.y - -2.05).abs() < 0.03, "{c:?}");
    g.take("again", ANN, id).unwrap();
    assert_eq!(refused(g.put("hull", ANN, g.aboard(ANN, 2.5, -2.05, -14.0), false)), Refusal::TooFar);
    assert_eq!(refused(g.put("wall", ANN, g.aboard(ANN, 0.0, -4.0, -2.0), false)), Refusal::TooFar, "through the floor");
    for bad in [DVec3::NAN, DVec3::INFINITY] {
        assert_eq!(refused(g.put("bad", ANN, Pose { pos: bad, ..hold }, false)), Refusal::Invalid);
    }

    // On the street at Vantry it comes down to the ground, upright however it was turned.
    g.stand(ANN, vantry(20.0, 0.0, 0.0));
    assert_eq!(refused(g.put("no straps here", ANN, vantry(20.0, 0.0, 1.0), true)), Refusal::Invalid);
    let tilted = Pose { rot: DQuat::from_rotation_x(0.6), ..vantry(20.0, 1.2, 1.0) };
    g.put("pad", ANN, tilted, false).unwrap();
    let (_, c) = g.the_crate();
    assert!(c.pose.pos.y.abs() < 0.05 && c.pose.up().y > 0.9999, "{c:?}");
    assert_eq!(g.jobs.ledger().holder(c.item).unwrap().place, Held::Site("vantry.pad".into()));
    g.check();
}

#[test]
fn beside_the_counter_is_not_on_it() {
    let (mut g, id) = holding(&MemoryStorage::default());
    g.stand(ANN, vantry(68.0, 0.3, 4.5));
    g.put("floor", ANN, vantry(68.0, 0.4, 5.5), false).unwrap();
    assert_eq!(g.jobs.jobs_of(ANN).count(), 1);
    assert_eq!(g.jobs.ledger().holder(g.the_crate().1.item).unwrap().place, Held::Loose);
    g.take("up", ANN, id).unwrap();
    g.stand(ANN, vantry(71.6, 0.3, 6.0));
    g.put("counter", ANN, vantry(COUNTER.0, COUNTER.1, COUNTER.2), false).unwrap();
    assert_eq!(g.jobs.jobs_of(ANN).count(), 0);
}

#[test]
fn whoever_drops_out_leaves_the_crate_behind() {
    for at in [None, Some(vantry(20.0, 0.0, 0.0))] {
        let disk = MemoryStorage::default();
        let (mut g, _) = holding(&disk);
        let place = at.unwrap_or(g.aboard(ANN, 0.0, -2.05, -2.0));
        g.stand(ANN, place);
        // The regular save knows where she had got to, even if the server is killed next.
        let batch = tl_ledger::Batch { tx: TxId(9), entries: vec![], records: g.work.records(&g.rest) };
        g.jobs.ledger_mut().commit(batch).unwrap();
        let mut after = open(&disk, 100).unwrap();
        let (_, c) = after.the_crate();
        assert!(c.held.is_none() && c.pose.pos.distance(place.pos) < 0.1);
        after.check();

        let (mut g, _) = holding(&MemoryStorage::default());
        g.stand(ANN, place);
        g.work.let_go(&mut g.jobs, &g.rest, tx("gone"), ANN).unwrap();
        g.rest.people.clear();
        let (_, c) = g.the_crate();
        assert!(c.held.is_none() && c.pose.frame == place.frame && c.pose.pos.distance(place.pos) < 0.1);
        g.check();
    }
}

#[test]
fn hands_must_be_free_and_hold_one_crate() {
    let (mut g, id) = holding(&MemoryStorage::default());
    g.rest.seated = true;
    assert_eq!(refused(g.put("seated", ANN, vantry(20.0, 0.0, 0.0), false)), Refusal::NotAllowed);
    g.rest.seated = false;
    assert_eq!(refused(g.take("twice", ANN, id)), Refusal::Busy);
    g.stand(BOB, g.rest.people[&ANN]);
    assert_eq!(refused(g.put("bob", BOB, g.rest.people[&ANN], false)), Refusal::Invalid);
    // It moves with her.
    g.stand(ANN, vantry(20.0, 0.0, 0.0));
    assert!(g.work.pose(id, &g.rest).unwrap().pos.distance(DVec3::new(20.0, 0.9, -0.55)) < 1e-9);
}

#[test]
fn a_hard_landing_hurts_loose_crates_more() {
    let harm = |strap: bool| {
        let (mut g, id) = holding(&MemoryStorage::default());
        let hold = g.aboard(ANN, 0.0, -2.05, -2.0);
        g.stand(ANN, hold);
        g.put("down", ANN, hold, strap).unwrap();
        let FrameId::Interior(ship) = hold.frame else { unreachable!() };
        g.work.jolt(&mut g.jobs, ship, 8.0).unwrap();
        g.hear().unwrap();
        g.told.iter().find_map(|(e, ev)| match ev {
            GameEvent::CrateDamaged { id: i, condition } if (*e, *i) == (id, id) => Some(*condition),
            _ => None,
        })
    };
    assert_eq!(harm(true), None);
    assert!(harm(false).is_some_and(|c| c > 0.0 && c < 1.0));
}

/// Places a full load of every size at each site: each crate has room and counts as being there.
#[test]
fn every_site_has_room_for_a_full_load() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk, 1).unwrap();
    g.jobs.offer_all(true);
    let defs: Vec<(String, String, u8)> = g.jobs.content().jobs.iter().map(|(k, d)| (k.clone(), d.from.clone(), d.crates)).collect();
    for site in ["corrin.hangar", "corrin.freight", "vantry.pad", "vantry.clinic"] {
        let Some((def, ..)) = defs.iter().filter(|(_, from, n)| from == site && *n > 0).max_by_key(|d| d.2) else { continue };
        let mut g = open(&MemoryStorage::default(), 1).unwrap();
        g.jobs.offer_all(true);
        if g.accept("sign", ANN, def).is_err() {
            continue;
        }
        let all: Vec<_> = g.work.crates().map(|(_, c)| c.clone()).collect();
        println!("{site}: {def}, {} crates", all.len());
        for (i, a) in all.iter().enumerate() {
            assert_eq!(g.jobs.ledger().holder(a.item).unwrap().place, Held::Site(site.into()));
            for b in &all[..i] {
                assert!(a.pose.pos.distance(b.pose.pos) > 0.39, "{site}: two crates in one spot");
            }
        }
        g.check();
    }
}

#[test]
fn walking_in_counts_for_jobs_that_ask() {
    let mut g = open(&MemoryStorage::default(), 1).unwrap();
    g.jobs.offer_all(true);
    let built = ["corrin.hangar", "corrin.freight", "vantry.pad", "vantry.clinic"];
    let enters = |d: &tl_jobs::JobDef| d.steps.iter().position(|s| matches!(&s.goal, tl_jobs::Goal::Enter(k) if built.contains(&k.as_str())));
    let first = g.jobs.content().jobs.iter().find(|(_, d)| enters(d) == Some(0)).map(|(k, _)| k.clone());
    let Some(def) = first else { panic!("no job starts by going somewhere built") };
    g.accept("sign", ANN, &def).unwrap();
    let stage = |g: &Game| g.jobs.jobs_of(ANN).next().map(|j| j.stage);
    let tl_jobs::Goal::Enter(site) = g.jobs.content().jobs[&def].steps[0].goal.clone() else { unreachable!() };
    let inside = match site.as_str() {
        "vantry.clinic" => vantry(69.0, 0.3, 5.0),
        "vantry.pad" => vantry(5.0, 0.0, 5.0),
        "corrin.freight" => Pose { pos: DVec3::new(25.0, 0.0, 3.0), ..origin(1) }.out_of_frame(origin(1)),
        _ => Pose { pos: DVec3::new(10.0, 0.0, 0.0), ..origin(1) }.out_of_frame(origin(1)),
    };
    g.stand(ANN, vantry(45.0, 0.3, 0.0));
    g.work.watch(&mut g.jobs, &g.rest, [ANN, BOB]).unwrap();
    assert_eq!(stage(&g), Some(0));
    g.stand(ANN, inside);
    g.work.watch(&mut g.jobs, &g.rest, [ANN, BOB]).unwrap();
    assert_ne!(stage(&g), Some(0), "{def} at {site}");
    assert!(g.jobs.take_notices().iter().any(|n| matches!(n, Notice::JobChanged { .. })));
}

// Faults found in review

/// A crate at rest where `place` put it, and picked up again by `ANN` from right beside it.
fn put_at(g: &mut Game, stand: Pose, at: Pose) -> Result<(), JobError> {
    g.stand(ANN, stand);
    let name = format!("put {:?}", at.pos);
    g.put(&name, ANN, at, false)
}

#[test]
fn a_pose_in_another_frame_is_out_of_reach() {
    let (mut g, id) = holding(&MemoryStorage::default());
    let here = vantry(20.0, 0.0, 0.0);
    for frame in [FrameId::System, FrameId::Body(body::CORRIN), g.aboard(BOB, 0.0, 0.0, 0.0).frame] {
        for pos in [here.pos, DVec3::splat(1.7e308)] {
            assert!(matches!(refused(put_at(&mut g, here, Pose { frame, pos, ..here })), Refusal::TooFar | Refusal::NotAllowed));
        }
    }
    assert_eq!(refused(put_at(&mut g, here, Pose { pos: DVec3::splat(1.7e308), ..here })), Refusal::TooFar);
    put_at(&mut g, here, vantry(20.0, 0.0, 1.0)).unwrap();
    g.stand(ANN, Pose { frame: FrameId::System, ..here });
    assert_eq!(refused(g.take("from space", ANN, id)), Refusal::TooFar);
}

#[test]
fn nothing_passes_through_walls_decks_or_shut_doors() {
    let (mut g, id) = holding(&MemoryStorage::default());
    // Outside the clinic's front wall, beside the door.
    let (out, inside) = (vantry(71.4, 0.3, 2.2), vantry(71.4, 0.5, 4.4));
    assert_eq!(refused(put_at(&mut g, out, inside)), Refusal::TooFar);
    // Through its open door, but not once that is shut.
    let (step, mat) = (vantry(69.0, 0.3, 2.3), vantry(69.0, 0.4, 3.8));
    g.rest.doors = Some(0.0);
    assert_eq!(refused(put_at(&mut g, step, mat)), Refusal::TooFar);
    g.rest.doors = Some(1.0);
    put_at(&mut g, step, mat).unwrap();
    g.stand(ANN, vantry(71.0, 0.3, 2.2));
    assert_eq!(refused(g.take("through the wall", ANN, id)), Refusal::TooFar);
    g.stand(ANN, step);
    g.take("through the door", ANN, id).unwrap();
    // From the hold to the deck above.
    let (hold, galley) = (g.aboard(ANN, 0.0, -2.05, -3.0), g.aboard(ANN, 0.0, 0.3, -3.0));
    assert_eq!(refused(put_at(&mut g, hold, galley)), Refusal::TooFar);
}

#[test]
fn a_crate_on_an_upper_deck_stays_there() {
    let (mut g, _) = holding(&MemoryStorage::default());
    let (stand, at) = (g.aboard(ANN, 0.3, 0.25, -12.5), g.aboard(ANN, 0.3, 0.6, -11.6));
    put_at(&mut g, stand, at).unwrap();
    let y = g.the_crate().1.pose.pos.y;
    assert!((0.2..0.3).contains(&y), "{y}");
}

#[test]
fn nothing_is_left_on_a_lift() {
    let (mut g, _) = holding(&MemoryStorage::default());
    let lift = |y: f64| Pose { pos: DVec3::new(25.5, y, 3.25), ..origin(0) }.out_of_frame(origin(0));
    for y in [0.02, 4.1] {
        assert_eq!(refused(put_at(&mut g, lift(y), lift(y))), Refusal::NoSpace);
    }
}

#[test]
fn letting_go_twice_does_it_once() {
    let (mut g, id) = holding(&MemoryStorage::default());
    g.stand(ANN, vantry(20.0, 0.0, 0.0));
    g.work.let_go(&mut g.jobs, &g.rest, tx("drop"), ANN).unwrap();
    g.take("again", ANN, id).unwrap();
    g.work.let_go(&mut g.jobs, &g.rest, tx("drop"), ANN).unwrap();
    assert_eq!(g.work.carried_by(ANN), Some(id));
    g.check();
}

#[test]
fn a_crate_let_go_in_space_or_in_a_lost_ship_goes_back_to_where_its_job_began() {
    for lost_ship in [true, false] {
        let (mut g, _) = holding(&MemoryStorage::default());
        let aboard = g.aboard(ANN, 0.0, -2.05, -2.0);
        g.stand(ANN, if lost_ship { aboard } else { Pose { frame: FrameId::System, ..aboard } });
        if lost_ship {
            g.rest.ships.remove(&g.jobs.player(ANN).unwrap().first_ship);
        }
        g.work.let_go(&mut g.jobs, &g.rest, tx("gone"), ANN).unwrap();
        let (_, c) = g.the_crate();
        assert!(c.held.is_none());
        assert_eq!(g.jobs.ledger().holder(c.item).unwrap().place, Held::Site("corrin.hangar".into()));
    }
}

#[test]
fn a_saved_place_is_kept_while_the_crate_exists() {
    let disk = MemoryStorage::default();
    let mut g = open(&disk, 1).unwrap();
    g.accept("sign", ANN, "first_delivery").unwrap();
    let (id, c) = g.the_crate();
    // Gone and back, as when a listing is taken down again.
    g.work.notice(&Notice::CrateGone { item: c.item }, &mut g.jobs, &g.rest, &mut g.next).unwrap();
    assert!(g.work.get(id).is_none());
    let back = Notice::CrateAppeared { item: c.item, good: c.good.clone(), site: "corrin.hangar".into() };
    g.work.notice(&back, &mut g.jobs, &g.rest, &mut g.next).unwrap();
    let was = g.the_crate().1.pose;
    let records = g.work.records(&g.rest);
    assert_eq!(records.len(), 1);
    g.jobs.ledger_mut().commit(tl_ledger::Batch { tx: TxId(9), entries: vec![], records }).unwrap();
    assert_eq!(open(&disk, 50).unwrap().the_crate().1.pose, was);
    assert!(g.work.records(&g.rest).is_empty(), "once is enough");
}

/// Gives someone a crate of their own at a site.
fn own_crate(g: &mut Game, who: AccountId, site: &str, n: u32) -> ItemId {
    let (at, name) = (Held::Site(site.into()), format!("{site} {n}"));
    let goods = tl_ledger::Asset::Bulk("cold_medicine".into());
    let entries = tl_ledger::Entry::transfer(Holder::wallet(MINT), Holder::new(who, at.clone()), goods, 40);
    g.jobs.ledger_mut().apply(tx(&format!("goods {name}")).tx, &entries).unwrap();
    g.jobs.pack(tx(&name), who, "cold_medicine", at).unwrap();
    g.hear().unwrap();
    tl_jobs::crate_id(tx(&name).tx)
}

/// A job that asks for its crates to be strapped down hears of each one, once.
#[test]
fn strapping_down_a_jobs_crates_counts_each_once() {
    let mut g = open(&MemoryStorage::default(), 1).unwrap();
    deliver(&mut g).unwrap();
    g.jobs.offer_trials(true);
    g.stand(ANN, Pose { pos: DVec3::new(10.0, 0.0, 0.0), ..origin(1) }.out_of_frame(origin(1)));
    g.accept("blood", ANN, "courier_blood_run").unwrap();
    let stowed = |g: &Game| g.jobs.jobs_of(ANN).next().unwrap().progress.values().sum::<u32>();
    let boxes: Vec<EntityId> = g.work.crates().map(|(id, _)| id).collect();
    assert_eq!(boxes.len(), 2);
    let bay = |g: &Game, n: usize| g.aboard(ANN, [1.5, -1.5][n], -2.0, -1.8);
    for (n, id) in boxes.iter().enumerate() {
        g.stand(ANN, beside(&g.work.get(*id).unwrap().pose.clone()));
        g.take(&format!("up {n}"), ANN, *id).unwrap();
        g.stand(ANN, g.aboard(ANN, 0.0, -2.05, -2.0));
        // Loose on the deck is not enough.
        g.put(&format!("loose {n}"), ANN, g.aboard(ANN, 0.0, -2.05, -2.8), false).unwrap();
        assert_eq!(stowed(&g), n as u32);
        for again in 0..2 {
            g.take(&format!("lift {n} {again}"), ANN, *id).unwrap();
            g.put(&format!("strap {n} {again}"), ANN, bay(&g, n), true).unwrap();
            assert_eq!(stowed(&g), n as u32 + 1);
        }
    }
}

/// Corrin has two hangars alike. Goods with no job come out in the one their owner stands in.
#[test]
fn bought_goods_come_out_near_their_owner() {
    for (n, home) in [origin(0), origin(1)].into_iter().enumerate() {
        let mut g = open(&MemoryStorage::default(), 1).unwrap();
        g.stand(ANN, Pose { pos: DVec3::new(10.0, 0.0, 0.0), ..home }.out_of_frame(home));
        own_crate(&mut g, ANN, "corrin.hangar", n as u32);
        let c = g.the_crate().1;
        assert!(c.pose.into_frame(&home, c.pose.frame).pos.distance(DVec3::new(18.4, 0.0, 3.2)) < 0.01, "hangar {n}");
        g.check();
    }
}

#[test]
fn a_crate_swapped_from_hand_to_hand_changes_carrier() {
    let mut g = open(&MemoryStorage::default(), 1).unwrap();
    let item = own_crate(&mut g, ANN, "vantry.pad", 0);
    let (id, c) = g.the_crate();
    g.stand(ANN, beside(&c.pose));
    g.stand(BOB, beside(&c.pose));
    g.take("up", ANN, id).unwrap();
    g.jobs.vouch(ANN).unwrap();
    let mut t = tl_jobs::SwapTable::new(ANN, BOB);
    t.offer(ANN, 0, vec![item]).unwrap();
    for who in [ANN, BOB] {
        t.agree(who, t.rev()).unwrap();
    }
    g.jobs.swap(tx("swap"), &mut t).unwrap();
    g.hear().unwrap();
    assert_eq!((g.work.carried_by(ANN), g.work.carried_by(BOB)), (None, Some(id)));
    g.check();
}

/// Many crates wait at one site: each has its own spot, and still has it after a restart.
#[test]
fn waiting_crates_never_share_a_spot() {
    for site in ["corrin.hangar", "corrin.freight", "vantry.pad", "vantry.clinic"] {
        let disk = MemoryStorage::default();
        let mut g = open(&disk, 1).unwrap();
        for n in 0..24 {
            own_crate(&mut g, ANN, site, n);
        }
        let spots = |g: &Game| g.work.crates().map(|(_, c)| (c.item, c.pose)).collect::<BTreeMap<_, _>>().into_iter().collect::<Vec<_>>();
        let all = spots(&g);
        for (i, a) in all.iter().enumerate() {
            assert!(all[..i].iter().all(|b| a.1.pos.distance(b.1.pos) > 0.59), "{site}: {all:?}");
        }
        g.check();
        let records = g.work.records(&g.rest);
        g.jobs.ledger_mut().commit(tl_ledger::Batch { tx: TxId(9), entries: vec![], records }).unwrap();
        let after = spots(&open(&disk, 50).unwrap());
        assert!(after.iter().zip(&all).all(|(a, b)| a.0 == b.0 && a.1.pos.distance(b.1.pos) < 1e-6), "{site}");
    }
}

#[test]
fn a_hard_landing_is_saved_once() {
    let disk = MemoryStorage::default();
    // Most jobs with many crates come after an easier one. Nothing has been done here yet.
    let mut content = content();
    content.jobs.values_mut().for_each(|d| d.after = None);
    let many = content.jobs.iter().filter(|(_, d)| d.crates_at_step == 0 && (d.from == "corrin.hangar" || d.from == "corrin.freight")).max_by_key(|(_, d)| d.crates).unwrap().0.clone();
    let mut g = open_with(&disk, 1, content).unwrap();
    g.jobs.offer_all(true);
    g.accept("sign", ANN, &many).unwrap();
    let hits: Vec<_> = g.work.crates().map(|(_, c)| (c.item, 25.0)).collect();
    assert!(hits.len() > 1);
    let before = disk.commits();
    g.jobs.knock_all(&hits).unwrap();
    assert_eq!(disk.commits(), before + 1);
    g.hear().unwrap();
    assert_eq!(g.told.len(), hits.len());
}

#[test]
fn a_crate_let_go_of_at_a_wall_stays_in_the_room() {
    let (mut g, id) = holding(&MemoryStorage::default());
    let (min, max) = (DVec3::new(-2.4, -2.3, -16.4), DVec3::new(2.4, 0.1, -14.0)); // the airlock
    let mut n = 0;
    let mut tx = || {
        n += 1;
        Ctx::new(TxId(derive_id("wall", &[n])), NOW)
    };
    for (x, z, turn) in (-8..=8).flat_map(|x| (0..8).flat_map(move |z| (0..4).map(move |t| (x, z, t)))) {
        let feet = g.aboard(ANN, f64::from(x) * 0.29, -2.05, -16.3 + f64::from(z) * 0.3);
        g.stand(ANN, Pose { rot: DQuat::from_rotation_y(f64::from(turn) * std::f64::consts::FRAC_PI_2), ..feet });
        g.work.let_go(&mut g.jobs, &g.rest, tx(), ANN).unwrap();
        g.hear().unwrap();
        let at = g.the_crate().1.pose;
        assert!(at.pos.cmpge(min).all() && at.pos.cmple(max).all(), "{} let go of at {}", at.pos, feet.pos);
        g.stand(ANN, at);
        g.work.pick_up(&mut g.jobs, &g.rest, tx(), ANN, id).unwrap();
        g.hear().unwrap();
    }
}

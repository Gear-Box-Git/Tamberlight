//! Two crews of two fight raiders over a bad connection, on the real server.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path, time::{Duration, Instant}};
use tl_combat::{decode_all, encode, Ask, Side, Struck, Tell};
use tl_core::{msg::*, ship::PilotInput, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_net::{badlink::{BadLink, Quality}, *};
use tl_systems::Event;
use tl_server::{game::{Start, PILOT}, host::{Host, HostOptions}, preview::Preview};

const FIELD: DVec3 = DVec3::new(0.0, 30_000.0, -60_000.0);

struct Player {
    client: Client,
    clock: Option<InputClock>,
    /// The newest picture of everything in sight, and when it is from.
    seen: HashMap<EntityId, (Tick, EntityState)>,
    raiders: Vec<EntityId>,
    /// Raiders out of the fight. Nobody goes on shooting at a wreck.
    beaten: Vec<EntityId>,
    marked: Option<EntityId>,
    ship: Option<EntityId>,
    pilot: bool,
    lost: u32,
    reports: u32,
    fired: u32,
    hits: u32,
    paid: bool,
}

impl Player {
    fn frame(&mut self, dt: f64) {
        while let Some(e) = self.client.poll() {
            match e {
                ClientEvent::Connected { tick, rtt, .. } => self.clock = Some(InputClock::new(tick, rtt.as_secs_f64())),
                ClientEvent::Lost => self.lost += 1,
                ClientEvent::Ended(r) => panic!("ended: {r:?}"),
                ClientEvent::Snapshot { snap, margin, .. } => {
                    if let Some(c) = &mut self.clock {
                        c.feedback(snap.tick, margin);
                    }
                    for s in snap.entities {
                        self.seen.insert(s.id, (snap.tick, s));
                    }
                }
                ClientEvent::Message(ToClient::Despawn { id }) => drop(self.seen.remove(&id)),
                ClientEvent::Message(ToClient::Event(GameEvent::Paid { amount, .. })) => self.paid |= amount > 0,
                ClientEvent::Message(ToClient::Combat(b)) => for tell in decode_all(&b).expect("whatever the server says can be read") { match tell {
                    Tell::Contact(c) if c.side == Side::Raider && !self.raiders.contains(&c.ship) => self.raiders.push(c.ship),
                    Tell::Report(r) => {
                        self.reports += 1;
                        self.ship = Some(r.ship);
                    }
                    Tell::Contact(c) if c.running => self.beaten.push(c.ship),
                    Tell::Happened { ship, what: Event::Disabled | Event::Exploded } => self.beaten.push(ship),
                    // The nose gun is hardpoint 0 and the turret 1.
                    Tell::Fired(f) if Some(f.ship) == self.ship && (f.hardpoint == 0) == self.pilot => self.fired += 1,
                    Tell::Hit { ship, on: Struck::Shield | Struck::Armour | Struck::Hull, .. } if self.raiders.contains(&ship) => self.hits += 1,
                    _ => {}
                } },
                ClientEvent::Message(_) => {}
            }
        }
        // The pilot marks what they aim at, which brings both guns' aim together on it.
        // They stay on it until it is out of the fight: whoever changes to the nearest every few seconds
        // lets the first one's shields fill again.
        let lost = self.marked.is_none_or(|m| self.beaten.contains(&m) || !self.seen.contains_key(&m));
        if let Some(mark) = self.nearest().filter(|_| lost) {
            self.marked = Some(mark);
            if self.pilot {
                self.client.request(Action::Combat(encode(&Ask::Target(Some(mark)))));
            }
        }
        let Some(clock) = &mut self.clock else { return };
        let ticks: Vec<_> = clock.advance(dt).collect();
        for tick in ticks {
            let control = self.aim(tick).map_or(Control::None, Control::Pilot);
            self.client.send_input(InputFrame { tick, control });
        }
    }

    /// The nearest raider still in the fight.
    fn nearest(&self) -> Option<EntityId> {
        let (_, me) = self.seen.get(&self.ship?)?;
        let away = |id: &EntityId| self.seen.get(id).filter(|(_, s)| s.pose.frame == me.pose.frame).map(|(_, s)| s.pose.pos.distance(me.pose.pos));
        self.raiders.iter().filter(|r| !self.beaten.contains(r)).filter_map(|r| Some((r, away(r)?))).min_by(|a, b| a.1.total_cmp(&b.1)).map(|r| *r.0)
    }

    /// Aims at the raider they marked as it was last seen, as somebody at a screen would.
    fn aim(&self, now: Tick) -> Option<PilotInput> {
        let (then, me) = self.seen.get(&self.ship?)?;
        let (at, them) = self.seen.get(&self.marked?)?;
        // The game shows a player their own ship as it is now, and the others a little late.
        let since = now.0.saturating_sub(then.0) as f64 * TICK_DT;
        let rot = DQuat::from_scaled_axis(me.vel.angular * since) * me.pose.rot;
        let gap = them.pose.pos - me.pose.pos;
        let gap = gap + (them.vel.linear - me.vel.linear) * (gap.length() / 1100.0);
        let aim = (rot.inverse() * gap).normalize_or(DVec3::NEG_Z);
        let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, aim).to_axis_angle();
        let rotate = if self.pilot { (axis * angle * 1.5).clamp(DVec3::NEG_ONE, DVec3::ONE) } else { DVec3::ZERO };
        let seen = now.0.saturating_sub(at.0).min(255) as u8;
        Some(PilotInput { aim, trigger: 1, rotate, seen, ..Default::default() })
    }
}

#[test]
fn two_crews_beat_raiders_together_on_a_bad_connection() {
    let folder = std::env::temp_dir().join(format!("tl-battle-{:016x}", rand::random::<u64>()));
    let mut host = Host::start(HostOptions {
        history_days: None,
        slow_disk: std::time::Duration::ZERO,
        bind: ([127, 0, 0, 1], 0).into(),
        folder: folder.clone(),
        data: Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"),
        players: 8,
        shards: 1,
        start: Start::Seat,
        previews: [Preview::Combat].into(),
        kind: tl_server::save::Kind::Online,
    })
    .unwrap();
    let link = BadLink::start(host.net().local_addr().unwrap(), Quality::new(150, 15, 3.0)).unwrap();
    let ids: Vec<_> = (0..4).map(|_| Identity::generate().unwrap()).collect();
    let accounts: Vec<_> = ids.iter().map(|i| i.account()).collect();
    let mut players: Vec<_> = ids
        .into_iter()
        .enumerate()
        .map(|(i, id)| Player {
            client: Client::connect(ConnectOptions::new(link.addr().to_string(), format!("P{i}"), id)).unwrap(),
            clock: None, seen: HashMap::new(), raiders: vec![], beaten: vec![], marked: None, ship: None, pilot: i % 2 == 0,
            lost: 0, reports: 0, fired: 0, hits: 0, paid: false,
        })
        .collect();

    let (start, mut last, mut ticks) = (Instant::now(), Instant::now(), 0u32);
    let mut worst = Duration::ZERO;
    let mut placed = false;
    let world = tl_world::World::tamber();
    let mut next = 5_000_000;
    let won = loop {
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        players.iter_mut().for_each(|p| p.frame(dt));
        while f64::from(ticks) * TICK_DT < start.elapsed().as_secs_f64() {
            let t = Instant::now();
            host.tick();
            worst = worst.max(t.elapsed());
            ticks += 1;
        }
        if !placed && accounts.iter().all(|a| host.game().has(*a)) {
            placed = true;
            let field = Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: FIELD, rot: DQuat::IDENTITY };
            for crew in 0..2 {
                let (pilot, gunner) = (accounts[crew * 2], accounts[crew * 2 + 1]);
                let item = host.game().jobs().player(pilot).unwrap().first_ship;
                let ship = host.game().ship(item).unwrap().0;
                let s = host.game().ship_mut(item).unwrap();
                (s.pose, s.vel) = (Pose { pos: FIELD + DVec3::X * 150.0 * crew as f64, ..field }, Velocity::default());
                // The gunner leaves the ship they own and boards the other.
                host.game().request(gunner, tl_core::TxId(rand::random()), Action::LeaveSeat).unwrap();
                host.game().move_person(gunner, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 1.15, -16.5), rot: DQuat::IDENTITY });
                let sit = |point: &str| Action::Interact { target: ship, point: point.into() };
                host.game().request(gunner, tl_core::TxId(rand::random()), sit("seat_copilot")).unwrap();
                assert!(host.game().request(gunner, tl_core::TxId(rand::random()), sit(PILOT)).is_err(), "taken");
            }
            for (i, kind) in ["scrap", "wren"].into_iter().enumerate() {
                let at = Pose { pos: FIELD + DVec3::new(300.0 * i as f64, 80.0, -900.0), ..field };
                host.game().combat_mut().unwrap().raider(&world, kind, &at, Velocity::default(), &mut || { next += 1; EntityId(next) }).unwrap();
            }
        }
        let won = players.iter().all(|p| p.paid && p.fired > 3);
        if won || start.elapsed() > Duration::from_secs(90) {
            break won;
        }
        std::thread::sleep(Duration::from_millis(6));
    };
    for p in &players {
        println!("pilot {}: {} of their own shots seen, {} hits seen, {} reports, paid {}, dropped {}", p.pilot, p.fired, p.hits, p.reports, p.paid, p.lost);
        assert!(p.hits > 5 && p.reports > 20);
        assert_eq!(p.lost, 0);
    }
    println!("{:.0} s, slowest tick {worst:?}", start.elapsed().as_secs_f64());
    assert!(won, "everybody aboard fires and shares a bounty");
    host.stop();
    let _ = std::fs::remove_dir_all(folder);
}

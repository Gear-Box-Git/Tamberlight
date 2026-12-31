//! Where the client gets its world from: a server, or a small built-in demonstration.

use glam::{DQuat, DVec3};
use tl_core::msg::{EntityKind, EntityState, InputFrame, Request, Snapshot, ToClient};
use tl_core::person::{PersonVisible, Stance};
use tl_core::ship::{ShipOwn, ShipVisible};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, SNAPSHOT_HZ, TICK_DT, TICK_HZ};

pub enum Incoming {
    Message(ToClient),
    Snapshot(Snapshot),
    /// The link is finished. The text is for the player.
    Closed(String),
}

pub trait Link {
    fn send_input(&mut self, input: InputFrame);
    fn request(&mut self, request: Request);
    /// Called once per drawn frame with the seconds since the last call.
    fn poll(&mut self, dt: f64) -> Vec<Incoming>;
}

const SHIP: EntityId = EntityId(1);
const YOU: EntityId = EntityId(2);
const MARKER: EntityId = EntityId(3);
const LEG_SECONDS: f64 = 20.0;

/// One box flying to and fro between two points with the player sitting in it. No server needed.
#[derive(Default)]
pub struct Demo {
    started: bool,
    time: f64,
    tick: u64,
    acked: Tick,
    out: Vec<Incoming>,
}

impl Demo {
    fn ship(t: f64) -> (Pose, Velocity) {
        let (from, to) = (DVec3::new(-200.0, 20.0, 0.0), DVec3::new(200.0, 60.0, -300.0));
        let w = std::f64::consts::PI / LEG_SECONDS;
        let along = 0.5 - 0.5 * (w * t).cos();
        let speed = 0.5 * w * (w * t).sin();
        let rot = DQuat::from_rotation_arc(DVec3::NEG_Z, (to - from).normalize());
        (Pose { frame: FrameId::System, pos: from.lerp(to, along), rot }, Velocity { linear: (to - from) * speed, angular: DVec3::ZERO })
    }

    fn states(tick: u64) -> Vec<EntityState> {
        let (pose, vel) = Self::ship(tick as f64 * TICK_DT);
        let seat = Pose { frame: FrameId::Interior(SHIP), pos: DVec3::new(0.0, 0.5, -3.0), rot: DQuat::IDENTITY };
        let still = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        let seated = PersonVisible { stance: Stance::Seated, ..Default::default() };
        vec![
            EntityState { id: SHIP, pose, vel, ship: Some(ShipVisible { throttle: 0.5, ..Default::default() }), person: None },
            EntityState { id: YOU, pose: seat, vel: Velocity::default(), ship: None, person: Some(seated) },
            EntityState { id: MARKER, pose: still, vel: Velocity::default(), ship: None, person: None },
        ]
    }

    fn start(&mut self) {
        self.started = true;
        self.out.push(Incoming::Message(ToClient::Welcome { you: YOU, tick: Tick(0) }));
        for s in Self::states(0) {
            let kind = match s.id {
                SHIP => EntityKind::Ship { model: "tern".into() },
                YOU => EntityKind::Person { name: "You".into() },
                _ => EntityKind::Crate { good: "marker".into() },
            };
            self.out.push(Incoming::Message(ToClient::Spawn { id: s.id, item: None, kind, pose: s.pose }));
        }
    }
}

impl Link for Demo {
    fn send_input(&mut self, input: InputFrame) {
        self.acked = input.tick;
    }

    fn request(&mut self, request: Request) {
        self.out.push(Incoming::Message(ToClient::Reply { seq: request.seq, result: Ok(()) }));
    }

    fn poll(&mut self, dt: f64) -> Vec<Incoming> {
        if !self.started {
            self.start();
        }
        self.time += dt;
        while (self.tick + 1) as f64 * TICK_DT <= self.time {
            self.tick += 1;
            if self.tick.is_multiple_of(u64::from(TICK_HZ / SNAPSHOT_HZ)) {
                self.out.push(Incoming::Snapshot(Snapshot {
                    tick: Tick(self.tick),
                    acked_input: self.acked,
                    entities: Self::states(self.tick),
                    own_ship: Some(ShipOwn { fuel: 900.0, fuel_max: 1200.0, reserve: 60.0, heat: 0.2, stalling: false }),
                    own_person: None,
                }));
            }
        }
        std::mem::take(&mut self.out)
    }
}

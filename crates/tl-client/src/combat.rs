//! Ship combat as the player sees it: what the crew's reports say, who is a raider, where to aim,
//! and which bursts to draw. No Godot here. Silent for good on a server with combat switched off.

use crate::{engineering, view::View};
use glam::DVec3;
use serde_json::{json, Value};
use std::collections::HashMap;
use tl_combat::{decode_all, time_to_meet, Contact, Report, Side, Tell};
use tl_core::{msg::ToClient, ship::PilotInput, EntityId, Pose, Tick, TICK_DT};
use tl_systems::{ShieldNow, ShieldOut,
    crew::fix_here,
    guns::{stats, Catalogue, GunStats},
    parts::Consumer,
    spec::{Gun, Hardpoint, Mount, Plate, Preset},
    Damage, HullJob, Job, PartKind, Person, Role, Status, Systems, SystemsSpec,
};

/// Most ticks the server will wind back for a shot. The same as in `tl-net`.
const MOST_SEEN: f64 = 9.0;
/// How far beyond its own reach a gun in the nose still tries for a marked ship, radians.
const REACH: f64 = 0.02;
/// Turrets nobody has spoken of for this long are unmanned, seconds.
const STALE: f64 = 1.0;
/// The clamps reach this far from hull to hull, metres. A little less than the server allows.
const CLAMPS: f64 = 70.0;
/// And this is how fast the ships may pass each other, m/s. Again a little less.
const SLOW: f64 = 25.0;

#[derive(Default)]
pub struct Combat {
    contacts: HashMap<EntityId, Contact>,
    report: Option<Report>,
    specs: HashMap<String, Option<SystemsSpec>>,
    /// The layout of ships with other guns than their model's.
    fitted: HashMap<EntityId, SystemsSpec>,
    /// Ship model by entity, from its spawn.
    models: HashMap<EntityId, String>,
    /// Where each gun of a ship points, ship axes.
    aims: HashMap<EntityId, (f64, Vec<[f32; 3]>)>,
    /// Beaten raiders that players have had on their clamps, and which ship has each now.
    prizes: HashMap<EntityId, Option<EntityId>>,
    /// Where each pirate net we know of is.
    pub nets: HashMap<EntityId, Pose>,
    /// Seconds since the start, for telling old news.
    now: f64,
}

/// A gun this player has their hands on.
struct Mine {
    hardpoint: usize,
    gun: GunStats,
}

impl Combat {
    /// What scripts should hear of it, in order.
    pub fn hear(&mut self, m: &ToClient) -> Vec<Value> {
        match m {
            ToClient::Welcome { .. } => *self = Self::default(),
            ToClient::Spawn { id, kind: tl_core::msg::EntityKind::Ship { model }, .. } => {
                self.specs.entry(model.clone()).or_insert_with(|| SystemsSpec::named(model));
                self.models.insert(*id, model.clone());
            }
            ToClient::Despawn { id } => {
                self.contacts.remove(id);
                self.models.remove(id);
                self.aims.remove(id);
                self.fitted.remove(id);
                self.prizes.remove(id);
            }
            ToClient::Combat(bytes) => return decode_all(bytes).unwrap_or_default().into_iter().filter_map(|t| self.told(t)).collect(),
            _ => {}
        }
        Vec::new()
    }

    fn told(&mut self, t: Tell) -> Option<Value> {
        Some(match t {
            Tell::Contact(c) => {
                let id = c.ship;
                self.fit(id, &c.guns);
                self.contacts.insert(id, c);
                self.look(id)?
            }
            Tell::Report(r) => {
                let guns: Vec<_> = r.systems.mounts.iter().map(|m| m.gun.clone()).collect();
                self.fit(r.ship, &guns);
                self.report = Some(*r);
                return None;
            }
            Tell::Aims { ship, aims } => {
                self.aims.insert(ship, (self.now, aims));
                return None;
            }
            Tell::Fired(f) => {
                let point = self.spec(f.ship)?.hardpoints.get(usize::from(f.hardpoint))?;
                let gun = stats(point)?;
                let ways: Vec<_> = (0..f.rounds).map(|i| vec3(f.direction(i, gun.spread))).collect();
                json!({
                    "type": "Fired", "ship": f.ship.0, "gun": point.name, "kind": kind(gun.kind), "at": vec3(point.at), "ways": ways,
                    "speed": gun.speed, "range": gun.range, "size": (gun.damage / 30.0).sqrt().clamp(0.4, 3.0),
                })
            }
            Tell::Hit { ship, at, kind: k, on, damage } => {
                json!({ "type": "Hit", "ship": ship.0, "at": { "Vector3": at }, "kind": kind(k), "on": format!("{on:?}"), "damage": damage })
            }
            Tell::Happened { ship, what } => {
                use tl_systems::Event as E;
                let status = match what {
                    E::Disabled => Some(Status::Disabled),
                    E::Exploded => Some(Status::Destroyed),
                    E::Revived => Some(Status::Working),
                    _ => None,
                };
                if let (Some(s), Some(c)) = (status, self.contacts.get_mut(&ship)) {
                    c.status = s;
                }
                let room = |i: usize| self.spec(ship).and_then(|s| Some(room_words(&s.rooms.get(i)?.name))).unwrap_or_default();
                let (text, tone) = match &what {
                    E::FuseBlew(k) => (format!("Fuse blown: {}", part(*k)), "attention"),
                    E::PartHurt(k) => (format!("Damaged: {}", part(*k)), "attention"),
                    E::PartDied(k) => (format!("Broken: {}", part(*k)), "danger"),
                    E::FireStarted { room: r } => (format!("Fire in the {}", room(*r)), "danger"),
                    E::FireOut { room: r } => (format!("Fire out in the {}", room(*r)), "good"),
                    E::Holed { room: r } => (format!("Hole in the {}", room(*r)), "danger"),
                    E::ShieldDown { side } => (format!("{} shield down", SIDES.get(*side).unwrap_or(&"One")), "danger"),
                    E::PlateLost { .. } => ("Armour plate gone".into(), "attention"),
                    E::FlapJammed { right } => (format!("{} flap jammed", if *right { "Right" } else { "Left" }), "attention"),
                    E::ReactorRunaway => ("Reactor running away. Shut it down".into(), "danger"),
                    E::Disabled => ("Dead in space. Brace the hull or ask for a tow".into(), "danger"),
                    E::Revived => ("She flies again".into(), "good"),
                    E::Exploded | E::PersonHit { .. } => (String::new(), ""),
                    E::Done { job, .. } => (format!("Done: {}", job_words(*job).to_lowercase()), "good"),
                };
                let name = format!("{what:?}");
                let name = name.split([' ', '(', '{']).next().unwrap_or_default();
                json!({ "type": "Happened", "ship": ship.0, "what": name, "text": text, "tone": tone })
            }
            Tell::Decoy { ship, kind } => json!({ "type": "Decoy", "ship": ship.0, "kind": format!("{kind:?}") }),
            Tell::Look { ship, look: l } => {
                let c = self.contacts.get_mut(&ship)?;
                c.look = l;
                self.look(ship)?
            }
            Tell::Says { ship, text } => json!({ "type": "Says", "ship": ship.0, "who": self.contacts.get(&ship)?.name, "text": text }),
            Tell::Runs { ship } => {
                self.contacts.get_mut(&ship)?.running = true;
                return None;
            }
            Tell::Away { name, share } => json!({ "type": "Away", "text": format!("{name} got away. {share} credits for seeing her off"), "tone": "good" }),
            Tell::Sold { name, share } => json!({ "type": "Sold", "text": format!("The harbour has bought {name}. {share} credits for each of you"), "tone": "good" }),
            Tell::Workshop(d) => json!({ "type": "Workshop", "price": d.as_ref().map(|d| d.quote.price), "left": d.and_then(|d| d.left) }),
            Tell::Prize { ship, held, taken, locked } => {
                let c = self.contacts.get(&ship)?;
                // Where the clamps go: round the door of each, a pair for each corner.
                let model = |id: &EntityId| self.models.get(id).and_then(|m| Some((m.as_str(), tl_sim::cabin::ship_spec(m)?)));
                let grip = |model: &str, door: &str| {
                    let cabin = tl_sim::cabin::cabin(model)?;
                    let door = cabin.door(door)?;
                    let out = cabin.way_out(door)?.out.with_y(0.0).normalize();
                    let (side, up) = (out.cross(DVec3::Y) * (door.size[0] * 0.5 + 0.45), DVec3::Y * (door.size[1] * 0.5 + 0.1));
                    Some([(1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)].map(|(a, b)| door.middle() - out * 0.25 + side * a + up * b))
                };
                let arms = held.as_ref().and_then(|by| {
                    let (a, b) = (model(by)?, model(&ship)?);
                    let how = tl_sim::alongside(a, b)?;
                    let (ours, theirs) = (grip(a.0, how.ours)?, grip(b.0, how.theirs)?);
                    // Face to face, so left is right.
                    let arms = [(0, 1), (1, 0), (2, 3), (3, 2)].map(|(i, j)| json!([vec3(ours[i]), vec3(theirs[j])]));
                    let room = tl_sim::cabin::cabin(a.0)?.door(how.ours)?.joins.iter().find(|r| *r != "outside")?.replace('_', " ");
                    Some((arms, room))
                });
                let (arms, room) = arms.unzip();
                let news = json!({ "type": "Prize", "ship": ship.0, "name": c.name, "held": held.map(|h| h.0), "taken": taken, "locked": locked, "arms": arms, "room": room });
                self.prizes.insert(ship, held);
                news
            }
            Tell::Net { id, at, mine, cut } => {
                self.nets.insert(id, at);
                json!({ "type": "Net", "id": id.0, "mine": mine, "cut": cut })
            }
            Tell::NetGone { id } => {
                self.nets.remove(&id);
                json!({ "type": "NetGone", "id": id.0 })
            }
            Tell::Netted { ship, .. } => {
                let ours = self.report.as_ref().is_some_and(|r| r.ship == ship);
                let text = if ours { "A pirate net has stopped you. Fly clear of it, or cut it at its hub" } else { "A ship has run into your net" };
                json!({ "type": "Netted", "ship": ship.0, "text": text, "tone": if ours { "danger" } else { "good" } })
            }
            Tell::RoundNet { ship } => json!({ "type": "RoundNet", "ship": ship.0, "text": "A pirate net lies on the way. Your course goes round it", "tone": "attention" }),
            Tell::MissileGone { id, burst } => json!({ "type": "MissileGone", "id": id.0, "burst": burst }),
        })
    }

    /// How hurt a ship looks. Each mark sits on the box round her, `out` is away from her there, `deep`
    /// is how far in the hull can be, and `size` is metres across.
    fn look(&self, ship: EntityId) -> Option<Value> {
        let (l, spec) = (&self.contacts.get(&ship)?.look, self.spec(ship)?);
        let half = spec.half;
        let mark = |m: &tl_combat::Mark| {
            let part = DVec3::from(m.at.map(f64::from)) / 127.0;
            let axis = (0..3).max_by(|a, b| part[*a].abs().total_cmp(&part[*b].abs())).unwrap_or(0);
            let out = DVec3::AXES[axis] * part[axis].signum();
            json!({ "at": vec3(part * half), "out": vec3(out), "deep": half[axis], "size": f64::from(m.size) / 10.0 })
        };
        let marks: Vec<_> = l.marks.iter().map(mark).collect();
        let bare = spec.plates.iter().enumerate().filter(|(i, _)| l.bare >> i & 1 == 1).map(|(_, p)| bare_place(p, spec));
        let mend = HullJob::ALL.into_iter().enumerate().filter(|(i, _)| l.mend >> i & 1 == 1).filter_map(|(_, o)| {
            let (at, half, reach) = o.place(spec)?;
            let text = if o == HullJob::LayTiles { "Lay new heat tiles" } else { "Free the jammed flap" };
            Some(json!({ "point": o.name(), "at": vec3(at), "half": vec3(half), "reach": reach, "text": text }))
        });
        Some(json!({ "type": "Look", "ship": ship.0, "hull": f64::from(l.hull) / 100.0, "marks": marks, "bare": bare.collect::<Vec<_>>(), "mend": mend.collect::<Vec<_>>() }))
    }

    /// Puts the guns a ship really has into her layout. None at all are those of her model.
    fn fit(&mut self, ship: EntityId, guns: &[Option<Gun>]) {
        let Some(stock) = self.models.get(&ship).and_then(|m| self.specs.get(m)?.as_ref()) else { return };
        if guns.len() != stock.hardpoints.len() || stock.hardpoints.iter().map(|h| &h.fitted).eq(guns) {
            self.fitted.remove(&ship);
        } else if !self.fitted.get(&ship).is_some_and(|s| s.hardpoints.iter().map(|h| &h.fitted).eq(guns)) {
            let mut own = stock.clone();
            own.hardpoints.iter_mut().zip(guns).for_each(|(h, g)| h.fitted.clone_from(g));
            self.fitted.insert(ship, own);
        }
    }

    /// What the dock sells for the ship this player is in, or nothing away from one.
    pub fn offers(&self, view: &View, you: EntityId) -> Value {
        let Some((r, spec)) = self.aboard(view, you).filter(|(r, _)| r.docked.is_some()) else { return Value::Null };
        engineering::offers(&r.systems, spec)
    }

    /// How that ship flies as she is, or with `what` changed.
    pub fn flies(&self, view: &View, you: EntityId, what: Option<tl_systems::Refit>) -> Value {
        let Some((r, spec)) = self.aboard(view, you) else { return Value::Null };
        let model = self.models.get(&r.ship).map_or("", String::as_str);
        engineering::flies(&r.systems, spec, model, what).unwrap_or(Value::Null)
    }

    fn spec(&self, ship: EntityId) -> Option<&SystemsSpec> {
        if let Some(own) = self.fitted.get(&ship) {
            return Some(own);
        }
        self.specs.get(self.models.get(&ship)?)?.as_ref()
    }

    /// The report on the ship this person is in, with its layout.
    fn aboard(&self, view: &View, you: EntityId) -> Option<(&Report, &SystemsSpec)> {
        let r = self.report.as_ref()?;
        let tl_core::FrameId::Interior(ship) = view.latest(you)?.pose.frame else { return None };
        (r.ship == ship).then_some((r, self.spec(ship)?))
    }

    /// The first of the guns this player works. The others turn with it.
    fn mine(&self, view: &View, you: EntityId) -> Option<(Mine, Role)> {
        let (r, spec) = self.aboard(view, you)?;
        let me = r.systems.person(you)?;
        let seat = me.seat()?;
        let role = spec.seats.get(seat)?.role;
        let hardpoint = (0..spec.hardpoints.len()).find(|i| works(&spec.hardpoints[*i], *i, me, seat, role))?;
        Some((Mine { hardpoint, gun: stats(&spec.hardpoints[hardpoint])? }, role))
    }

    /// Whether this player works a turret from where they sit, so their hands go to the gun.
    pub fn gunning(&self, view: &View, you: EntityId) -> bool {
        self.mine(view, you).is_some_and(|(_, role)| role != Role::Pilot)
    }

    /// Where to shoot to hit a ship, measured from another in its frame: the gap once the round
    /// has crossed it, and the distance now.
    fn lead(&self, view: &View, me: EntityId, them: EntityId, speed: f64) -> Option<(DVec3, f64)> {
        let (a, b) = (view.pose(me)?, view.pose(them)?);
        let gap = view.seen_from(b, a.frame)?.pos - a.pos;
        let drift = view.drift(me, them);
        Some((gap + drift * time_to_meet(gap, drift, speed), gap.length()))
    }

    /// The controls to send for `tick`: how old the picture they were chosen on is, and, for the
    /// pilot, the guns in the nose leaning towards the marked ship as far as they can turn.
    pub fn aimed(&self, view: &View, you: Option<EntityId>, input: PilotInput, tick: Tick) -> PilotInput {
        let mut p = input;
        p.seen = (tick.0 as f64 - view.now() / TICK_DT).round().clamp(0.0, MOST_SEEN) as u8;
        let Some(you) = you else { return p };
        let Some((mine, Role::Pilot)) = self.mine(view, you) else { return p };
        p.aim = DVec3::NEG_Z;
        let lean = || {
            let (r, spec) = self.aboard(view, you)?;
            let (lead, _) = self.lead(view, r.ship, r.target?, mine.gun.speed)?;
            let way = view.pose(r.ship)?.rot.inverse() * lead;
            let point = &spec.hardpoints[mine.hardpoint];
            (way.angle_between(point.facing) < point.arc + REACH).then_some(way.normalize_or(DVec3::NEG_Z))
        };
        if let Some(way) = lean() {
            p.aim = way;
        }
        p
    }

    /// Where a ship of this name is now, if one is in sight within a kilometre of `at`. A job says where
    /// its ship is only once a second.
    pub fn live(&self, view: &View, name: &str, at: DVec3) -> Option<DVec3> {
        let all = self.contacts.values().filter(|c| c.name == name).filter_map(|c| Some(view.drawn(c.ship)?.0));
        all.filter(|p| p.distance(at) < 1_000.0).min_by(|a, b| a.distance(at).total_cmp(&b.distance(at)))
    }

    /// Adds `combat` and what the reports know about the ship to the interface's state.
    pub fn show(&self, view: &View, you: EntityId, into: &mut Value) {
        let Some((r, spec)) = self.aboard(view, you) else { return };
        let s = &r.systems;
        let me = s.person(you);
        let role = me.and_then(|p| p.seat()).map(|i| spec.seats[i].role);
        let mine = self.mine(view, you);
        let speed = mine.as_ref().map_or(1_100.0, |m| m.0.gun.speed);
        let turret = mine.as_ref().filter(|(_, role)| *role != Role::Pilot).map(|(m, _)| m.hardpoint);

        let mut contacts: Vec<Value> = Vec::new();
        for c in self.contacts.values().filter(|c| c.ship != r.ship) {
            let (Some((lead, far)), Some(pose), Some(at)) = (self.lead(view, r.ship, c.ship, speed), view.pose(r.ship), view.drawn(c.ship)) else { continue };
            let aim = view.draw_pose(Pose { pos: pose.pos + lead, ..pose });
            let way = pose.rot.inverse() * lead;
            contacts.push(json!({
                "id": c.ship.0, "name": c.name, "raider": c.side == Side::Raider, "wanted": c.side == Side::Wanted, "patrol": c.side == Side::Patrol, "trader": c.side == Side::Trader, "prize": c.side == Side::Prize, "status": format!("{:?}", c.status), "running": c.running, "far": far,
                "position": vec3(at.0), "lead": aim.map(|a| vec3(a.0)), "off": way.angle_between(DVec3::NEG_Z), "x": way.x, "y": -way.z,
                "in_range": mine.as_ref().is_some_and(|m| far < m.0.gun.range),
            }));
        }
        contacts.sort_by(|a, b| a["far"].as_f64().unwrap_or(0.0).total_cmp(&b["far"].as_f64().unwrap_or(0.0)));

        let guns: Vec<_> = spec
            .hardpoints
            .iter()
            .zip(&s.guns)
            .enumerate()
            .filter_map(|(i, (h, g))| {
                let stat = stats(h)?;
                let mine = me.is_some_and(|p| p.seat().is_some_and(|seat| works(h, i, p, seat, spec.seats[seat].role)));
                let most = stat.rounds;
                Some(json!({
                    "name": h.name, "model": h.fitted.as_ref()?.model, "kind": kind(stat.kind), "rounds": (most > 0).then_some(g.rounds), "most": most,
                    "heat": g.heat, "hot": g.locked, "mine": mine, "aim": vec3(g.aim), "at": vec3(h.at), "range": stat.range,
                    "crew": match h.mount { Mount::Crewed(seat) => s.seat_manned(seat), Mount::Remote => s.people.iter().any(|p| p.turret() == Some(i)), _ => true },
                }))
            })
            .collect();

        let room = me.map(|p| p.room);
        // A loader works the tubes in their own room without getting up.
        let load = s.tubes.iter().zip(&spec.tubes).position(|(t, at)| {
            role == Some(Role::Loader) && Some(at.room) == room && !t.loaded && t.spares > 0 && me.is_some_and(|p| p.task().is_none())
        });
        let free = |job| !s.people.iter().any(|p| p.id != you && Some(p.room) == room && p.task().is_some_and(|t| t.0 == job));
        // What needs doing in this room, worst first, and whether it is within reach. An engineer at the
        // fuses can still swap them; any other seat has to be left first.
        let feet = view.latest(you).map(|e| e.pose.pos);
        let near = |job: Job| feet.is_some_and(|at| job.in_reach(spec, at, role.is_some(), 0.0));
        let jobs: Vec<_> = room
            .into_iter()
            .flat_map(|here| fix_here(s, spec, here))
            .filter(|f| free(f.job) && matches!(role, None | Some(Role::Engineer)))
            .collect();
        let fix = jobs.iter().find(|f| near(f.job) && (role.is_none() || matches!(f.job, Job::SwapFuse(_))));
        // One mark for each part that needs work, with its worst job.
        let mut repairs: Vec<Value> = Vec::new();
        for k in PartKind::ALL {
            if let Some(f) = jobs.iter().find(|f| f.job.part() == Some(k)) {
                let bay = spec.bay(k);
                repairs.push(json!({ "at": vec3(bay.at), "reach": bay.reach, "near": near(f.job), "text": job_words(f.job), "order": job_order(f.job) }));
            }
        }
        let missile = s.racks.iter().zip(&spec.racks).find(|(n, _)| **n > 0).map(|(_, r)| r.missile.as_str());
        let incoming: Vec<_> = r
            .incoming
            .iter()
            .map(|m| {
                let answer = Catalogue::builtin().missile(&m.model).map(|m| format!("{:?}", m.lock.answer()));
                json!({ "id": m.id.0, "far": m.far, "model": m.model, "answer": answer, "position": view.drawn(m.id).map(|p| vec3(p.0)) })
            })
            .collect();
        let used: u32 = s.blocks.iter().map(|b| u32::from(*b)).sum();
        let rooms: Vec<_> = spec
            .rooms
            .iter()
            .zip(&s.rooms)
            .enumerate()
            .map(|(i, (at, now))| {
                let people = s.people.iter().filter(|p| p.room == i).count();
                json!({ "name": room_words(&at.name), "at": vec3(at.at), "half": vec3(at.half), "fire": now.fire, "air": now.air, "smoke": now.smoke, "breach": now.breach > 0.0, "vent": now.venting, "people": people, "here": room == Some(i) })
            })
            .collect();
        let parts: Vec<_> = PartKind::ALL
            .iter()
            .map(|k| {
                let p = s.part(*k);
                let bay = spec.bay(*k);
                let mut note = Vec::new();
                if p.good_fuses() < tl_systems::state::FUSES {
                    note.push(format!("{} of {} fuses", p.good_fuses(), tl_systems::state::FUSES));
                }
                if p.patched {
                    note.push("patched".into());
                }
                if p.temp > HOT {
                    note.push("hot".into());
                }
                json!({ "name": part(*k), "state": p.health.min(p.fuse_share()), "health": p.health, "patched": p.patched, "note": note.join(", "), "at": vec3(bay.at), "room": bay.room })
            })
            .collect();
        let power: Vec<_> = Consumer::ALL
            .iter()
            .map(|c| {
                let i = *c as usize;
                json!({ "id": format!("{c:?}"), "name": consumer(*c), "blocks": s.blocks[i], "normal": spec.power.normal[i], "most": spec.power.most[i] })
            })
            .collect();
        let shield: Vec<_> = s.shield.sides.iter().map(|x| x / spec.shield.strength.max(1.0)).collect();

        // The same words on every screen: how each side is, and one line for the pilot about the worst of them.
        let sides: Vec<_> = (0..shield.len()).map(|i| s.shield_now(spec, i)).collect();
        let worst = sides.iter().copied().max_by_key(|n| matter(*n)).unwrap_or(ShieldNow::Full);
        let shield_note = shield_words(worst, s, spec).map(|(text, tone)| json!({ "text": text, "tone": tone }));
        into["ship"]["shield_note"] = json!(shield_note);

        into["ship"]["parts"] = parts.iter().map(|p| json!({ "name": p["name"], "state": p["state"], "note": p["note"] })).collect();
        into["ship"]["power"] = json!({ "used": used, "total": s.limit(spec) });
        into["ship"]["hull"] = json!((s.hull / spec.hull).clamp(0.0, 1.0));
        into["ship"]["shield"] = json!(shield.iter().sum::<f64>() / shield.len().max(1) as f64);
        into["radar_range"] = radar_range(contacts.first().and_then(|c| c["far"].as_f64())).into();
        into["radar"] = contacts
            .iter()
            .map(|c| json!({ "name": c["name"], "tone": if c["raider"] == true { "danger" } else { "" }, "x": c["x"], "y": c["y"] }))
            .collect();
        if turret.is_some() {
            into["context"] = "gunner".into();
        }
        // What the pilot's clamps would do now.
        let holding = self.prizes.iter().any(|(id, by)| *by == Some(r.ship) || *id == r.ship && by.is_some());
        let near = |id: EntityId| {
            self.contacts.get(&id).filter(|c| matches!(c.side, Side::Raider | Side::Prize | Side::Wanted) && c.status == Status::Disabled)?;
            let far = self.lead(view, r.ship, id, speed)?.1;
            let drift = view.drift(r.ship, id).length();
            let long = |s: &SystemsSpec| s.half.length();
            Some((far < long(spec) + long(self.spec(id)?) + CLAMPS, drift))
        };
        let beaten = r.target.and_then(near);
        let clamp = match beaten {
            _ if holding => Some("held"),
            Some((true, drift)) if drift > SLOW => Some("fast"),
            Some((true, _)) => Some("ready"),
            Some((false, _)) => Some("far"),
            None => None,
        };
        let eye = turret.map(|t| json!({ "at": vec3(spec.hardpoints[t].at), "up": vec3(spec.hardpoints[t].facing), "gun": spec.hardpoints[t].name }));
        let preset = [Preset::Fight, Preset::Run, Preset::Work, Preset::Hide].iter().find(|p| s.blocks == spec.power.preset(**p)).map(|p| format!("{p:?}"));
        into["combat"] = json!({
            "ship": r.ship.0,
            "role": role.map(|r| format!("{r:?}")),
            "turret": turret,
            "eye": eye,
            "held": r.held,
            "lock": r.lock,
            "target": r.target.map(|t| t.0),
            "contacts": contacts,
            "incoming": incoming,
            "guns": guns,
            "missiles": s.racks.iter().sum::<u16>(),
            "missile": missile,
            "torpedo": spec.tubes.first().map(|t| t.torpedo.as_str()),
            "tubes": s.tubes.iter().filter(|t| t.loaded).count(),
            "spares": s.tubes.iter().map(|t| t.spares).sum::<u16>(),
            "tube_lock": r.tube_lock,
            "load": load,
            "next_turret": me.and_then(|p| next_turret(s, spec, p)),
            "decoys": { "Flare": s.decoys[0], "Chaff": s.decoys[1], "Blinder": s.decoys[2] },
            "shield": shield,
            "shield_now": sides.iter().map(|n| side_words(*n)).collect::<Vec<_>>(),
            "shield_note": shield_note,
            "hull": s.hull / spec.hull,
            "status": format!("{:?}", s.status(spec)),
            "power": power,
            "preset": preset,
            "engineer": s.manned(spec, Role::Engineer),
            "spare": s.limit(spec).saturating_sub(used),
            "parts": parts,
            "rooms": rooms,
            "half": vec3(spec.half),
            "stores": { "fuses": s.stores.fuses, "patches": s.stores.patches },
            "runaway": s.runaway,
            "fix": fix.map(|f| job_words(f.job)),
            "doing": me.and_then(|p| p.task()).map(|(j, left)| json!({ "text": job_words(j), "left": left })),
            "docked": r.docked.map(|d| json!({ "price": d.quote.price, "seconds": d.quote.seconds, "left": d.left })),
        });
        // More than one `json!` can hold.
        into["combat"]["clamp"] = json!(clamp);
        // How fast a beaten raider and this ship pass each other, m/s.
        into["combat"]["clamp_drift"] = json!(beaten.map(|b| b.1));
        into["combat"]["clamp_slow"] = json!(SLOW);
        into["combat"]["repairs"] = repairs.into();
        engineering::show(s, spec, r.ship, you, feet, &mut into["combat"]);
    }

    pub fn advance(&mut self, dt: f64) {
        self.now += dt;
        self.aims.retain(|_, (heard, _)| self.now - *heard < STALE);
    }

    /// Where each manned turret of a ship points, by its name in the ship's layout, ship axes.
    pub fn turrets(&self, ship: EntityId) -> Vec<(&str, [f32; 3])> {
        let (Some((_, aims)), Some(spec)) = (self.aims.get(&ship), self.spec(ship)) else { return Vec::new() };
        let turrets = spec.hardpoints.iter().zip(aims).filter(|(h, a)| h.mount.is_turret() && **a != [0.0; 3]);
        turrets.map(|(h, a)| (h.name.as_str(), *a)).collect()
    }
}

/// Where a lost plate has been: its middle on the box round the ship, and how far it reached across
/// her and along her, metres.
fn bare_place(p: &Plate, spec: &SystemsSpec) -> Value {
    let part = p.at / spec.half;
    let axis = (0..3).max_by(|a, b| part[*a].abs().total_cmp(&part[*b].abs())).unwrap_or(0);
    let out = DVec3::AXES[axis] * part[axis].signum();
    let gap = |q: &Plate| ((q.at - p.at).z.abs() > 0.1 && (q.at - p.at).with_z(0.0).length() < 0.1).then(|| q.at.distance(p.at));
    let next = spec.plates.iter().filter_map(gap).fold(f64::INFINITY, f64::min);
    let (wide, long) = match axis {
        0 => (spec.half.y, next.min(spec.half.z)),
        1 => (spec.half.x, next.min(spec.half.z)),
        _ => (spec.half.y, spec.half.x),
    };
    json!({ "at": vec3(p.at), "out": vec3(out), "deep": spec.half[axis], "wide": (wide * 1.2).clamp(1.0, 9.0), "long": (long * 0.6).clamp(1.5, 12.0) })
}

/// Whether somebody in `seat` works that gun.
fn works(h: &Hardpoint, i: usize, me: &Person, seat: usize, role: Role) -> bool {
    match h.mount {
        Mount::Fixed | Mount::Swivel => role == Role::Pilot,
        Mount::Crewed(s) => s == seat,
        Mount::Remote => me.turret() == Some(i),
        Mount::PointDefence => false,
    }
}

/// What the button for changing turrets asks for: the next free one, and after the last, to let go.
/// A gunner goes round again instead. `None` where there is nothing to change to.
fn next_turret(s: &Systems, spec: &SystemsSpec, me: &Person) -> Option<Value> {
    let seat = me.seat()?;
    let role = spec.seats[seat].role;
    if role == Role::Pilot || spec.hardpoints.iter().any(|h| h.mount == Mount::Crewed(seat)) {
        return None;
    }
    let free = |i: &usize| spec.hardpoints[*i].mount == Mount::Remote && !s.people.iter().any(|p| p.turret() == Some(*i));
    let from = me.turret().map_or(0, |t| t + 1);
    let next = (from..spec.hardpoints.len()).find(free);
    let next = next.or_else(|| (0..from).find(free).filter(|_| role == Role::Gunner));
    match (next, me.turret()) {
        (Some(i), _) => Some(json!({ "order": i, "name": spec.hardpoints[i].name })),
        (None, Some(_)) if role != Role::Gunner => Some(json!({ "order": null, "name": null })),
        _ => None,
    }
}

const SIDES: [&str; 4] = ["Front", "Back", "Left", "Right"];

/// Which side of the shield to speak of first.
fn matter(n: ShieldNow) -> u8 {
    match n {
        ShieldNow::Full => 0,
        ShieldNow::Held => 1,
        ShieldNow::Charging { .. } => 2,
        ShieldNow::Down { .. } => 3,
        ShieldNow::Out(_) => 4,
    }
}

/// What follows the name of a side.
fn side_words(n: ShieldNow) -> String {
    match n {
        ShieldNow::Full | ShieldNow::Held => String::new(),
        ShieldNow::Charging { .. } => "charging".into(),
        ShieldNow::Down { seconds } => format!("back in {:.0} s", seconds.ceil()),
        ShieldNow::Out(_) => "not charging".into(),
    }
}

/// What the shield is doing, or what it wants done, with the tone. Nothing for a whole one.
fn shield_words(n: ShieldNow, s: &Systems, spec: &SystemsSpec) -> Option<(String, &'static str)> {
    let p = s.part(PartKind::Shield);
    let room = room_words(&spec.rooms[spec.bay(PartKind::Shield).room].name);
    let fuses = || format!("Shield: {} of 8 fuses dead. Swap them in the {room}", 8 - p.good_fuses());
    Some(match n {
        ShieldNow::Full => return None,
        ShieldNow::Charging { seconds } => (format!("Shield charging, full in {:.0} s", seconds.ceil()), ""),
        ShieldNow::Down { seconds } => (format!("Shield starts to come back in {:.0} s", seconds.ceil()), "attention"),
        ShieldNow::Held if p.good_fuses() < tl_systems::state::FUSES => (fuses(), "attention"),
        ShieldNow::Held => ("Shield generator damaged. A dock makes it whole".into(), "attention"),
        ShieldNow::Out(why) => {
            let text = match why {
                ShieldOut::Dark => "Shield out until the dark after the crossing passes".into(),
                ShieldOut::Broken if p.spent => "Shield generator is finished. Only a dock can mend it".into(),
                ShieldOut::Broken => format!("Shield generator is broken. Patch it in the {room}"),
                ShieldOut::NoFuses => format!("Shield fuses are all dead. Swap them in the {room}"),
                ShieldOut::NoReactor => "Shield not charging: the reactor gives no power".into(),
                ShieldOut::NoBlocks => "Shield not charging: no power is set for it".into(),
                ShieldOut::Unfed => "Shield not charging: the engineer feeds another side".into(),
            };
            (text, "danger")
        }
    })
}

/// Read by `variant.rs`.
pub(crate) fn vec3(v: DVec3) -> Value {
    json!({ "Vector3": [v.x, v.y, v.z] })
}

pub(crate) fn kind(d: Damage) -> &'static str {
    match d {
        Damage::Shell => "shell",
        Damage::Beam => "beam",
        Damage::Blast => "blast",
        Damage::Stunner => "stunner",
    }
}

pub(crate) fn part(k: PartKind) -> &'static str {
    match k {
        PartKind::Reactor => "Reactor",
        PartKind::Cooler => "Cooler",
        PartKind::Shield => "Shield",
        PartKind::LongDrive => "Long drive",
        PartKind::AirPlant => "Air plant",
        PartKind::Scanner => "Scanner",
        PartKind::Engines => "Engines",
        PartKind::Tanks => "Fuel tanks",
    }
}

fn consumer(c: Consumer) -> &'static str {
    match c {
        Consumer::Guns => "Guns",
        Consumer::Shield => "Shield",
        Consumer::Engines => "Engines",
        Consumer::LongDrive => "Long drive",
        Consumer::Air => "Air",
        Consumer::Cooling => "Cooling",
    }
}

/// `engineer` is the engine room; the rest are plain words already.
pub(crate) fn room_words(name: &str) -> String {
    match name {
        "engineer" => "engine room".into(),
        "suits" => "suit room".into(),
        "dockside" => "airlock lobby".into(),
        n => n.replace('_', " "),
    }
}

/// The request that starts a job, as the client writes requests.
pub(crate) fn job_order(j: Job) -> Value {
    let job = match j {
        Job::SwapFuse(k) => json!({ "type": "SwapFuse", "value": format!("{k:?}") }),
        Job::PatchPart(k) => json!({ "type": "PatchPart", "value": format!("{k:?}") }),
        Job::LoadTube(t) => json!({ "type": "LoadTube", "value": t }),
        Job::OpenBay(k) => json!({ "type": "OpenBay", "value": format!("{k:?}") }),
        Job::ShutBay(k) => json!({ "type": "ShutBay", "value": format!("{k:?}") }),
        Job::PullPart(k) => json!({ "type": "PullPart", "value": format!("{k:?}") }),
        Job::FitPart(k) => json!({ "type": "FitPart", "value": format!("{k:?}") }),
        j => json!(format!("{j:?}")),
    };
    json!({ "type": "Order", "value": { "type": "Start", "value": job } })
}

pub(crate) fn job_words(j: Job) -> String {
    match j {
        Job::SwapFuse(k) => format!("Swap a fuse for the {}", part(k).to_lowercase()),
        Job::PatchPart(k) => format!("Patch the {}", part(k).to_lowercase()),
        Job::Extinguish => "Put out the fire".into(),
        Job::SealBreach => "Seal the hole".into(),
        Job::RaiseShields => "Bring the shield back".into(),
        Job::LoadTube(_) => "Load the tube".into(),
        Job::StopReactor => "Shut down the reactor".into(),
        Job::BraceHull => "Brace the hull".into(),
        Job::OpenBay(k) => format!("Open the {} hatch", part(k).to_lowercase()),
        Job::ShutBay(k) => format!("Shut the {} hatch", part(k).to_lowercase()),
        Job::PullPart(k) => format!("Pull out the {}", part(k).to_lowercase()),
        Job::FitPart(k) => format!("Fit the {}", part(k).to_lowercase()),
    }
}

/// Where a part is called hot, in kelvin: short of blowing its fuses, and well over its normal running.
const HOT: f64 = tl_systems::FUSE_TEMP - 15.0;

/// How far across the radar screen looks, in metres: the closest view that the nearest ship is in.
fn radar_range(nearest: Option<f64>) -> f64 {
    const VIEWS: [f64; 6] = [2e3, 5e3, 1e4, 2e4, 5e4, 1e5];
    let near = nearest.unwrap_or(0.0);
    VIEWS.into_iter().find(|v| near <= *v).unwrap_or(VIEWS[VIEWS.len() - 1])
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_combat::{encode, Look};
    use tl_core::{
        msg::{EntityKind, EntityState},
        FrameId, Velocity,
    };
    use tl_systems::{order, Order, Systems};

    const SHIP: EntityId = EntityId(1);
    const ME: EntityId = EntityId(2);
    const RAIDER: EntityId = EntityId(3);

    /// Me in a seat of the Tern, and a raider off to the side ahead.
    fn scene(seat: usize, off: DVec3) -> (Combat, View) {
        let (mut c, mut v) = (Combat::default(), View::default());
        let put = |v: &mut View, id, frame, pos, x| {
            let pose = Pose { frame, pos, rot: DQuat::IDENTITY };
            v.spawn(EntityState { id, pose, vel: Velocity { linear: DVec3::X * x, angular: DVec3::ZERO }, ship: None, person: None }, Tick(0));
        };
        let at = DVec3::X * 1.0e8;
        put(&mut v, SHIP, FrameId::System, at, 0.0);
        put(&mut v, RAIDER, FrameId::System, at + off, 50.0);
        put(&mut v, ME, FrameId::Interior(SHIP), DVec3::Y, 0.0);
        v.heard(Tick(0));
        v.centre_on(ME);
        for (id, model) in [(SHIP, "tern"), (RAIDER, "stray")] {
            let pose = Pose { frame: FrameId::System, pos: at, rot: DQuat::IDENTITY };
            assert_eq!(c.hear(&ToClient::Spawn { id, item: None, kind: EntityKind::Ship { model: model.into() }, pose }), Vec::<Value>::new());
        }
        let tell = |c: &mut Combat, t: Tell| c.hear(&ToClient::Combat(encode(&t)));
        tell(&mut c, Tell::Contact(Contact { ship: RAIDER, name: "Loose Tooth".into(), model: "stray".into(), side: Side::Raider, status: Status::Working, running: false, look: Default::default(), guns: vec![] }));
        let spec = SystemsSpec::tern();
        let mut systems = Systems::new(&spec, 0);
        systems.board(ME, spec.seats[seat].room);
        order(&mut systems, &spec, ME, Order::Sit(seat)).unwrap();
        let report = Report { ship: SHIP, systems, target: Some(RAIDER), lock: 0.0, tube_lock: 0.0, incoming: vec![], held: false, docked: None };
        tell(&mut c, Tell::Report(Box::new(report)));
        (c, v)
    }

    #[test]
    fn the_radar_looks_as_far_as_the_nearest_ship() {
        assert_eq!([None, Some(900.0), Some(4200.0), Some(4e7)].map(radar_range), [2e3, 2e3, 5e3, 1e5]);
    }

    #[test]
    fn the_nose_guns_lean_ahead_of_a_crossing_target_but_not_round_corners() {
        let (c, v) = scene(0, DVec3::new(0.0, 0.0, -1_000.0));
        let p = c.aimed(&v, Some(ME), PilotInput::default(), Tick(5));
        assert!(p.aim.x > 0.03 && p.aim.x < 0.06, "leads it: {}", p.aim);
        assert_eq!(p.seen, 5);
        let (c, v) = scene(0, DVec3::new(900.0, 0.0, -1_000.0));
        assert_eq!(c.aimed(&v, Some(ME), PilotInput::default(), Tick(50)).aim, DVec3::NEG_Z);
        assert_eq!(c.aimed(&v, Some(ME), PilotInput::default(), Tick(50)).seen, 9);
    }

    #[test]
    fn a_gunner_aims_by_hand_and_sees_the_same_marks() {
        let (c, v) = scene(1, DVec3::new(0.0, 0.0, -1_000.0));
        assert!(c.gunning(&v, ME));
        let up = PilotInput { aim: DVec3::Y, ..Default::default() };
        assert_eq!(c.aimed(&v, Some(ME), up, Tick(5)).aim, DVec3::Y);
        let mut out = json!({ "context": "foot", "ship": {} });
        c.show(&v, ME, &mut out);
        assert_eq!(out["context"], "gunner");
        let k = &out["combat"];
        assert_eq!((&k["contacts"][0]["name"], &k["contacts"][0]["raider"], &k["target"]), (&json!("Loose Tooth"), &json!(true), &json!(3)));
        assert_eq!((&k["guns"][0]["mine"], &k["guns"][1]["mine"]), (&json!(false), &json!(true)));
        assert_eq!(out["ship"]["hull"], json!(1.0));
    }

    #[test]
    fn sys_009_a_lost_plate_is_shown_where_it_was() {
        let (mut c, _) = scene(0, DVec3::NEG_Z * 900.0);
        let spec = SystemsSpec::named("stray").unwrap();
        let look = Look { hull: 80, marks: vec![], bare: 0b101, mend: 0b110 };
        let news = c.hear(&ToClient::Combat(encode(&Tell::Look { ship: RAIDER, look })));
        let bare = news[0]["bare"].as_array().unwrap();
        assert_eq!(bare.len(), 2);
        // The Stray has no flaps, so only her tiles can want work.
        let mend = news[0]["mend"].as_array().unwrap();
        assert_eq!(mend.iter().map(|m| m["point"].as_str().unwrap()).collect::<Vec<_>>(), ["mend_tiles"]);
        assert_eq!((&bare[0]["at"], &bare[1]["at"]), (&vec3(spec.plates[0].at), &vec3(spec.plates[2].at)));
        for model in ["fry", "tern", "commons", "patience"] {
            let spec = SystemsSpec::named(model).unwrap();
            assert!(spec.plates.len() <= 64, "{model}: one bit each");
            for p in &spec.plates {
                let v = bare_place(p, &spec);
                assert!(v["wide"].as_f64().unwrap() >= 1.0 && v["long"].as_f64().unwrap() <= 12.0, "{model} {v}");
            }
        }
    }

    #[test]
    fn the_cockpit_says_what_the_shield_is_doing() {
        let note = |f: fn(&mut Systems)| {
            let (mut c, v) = scene(0, DVec3::NEG_Z * 900.0);
            f(&mut c.report.as_mut().unwrap().systems);
            let mut out = json!({ "context": "pilot", "ship": {} });
            c.show(&v, ME, &mut out);
            assert_eq!(out["ship"]["shield_note"], out["combat"]["shield_note"]);
            (out["ship"]["shield_note"]["text"].as_str().unwrap_or("").to_owned(), out["combat"]["shield_now"][0].as_str().unwrap().to_owned())
        };
        assert_eq!(note(|_| {}), (String::new(), String::new()));
        assert_eq!(note(|s| s.shield.sides[0] = 300.0).1, "charging");
        assert_eq!(note(|s| (s.shield.sides[0], s.shield.down[0]) = (0.0, 6.0)), ("Shield starts to come back in 10 s".into(), "back in 10 s".into()));
        assert_eq!(note(|s| s.blocks[Consumer::Shield as usize] = 0).0, "Shield not charging: no power is set for it");
        assert_eq!(note(|s| s.part_mut(PartKind::Shield).fuses = 0).0, "Shield fuses are all dead. Swap them in the engine room");
        assert_eq!(note(|s| s.part_mut(PartKind::Shield).health = 0.0), ("Shield generator is broken. Patch it in the engine room".into(), "not charging".into()));
    }

    /// Somebody at the Tern's cooler, with what `f` has done to her, and what they are offered there.
    fn at_bay(k: PartKind, f: impl FnOnce(&mut Systems, &SystemsSpec)) -> Value {
        let (mut c, mut v) = scene(0, DVec3::NEG_Z * 900.0);
        let spec = SystemsSpec::tern();
        let bay = spec.bay(k);
        let s = &mut c.report.as_mut().unwrap().systems;
        s.leave(ME);
        s.board(ME, bay.room);
        f(s, &spec);
        let pose = Pose { frame: FrameId::Interior(SHIP), pos: bay.at + DVec3::new(0.0, -1.0, 0.9), rot: DQuat::IDENTITY };
        v.spawn(EntityState { id: ME, pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        let mut out = json!({ "context": "foot", "ship": {} });
        c.show(&v, ME, &mut out);
        out["combat"].take()
    }

    #[test]
    fn sys_001_each_bay_offers_the_next_step_in_taking_it_apart() {
        let words = |f: fn(&mut Systems, &SystemsSpec)| {
            let out = at_bay(PartKind::Cooler, f);
            let bay = &out["bays"][PartKind::Cooler as usize];
            assert!(bay["hatch"]["at"].is_object(), "{bay}");
            for a in bay["acts"].as_array().unwrap() {
                crate::wire::from_script::<tl_combat::Ask>(a["order"].clone()).expect("the server can read it");
            }
            bay["acts"].as_array().unwrap().iter().map(|a| a["text"].as_str().unwrap().to_owned()).collect::<Vec<_>>()
        };
        fn open(s: &mut Systems) -> &mut tl_systems::state::PartState {
            let p = s.part_mut(PartKind::Cooler);
            p.open = true;
            p
        }
        fn run(s: &mut Systems, spec: &SystemsSpec, j: Job) {
            order(s, spec, ME, Order::Start(j)).unwrap();
            for _ in 0..200 {
                tl_systems::step(s, spec, &Default::default(), 0.05, &mut Vec::new());
            }
        }
        assert_eq!(words(|_, _| {}), ["Open the cooler hatch"]);
        assert_eq!(words(|s, _| s.part_mut(PartKind::Cooler).fuses = 0x7F), ["Swap a fuse for the cooler", "Open the cooler hatch"]);
        assert_eq!(words(|s, _| open(s).patched = false), ["Pull out the cooler", "Shut the cooler hatch"]);
        assert_eq!(words(|s, _| open(s).temp = 480.0), ["Shut the cooler hatch"], "too hot to touch");
        assert_eq!(words(|s, spec| { open(s); run(s, spec, Job::PullPart(PartKind::Cooler)) }), ["Fit the cooler", "Shut the cooler hatch"]);
        let out = at_bay(PartKind::Cooler, |s, spec| { open(s); run(s, spec, Job::PullPart(PartKind::Cooler)) });
        assert_eq!((&out["carried"]["name"], &out["loose"][0]["mine"]), (&json!("Cooler"), &json!(true)));
        assert_eq!(out["bays"][PartKind::Cooler as usize]["out"], true);
        assert!(out["first"].as_array().unwrap()[0]["text"].as_str().unwrap().contains("Fit the cooler"), "{}", out["first"]);
    }

    /// The totals on the fitting screen are the server's own: the same rules on the same ship.
    #[test]
    fn shp_007_the_fitting_screen_says_what_the_server_will_do() {
        let (mut c, v) = scene(0, DVec3::NEG_Z * 900.0);
        assert!(c.offers(&v, ME).is_null(), "no dock, nothing for sale");
        let r = c.report.as_mut().unwrap();
        r.systems.docked = true;
        r.docked = Some(tl_combat::Docked { quote: tl_systems::dock::quote(&r.systems, &SystemsSpec::tern()), left: None });
        let was = c.report.as_ref().unwrap().systems.clone();
        let offers = c.offers(&v, ME);
        let flight = tl_sim::cabin::ship_spec("tern").unwrap();
        assert_eq!(c.flies(&v, ME, None)["kg"], json!(flight.dry_mass), "as she was built");
        let mut seen = 0;
        for slot in offers["bays"].as_array().unwrap().iter().chain(offers["mounts"].as_array().unwrap()) {
            for row in slot["rows"].as_array().unwrap().iter().filter(|r| r["price"].is_number()).step_by(5) {
                let what = engineering::read(row["what"].clone()).unwrap();
                let (mut s, mut spec) = (was.clone(), SystemsSpec::tern());
                assert_eq!(json!(s.refit_price(&spec, what).unwrap()), row["price"]);
                let built = spec.guns_mass();
                s.refit(&mut spec, what, DVec3::ZERO).unwrap();
                let kg = flight.dry_mass + s.extra_mass(&spec) + spec.guns_mass() - built;
                let now = c.flies(&v, ME, Some(what));
                assert!((now["kg"].as_f64().unwrap() - kg).abs() < 1e-6, "{row}");
                s.use_preset(&spec, Preset::Work);
                assert_eq!(now["power"], json!(s.supply(&spec)), "{row}");
                assert!(!now["words"].as_str().unwrap().is_empty());
                seen += 1;
            }
        }
        assert!(seen > 80, "{seen}");
    }

    #[test]
    fn a_shot_is_drawn_from_the_gun_she_really_has() {
        let (mut c, _) = scene(0, DVec3::NEG_Z * 900.0);
        let stock = SystemsSpec::named("stray").unwrap();
        let mut guns: Vec<_> = stock.hardpoints.iter().map(|h| h.fitted.clone()).collect();
        guns[0] = Some(Gun { model: "Hush".into(), size: 1 });
        let tell = |guns| Tell::Contact(Contact { ship: RAIDER, name: "Loose Tooth".into(), model: "stray".into(), side: Side::Raider, status: Status::Working, running: false, look: Default::default(), guns });
        c.hear(&ToClient::Combat(encode(&tell(guns))));
        assert_eq!(kind(stats(&c.spec(RAIDER).unwrap().hardpoints[0]).unwrap().kind), "stunner");
        c.hear(&ToClient::Combat(encode(&tell(vec![]))));
        assert_eq!(c.spec(RAIDER).unwrap(), &stock);
    }

    /// Every part of every ship is offered to somebody who stands by it, and only then, and the
    /// request is one the server knows.
    #[test]
    fn work_on_a_part_is_offered_beside_it() {
        for part in PartKind::ALL {
            let (mut c, mut v) = scene(0, DVec3::NEG_Z * 900.0);
            let spec = SystemsSpec::tern();
            let bay = spec.bay(part);
            let s = &mut c.report.as_mut().unwrap().systems;
            s.leave(ME);
            s.board(ME, bay.room);
            s.part_mut(part).health = 0.2;
            for (off, near) in [(1.2, true), (2.2, false)] {
                let pose = Pose { frame: FrameId::Interior(SHIP), pos: bay.at + DVec3::new(off, -1.0, 0.0), rot: DQuat::IDENTITY };
                v.spawn(EntityState { id: ME, pose, vel: Velocity { linear: DVec3::ZERO, angular: DVec3::ZERO }, ship: None, person: None }, Tick(0));
                let mut out = json!({ "context": "foot", "ship": {} });
                c.show(&v, ME, &mut out);
                let r = &out["combat"]["repairs"][0];
                assert_eq!((&r["near"], out["combat"]["fix"].is_string()), (&json!(near), near), "{part:?} {off}");
                let asked = crate::wire::from_script::<tl_combat::Ask>(r["order"].clone()).unwrap();
                assert_eq!(asked, tl_combat::Ask::Order(Order::Start(Job::PatchPart(part))));
            }
        }
        // As the systems screen asks for a vent.
        let vent = json!({ "type": "Order", "value": { "type": "Vent", "room": 2, "open": true } });
        assert_eq!(crate::wire::from_script::<tl_combat::Ask>(vent).unwrap(), tl_combat::Ask::Order(Order::Vent { room: 2, open: true }));
        for job in [Job::StopReactor, Job::RaiseShields, Job::SwapFuse(PartKind::Cooler)] {
            assert_eq!(crate::wire::from_script::<tl_combat::Ask>(job_order(job)).unwrap(), tl_combat::Ask::Order(Order::Start(job)));
        }
    }

    #[test]
    fn a_seat_goes_round_the_free_turrets_and_lets_go() {
        let asked = |v: Value| crate::wire::from_script::<tl_combat::Ask>(json!({ "type": "Order", "value": { "type": "Turret", "value": v } })).unwrap();
        for model in ["commons", "magpie", "relay", "patience", "drudge", "tern"] {
            let spec = SystemsSpec::named(model).unwrap();
            let remotes: Vec<_> = (0..spec.hardpoints.len()).filter(|i| spec.hardpoints[*i].mount == Mount::Remote).collect();
            for (seat, at) in spec.seats.iter().enumerate() {
                let mut s = Systems::new(&spec, 0);
                s.board(ME, at.room);
                order(&mut s, &spec, ME, Order::Sit(seat)).unwrap();
                let own = spec.hardpoints.iter().any(|h| h.mount == Mount::Crewed(seat));
                if at.role == Role::Pilot || own || remotes.is_empty() {
                    assert_eq!(next_turret(&s, &spec, s.person(ME).unwrap()), None, "{model} {}", at.name);
                    continue;
                }
                let mut seen = vec![];
                for _ in 0..=remotes.len() {
                    let next = next_turret(&s, &spec, s.person(ME).unwrap());
                    let Some(next) = next else { break };
                    let tl_combat::Ask::Order(o) = asked(next["order"].clone()) else { panic!() };
                    order(&mut s, &spec, ME, o).unwrap();
                    seen.push(s.person(ME).unwrap().turret());
                }
                let mut want: Vec<_> = remotes.iter().map(|i| Some(*i)).collect();
                match at.role {
                    Role::Gunner if remotes.len() == 1 => {}
                    Role::Gunner => want.push(Some(remotes[0])),
                    _ => want.push(None),
                }
                assert_eq!(seen, want, "{model} {}", at.name);
            }
        }
    }

    #[test]
    fn a_beaten_raider_in_reach_can_be_clamped_and_let_go_of() {
        let clamp = |c: &Combat, v: &View| {
            let mut out = json!({ "context": "pilot" });
            c.show(v, ME, &mut out);
            out["combat"]["clamp"].clone()
        };
        let tell = |c: &mut Combat, t: Tell| c.hear(&ToClient::Combat(encode(&t)));
        for (off, speed, words) in [(60.0, 20.0, json!("ready")), (60.0, 50.0, json!("fast")), (900.0, 50.0, json!("far"))] {
            let (mut c, mut v) = scene(0, DVec3::NEG_Z * off);
            let pose = v.pose(RAIDER).unwrap();
            v.spawn(EntityState { id: RAIDER, pose, vel: Velocity { linear: DVec3::X * speed, angular: DVec3::ZERO }, ship: None, person: None }, Tick(0));
            assert_eq!(clamp(&c, &v), Value::Null, "she still fights");
            let now = |status, side| Tell::Contact(Contact { ship: RAIDER, name: "Loose Tooth".into(), model: "stray".into(), side, status, running: false, look: Default::default(), guns: vec![] });
            tell(&mut c, now(Status::Disabled, Side::Raider));
            assert_eq!(clamp(&c, &v), words);
            tell(&mut c, now(Status::Disabled, Side::Trader));
            assert_eq!(clamp(&c, &v), Value::Null, "nobody robs a trader");
            tell(&mut c, now(Status::Disabled, Side::Prize));
            let news = tell(&mut c, Tell::Prize { ship: RAIDER, held: Some(SHIP), taken: false, locked: true }).remove(0);
            assert_eq!((news["arms"].as_array().unwrap().len(), &news["room"], &news["locked"], clamp(&c, &v)), (4, &json!("airlock"), &json!(true), json!("held")));
            tell(&mut c, Tell::Prize { ship: RAIDER, held: None, taken: false, locked: true });
            assert_eq!(clamp(&c, &v), words);
        }
    }

    #[test]
    fn a_burst_becomes_lines_to_draw_and_nothing_shows_without_combat() {
        let (mut c, v) = scene(0, DVec3::NEG_Z * 900.0);
        let f = tl_systems::guns::FireEvent { ship: SHIP, hardpoint: 0, tick: Tick(4), aim: DVec3::NEG_Z, rounds: 3, seed: 9 };
        let heard = c.hear(&ToClient::Combat(encode(&Tell::Fired(f)))).remove(0);
        assert_eq!((heard["type"].as_str(), heard["ways"].as_array().unwrap().len(), heard["kind"].as_str()), (Some("Fired"), 3, Some("shell")));
        assert_eq!(c.hear(&ToClient::Combat(vec![255; 9])), Vec::<Value>::new(), "rubbish is ignored");
        let mut out = json!({ "context": "pilot" });
        Combat::default().show(&v, ME, &mut out);
        assert_eq!(out, json!({ "context": "pilot" }));
    }
}

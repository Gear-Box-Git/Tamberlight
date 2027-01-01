//! Joins the civil ships of `traffic.rs` to the game: what they have to mind, who runs into them and who
//! shoots at them. Nothing hurts them: their shields shrug it off, and the pilot says what they think. Guns
//! are locked near a port, so that is only for those on their way in or out.

use super::*;
use crate::traffic::{Around as Sees, Craft, Traffic};
use tl_combat::{Struck, Tell, To};
use tl_core::story::{LocalNews, Said};
use tl_sim::cabin::ship_spec;

/// A player's ship this near one is looked at closer, metres, past the size of both.
const NEAR: f64 = 20.0;

/// Their ships as people on foot meet them: all doors shut.
pub(super) fn aboard(traffic: Option<&Traffic>) -> impl Iterator<Item = Aboard<'_>> {
    static SHUT: std::sync::LazyLock<CabinDoors> = std::sync::LazyLock::new(CabinDoors::default);
    let all = traffic.into_iter().flat_map(Traffic::ships);
    all.map(|(id, c)| Aboard { id, model: c.model, pose: c.state().pose, vel: c.state().vel, doors: &SHUT, air: None })
}

impl<S: Storage> Game<S> {
    /// Moves them, and keeps players' ships out of them. Gives the players' ships that hit one, and how hard.
    pub(super) fn step_traffic(&mut self) -> Knocks {
        let (Some(mut traffic), Some(residents)) = (self.traffic.take(), &self.residents) else { return Vec::new() };
        let size = |s: &ShipSpec| s.size.length() / 2.0;
        let mut sees = Sees { world: &self.world, tick: self.tick, now: self.now, setting: residents.setting(), people: residents.people(), eyes: Vec::new(), ships: Vec::new(), small: Vec::new() };
        // Gathered only on the ticks that it is looked at.
        if Traffic::looks(self.tick) {
            let outside = |p: &Person| match p.foot.frame {
                FrameId::Interior(ship) | FrameId::Beside(ship) => Some(p.pose().out_of(&self.ships.get(&ship)?.state.pose)),
                _ => Some(p.pose()),
            };
            sees.eyes = self.people.values().filter(|p| p.gone.is_none()).filter_map(outside).collect();
            sees.ships = self.ships.values().map(|s| (s.state.pose, s.state.vel, size(&self.specs[&s.model]))).collect();
            let npcs = self.combat.iter().flat_map(|c| c.npcs());
            sees.ships.extend(npcs.filter_map(|(_, model, s)| Some((s.pose, s.vel, size(ship_spec(model)?)))));
            let inside = |f: FrameId| matches!(f, FrameId::Interior(_) | FrameId::Beside(_));
            sees.small = self.people.values().map(|p| p.pose()).filter(|p| !inside(p.frame)).collect();
            sees.small.extend(self.work.crates().filter(|(_, c)| c.held.is_none() && !inside(c.pose.frame)).map(|(_, c)| c.pose));
        }
        let next = &mut self.next_id;
        traffic.step(&sees, &mut self.stations, &mut || {
            *next += 1;
            EntityId(*next - 1)
        });

        let mut knocks = Vec::new();
        for (id, s) in &mut self.ships {
            let spec = &self.specs[&s.model];
            let near = |c: &Craft| c.state().pose.frame == s.state.pose.frame && c.state().pose.pos.distance(s.state.pose.pos) < size(spec) + size(c.spec()) + NEAR;
            let close: Vec<_> = traffic.ships().filter(|(_, c)| near(c)).filter_map(|(id, c)| Some((id, c.spec(), c.solid()?))).collect();
            for (other, theirs, mut solid) in close {
                let (was, hull) = (s.state.vel.linear, s.state.hull);
                keep_apart(&self.world, &self.doors, (&mut s.state, spec), (&mut solid, theirs), self.tick);
                let hit = was.distance(s.state.vel.linear);
                if s.state.hull < hull {
                    knocks.push((*id, hit));
                }
                if hit > 1.0 {
                    traffic.complain(other, *id, false, self.tick);
                }
            }
        }
        self.traffic = Some(traffic);
        self.pass_on_pilots();
        knocks
    }

    pub(super) fn list_traffic(&self, all: &mut Sight) {
        for (_, c) in self.traffic.iter().flat_map(Traffic::ships) {
            all.add(Kind::Ship { open: false }, c.state().clone());
        }
    }

    /// This tick's shots that meet one of them stop at its shield.
    pub(super) fn shots_at_traffic(&mut self) {
        let (Some(traffic), Some(combat)) = (&mut self.traffic, &self.combat) else { return };
        let mut hits = Vec::new();
        for (_, tell) in &self.tells {
            let Tell::Fired(f) = tell else { continue };
            let Some(from) = self.ships.get(&f.ship).map(|s| s.state.pose) else { continue };
            let gun = combat.systems(f.ship).and_then(|(_, spec)| tl_systems::guns::stats(spec.hardpoints.get(usize::from(f.hardpoint))?));
            let Some(gun) = gun else { continue };
            let struck = traffic.ships().filter_map(|(id, c)| {
                let pose = c.state().pose;
                let (from, _) = self.world.change_frame(&from, &Velocity::default(), pose.frame, self.tick)?;
                let way = from.rot * f.aim.normalize_or(DVec3::NEG_Z);
                let first = balls(c.spec()).into_iter().filter_map(|(at, r)| {
                    let to = pose.pos + pose.rot * at - from.pos;
                    let along = to.dot(way);
                    let off = (to.length_squared() - along * along).max(0.0);
                    (along > 0.0 && off < r * r).then(|| along - (r * r - off).sqrt())
                });
                let far = first.min_by(f64::total_cmp).filter(|d| *d < gun.range)?;
                Some((far, id, pose.rot.inverse() * (from.pos + way * far - pose.pos)))
            });
            if let Some((_, id, at)) = struck.min_by(|a, b| a.0.total_cmp(&b.0)) {
                let damage = (gun.damage * f64::from(f.rounds.max(1))) as f32;
                hits.push((id, f.ship, Tell::Hit { ship: id, at: at.as_vec3().to_array(), kind: gun.kind, on: Struck::Shield, damage }));
            }
        }
        for (id, by, tell) in hits {
            traffic.complain(id, by, true, self.tick);
            self.tells.push((To::Seers(id), tell));
        }
        self.pass_on_pilots();
    }

    /// What pilots said, to everybody aboard the ship they said it to.
    fn pass_on_pilots(&mut self) {
        let says = self.traffic.as_mut().map(|t| std::mem::take(&mut t.says)).unwrap_or_default();
        for (ship, name, text) in says {
            let crew: Vec<_> = self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(ship)).map(|(a, _)| *a).collect();
            for who in crew {
                let line = Said { id: String::new(), who: "resident".into(), text: text.into() };
                self.send(who, ToClient::Event(GameEvent::Local(LocalNews::Says { name: name.clone(), line })));
            }
        }
    }
}

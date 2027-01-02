//! Medical beds: lying down to mend, waking there after dying, and the supplies that takes.

use super::*;
use care::nth;
use fighter::Bed;
use tl_body::Grade;
use tl_sim::cabin::{cabin, Term};

#[derive(Clone, Copy, Debug, Serialize, Deserialize)]
pub struct Supplies {
    pub left: u32,
    /// Unix seconds.
    pub at: i64,
}

/// What stands for the name of a building where the bed is in a player's base.
const BASE: &str = "base";
/// Where everybody's own bunk is. Bunks elsewhere are for who lies down in them.
const LODGE: &str = "corrin_hall";

/// A bed that exists now, wherever it is.
pub struct Berth {
    pub bed: Bed,
    pub pose: Pose,
    pub name: String,
    pub grade: Grade,
    /// The most it holds, and the seconds until the town brings one more, if it does.
    stock: Option<(u32, Option<f64>)>,
}

impl Berth {
    fn key(&self) -> String {
        match self.bed.ship {
            Some(ship) => format!("ship:{}", ship.0),
            None => format!("{}:{}:{}", self.bed.place, self.bed.nth, self.bed.point),
        }
    }
}

/// Where to stand to use something on a ship's wall, on the floor of its room.
fn foot_of(c: &tl_sim::cabin::Cabin, t: &Term) -> DVec3 {
    let at = t.pos + t.faces * 1.1;
    let room = c.rooms.iter().find(|r| at.cmpge(r.min).all() && at.cmple(r.max).all());
    DVec3::new(at.x, room.map_or(t.pos.y - 1.0, |r| r.min.y) + 0.02, at.z)
}

impl Fight {
    fn berths(&self, h: &Here) -> Vec<Berth> {
        let built = scene().iter().enumerate().flat_map(|(i, b)| {
            self.data.beds.iter().filter(|p| p.place == b.name).map(move |p| {
                let at = b.place.point(&p.point).expect("checked when loaded");
                Berth {
                    bed: Bed { place: p.place.clone(), ship: None, nth: nth(i), point: p.point.clone() },
                    pose: b.out(at.at, DQuat::from_rotation_y(at.yaw.to_radians())),
                    name: p.name.clone(),
                    grade: p.grade,
                    stock: p.stock.map(|(most, each)| (most, Some(each))),
                }
            })
        });
        let aboard = h.around.ships.iter().filter_map(|s| Some((s, cabin(s.model)?, (h.hull)(s.id)?))).flat_map(|(s, c, item)| {
            c.terms.iter().filter(|t| t.heals()).map(move |t| Berth {
                bed: Bed { place: String::new(), ship: Some(item), nth: 0, point: t.name.clone() },
                pose: Pose { frame: FrameId::Interior(s.id), pos: foot_of(c, t), rot: DQuat::from_rotation_arc(DVec3::NEG_Z, t.faces) },
                name: "the ship's sick bay".into(),
                grade: Grade::SickBay,
                stock: Some((self.data.ship_stock, None)),
            })
        });
        built.chain(aboard).collect()
    }

    /// What people call the place a building is part of. A hangar has the name of the outpost it belongs to.
    fn town_of(&self, b: &tl_sim::Built) -> Option<&str> {
        if b.bay.is_none() {
            return self.towns.get(b.name).map(String::as_str);
        }
        let port = scene().iter().filter(|o| o.pose.frame == b.pose.frame).find_map(|o| self.towns.get(o.name));
        Some(port.map_or("Corrin", String::as_str))
    }

    /// The beds at the outposts and in the crew rooms of hangars: clinics, and bunks for whoever is passing.
    fn guest_berths(&self) -> impl Iterator<Item = Berth> + '_ {
        scene().iter().enumerate().filter_map(|(i, b)| Some((i, b, self.town_of(b)?))).flat_map(move |(i, b, town)| {
            b.place.points.iter().filter(|p| p.kind == "bed").map(move |p| {
                let ward = self.data.wards.iter().find(|w| w.place == b.name && p.name.starts_with(&w.beds)).filter(|w| w.grade != Grade::Cot);
                let what = match ward.map(|w| w.grade) {
                    Some(Grade::Hospital) => "the hospital at",
                    Some(_) => "the clinic at",
                    None if b.bay.is_some() => "the crew room of a hangar at",
                    None => "a bunk at",
                };
                Berth {
                    bed: Bed { place: b.name.into(), ship: None, nth: nth(i), point: p.name.clone() },
                    pose: b.out(p.at, DQuat::from_rotation_y(p.yaw.to_radians())),
                    name: format!("{what} {town}"),
                    grade: ward.map_or(Grade::Cot, |w| w.grade),
                    stock: ward.map(|w| (w.stock.0, Some(w.stock.1))),
                }
            })
        })
    }

    /// What is left at a bed now. None never runs out.
    fn stock(&self, h: &Here, b: &Berth) -> Option<Supplies> {
        let (most, each) = b.stock?;
        let was = self.supplies.get(&b.key()).copied();
        // Clinics start full and ships start empty.
        let was = was.unwrap_or(Supplies { left: if each.is_some() { most } else { 0 }, at: h.now });
        let Some(each) = each else { return Some(was) };
        let came = ((h.now - was.at).max(0) as f64 / each) as u32;
        let left = was.left.saturating_add(came).min(most);
        Some(Supplies { left, at: if left == most { h.now } else { was.at + (f64::from(came) * each) as i64 } })
    }

    fn put_stock(&mut self, b: &Berth, s: Supplies) -> RecordChange {
        self.supplies.insert(b.key(), s);
        RecordChange::put(KIND_SUPPLIES, b.key(), serde_json::to_vec(&s).expect("numbers"))
    }

    /// Someone woke here. The change is saved with them.
    pub(super) fn use_up(&mut self, h: &Here, b: &Berth) -> Option<RecordChange> {
        let s = self.stock(h, b)?;
        Some(self.put_stock(b, Supplies { left: s.left.saturating_sub(self.body.bed(b.grade).uses), ..s }))
    }

    pub(super) fn rest(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let berths = self.berths(h);
        let found = if let Some(ship) = (h.hull)(target) {
            let b = berths.into_iter().find(|b| b.bed.ship == Some(ship) && b.bed.point == point).ok_or(Refusal::Invalid)?;
            let me = &self.fighters.get(&who).ok_or(Refusal::Gone)?.foot;
            if me.frame != b.pose.frame || me.pos.distance(b.pose.pos) > REACH { return Err(Refusal::TooFar) }
            b
        } else {
            let i = self.at_point(h, who, target, point)?;
            let here = |b: &Berth| b.bed.place == scene()[i].name && b.bed.nth == nth(i) && b.bed.point == point;
            berths.into_iter().chain(self.guest_berths()).find(here).ok_or(Refusal::Invalid)?
        };
        // What they brought goes in the cupboard first.
        let mut left = self.stock(h, &found);
        let kit = &self.fighters[&who].kit;
        if let (Some(s), Some((most, None))) = (&mut left, found.stock) {
            let gives = kit.supplies.min(most.saturating_sub(s.left));
            if gives > 0 {
                s.left += gives;
                let kit = Kit { supplies: kit.supplies - gives, ..kit.clone() };
                let row = RecordChange::put(KIND_SUPPLIES, found.key(), serde_json::to_vec(s).expect("numbers"));
                self.change(h, who, TxId(rand::random()), kit, Vec::new(), vec![row])?;
                self.supplies.insert(found.key(), *s);
            }
        }
        let f = self.fighters.get_mut(&who).expect("at the point");
        f.draw(&self.cat, None);
        // With an empty cupboard it is only somewhere to lie down.
        f.resting = Some(if left.is_some_and(|s| s.left == 0) { Grade::Cot } else { found.grade });
        f.bed = Some(found.bed);
        self.me(who, FightEvent::Bed { place: found.name, left: left.zip(found.stock).map(|(s, (most, _))| (s.left, most)) });
        Ok(())
    }

    /// Where they wake: the bed they chose, or one in their own base, if it reaches this far and has supplies, else the best
    /// that does, else home, whatever the distance.
    pub(super) fn bed_for(&self, h: &Here, who: AccountId) -> Berth {
        if let Some(pose) = self.cell_of(who) {
            let bed = Bed { place: "hale_prison".into(), ship: None, nth: 0, point: String::new() };
            return Berth { bed, pose, name: "your cell on Hale".into(), grade: Grade::SickBay, stock: None };
        }
        let f = &self.fighters[&who];
        // Each has a bunk of their own in the lodgings at Corrin, so that not all wake in the first.
        let bunks: Vec<_> = self.berths(h).into_iter().filter(|b| b.grade == Grade::Cot && b.bed.place == LODGE).map(|b| b.bed).collect();
        let bunk = &bunks[(who.0 % bunks.len() as u128) as usize];
        let here = outside(h.around, &f.foot.pose());
        let mine = |b: &Berth| f.bed.as_ref() == Some(&b.bed);
        // Other people's bunks and ships are not open to them, unless they have lain down there.
        let open = |b: &Berth| mine(b) || b.bed.place == BASE || if b.grade == Grade::Cot { b.bed == *bunk } else { b.bed.ship.is_none() };
        // One in a base of their own counts as chosen: that is what they put it up for.
        let homes = h.making.and_then(|m| m.homes()).map(|b| b.beds(who)).unwrap_or_default().into_iter().map(|(point, pose, name)| {
            Berth { bed: Bed { place: BASE.into(), ship: None, nth: 0, point }, pose, name, grade: Grade::Cot, stock: None }
        });
        let mut all: Vec<_> = self.berths(h).into_iter().chain(homes).filter(open).map(|b| (apart(h.around, &here, &outside(h.around, &b.pose)), b)).collect();
        // At an outpost only the bed they lay down in last, or a clinic close by. Nobody wakes on a strange moon, far from their ship.
        let guests = self.guest_berths().map(|b| (apart(h.around, &here, &outside(h.around, &b.pose)), b));
        all.extend(guests.filter(|(far, b)| mine(b) || b.grade > Grade::Cot && *far < self.data.near));
        let ready = |(far, b): &(f64, Berth)| *far < self.body.bed(b.grade).reach && self.stock(h, b).is_none_or(|s| s.left > 0);
        let rank = |(far, b): &(f64, Berth)| (mine(b) || b.bed.place == BASE, b.grade, -far);
        let order = |a: &(f64, Berth), b: &(f64, Berth)| {
            let (a, b) = (rank(a), rank(b));
            a.0.cmp(&b.0).then(a.1.cmp(&b.1)).then(a.2.total_cmp(&b.2))
        };
        let best = (0..all.len()).filter(|i| ready(&all[*i])).max_by(|a, b| order(&all[*a], &all[*b]));
        let best = best.or_else(|| all.iter().position(|(_, b)| b.grade == Grade::Cot && b.bed.ship.is_none() && b.bed.place != BASE));
        all.swap_remove(best.expect("everyone has a bunk")).1
    }
}

//! Where the player's own bases are: a marker over each on its moon, and which of them "Land for me" goes to.

use serde_json::{json, Value};
use std::cell::Cell;
use tl_core::{make::{BaseCard, Happening, MakeAsk, MakeNews}, FrameId, Pose};
use tl_sim::base::HOME_REACH;
use tl_world::{ground, Environment};

use crate::view::View;

/// A base this near is in plain sight, metres.
const HERE: f64 = 120.0;
/// A place to land this near a base is the base's own, metres.
const BESIDE: f64 = 400.0;

#[derive(Default)]
pub struct Homes {
    cards: Vec<BaseCard>,
    /// The one that the pilot has asked to be taken to, and the number of that request until it is answered.
    bound: Cell<Option<(u64, Option<u32>)>>,
    /// The landing computer was on its way down a moment ago.
    landing: Cell<bool>,
}

impl Homes {
    pub fn hear(&mut self, news: &MakeNews) {
        match news {
            MakeNews::Bases(all) => self.cards = all.clone(),
            MakeNews::Base(b) => match self.cards.iter_mut().find(|c| c.id == b.card.id) {
                Some(c) => *c = b.card.clone(),
                None => self.cards.push(b.card.clone()),
            },
            MakeNews::Happened { base, what: Happening::Cleared, .. } => self.cards.retain(|c| c.id != *base),
            _ => {}
        }
    }

    /// Something was asked of the server. Any other course takes the place of the one to a base.
    pub fn asked(&mut self, ask: &MakeAsk, seq: Option<u32>) {
        if let MakeAsk::Course { base } = ask {
            self.bound.set(Some((*base, seq)));
        }
    }

    pub fn refused(&mut self, seq: u32) {
        self.bound.set(self.bound.get().filter(|b| b.1 != Some(seq)));
    }

    /// The moon of the base that a course is set to.
    pub fn moon(&self) -> Option<u16> {
        let to = self.bound.get()?.0;
        self.cards.iter().find(|c| c.id == to).map(|c| c.body)
    }

    pub fn forget_course(&mut self) {
        self.bound.set(None);
    }

    /// Adds markers for the bases on the moon someone is at, and `landing.base`: the name of the base that the
    /// landing computer goes to, or would.
    pub fn show(&self, view: &View, at: Pose, into: &mut Value) {
        // A course set while the ship still stands somewhere else has to last until she has landed again.
        if into["landing"]["state"] == "down" && self.landing.get() {
            self.bound.set(None);
        }
        self.landing.set(into["landing"]["distance"].is_number());
        let bound = self.bound.get().map(|b| b.0);
        let Some(moon) = view.pulled_by(at) else { return };
        let Some(me) = view.seen_from(at, FrameId::Body(moon)).map(|p| p.pos) else { return };
        let Some(radius) = view.world().body(moon).map(|b| b.radius) else { return };
        let mut near: Vec<(f64, &BaseCard)> = vec![];
        for c in self.cards.iter().filter(|c| c.body == moon) {
            let up = ground::direction(c.lat, c.lon);
            let pos = up * (radius + view.world().height(moon, up) + 8.0);
            near.push((up.angle_between(me) * radius, c));
            let away = pos.distance(me);
            let Some((mark, _)) = view.draw_pose(Pose { frame: FrameId::Body(moon), pos, rot: glam::DQuat::IDENTITY }) else { continue };
            if away > HERE {
                let it = json!({ "name": c.name, "tone": "good", "distance": away, "goal": bound == Some(c.id), "position": { "Vector3": [mark.x, mark.y, mark.z] } });
                if let Some(all) = into["markers"].as_array_mut() {
                    all.push(it);
                }
            }
        }
        if into["landing"]["state"] == "open" {
            near.sort_by(|a, b| (Some(a.1.id) != bound, a.0).partial_cmp(&(Some(b.1.id) != bound, b.0)).expect("angles are numbers"));
            let found = near.first().filter(|(far, c)| Some(c.id) == bound || *far < HOME_REACH);
            if let Some((far, c)) = found {
                // On its way already, perhaps to somewhere else.
                let to = into["landing"]["distance"].as_f64();
                let height = into["landing"]["height"].as_f64().unwrap_or(0.0);
                let level = to.map(|d| (d * d - height * height).max(0.0).sqrt());
                // Over the ground, which bends away: near enough for a name.
                if level.is_none_or(|l| (l - far).abs() < BESIDE.max(far * 0.2)) {
                    into["landing"]["base"] = c.name.clone().into();
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::{DQuat, DVec3};
    use tl_core::{msg::EntityState, EntityId, Tick, Velocity};
    use tl_world::body;

    fn card(id: u64, lat: f64) -> BaseCard {
        BaseCard { id, name: format!("Base {id}"), body: body::ORU, lat, lon: 0.0, company: None, rent_minutes: 100, last: None }
    }

    /// Someone over the equator of Oru, this high.
    fn over(high: f64) -> (View, Pose) {
        let mut v = View::default();
        let pose = Pose { frame: FrameId::Body(body::ORU), pos: DVec3::X * (200_000.0 + high), rot: DQuat::IDENTITY };
        v.spawn(EntityState { id: EntityId(1), pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        (v, pose)
    }

    #[test]
    fn bases_of_your_own_are_marked_and_land_for_me_says_which_it_goes_to() {
        let mut h = Homes::default();
        h.hear(&MakeNews::Bases(vec![card(1, 2.0), card(2, 40.0)]));
        let (v, at) = over(5_000.0);
        let seen = |h: &Homes, state: &str| {
            let mut out = json!({ "markers": [], "landing": { "state": state } });
            h.show(&v, at, &mut out);
            (out["markers"].as_array().unwrap().iter().filter(|m| m["goal"] == true).count(), out["markers"].as_array().unwrap().len(), out["landing"]["base"].as_str().map(str::to_owned))
        };
        assert_eq!(seen(&h, "open"), (0, 2, Some("Base 1".into())), "seven kilometres off");
        h.asked(&MakeAsk::Course { base: 2 }, Some(7));
        assert_eq!(seen(&h, "open"), (1, 2, Some("Base 2".into())), "asked for, however far");
        h.refused(7);
        assert_eq!(seen(&h, "open").2, Some("Base 1".into()));
        h.asked(&MakeAsk::Course { base: 2 }, Some(8));
        assert_eq!(seen(&h, "down"), (1, 2, None), "has not left yet");
        h.show(&v, at, &mut json!({ "markers": [], "landing": { "state": "open", "distance": 90.0, "height": 80.0 } }));
        assert_eq!(seen(&h, "down"), (0, 2, None), "there");
        assert_eq!(seen(&h, "open").2, Some("Base 1".into()));
        h.hear(&MakeNews::Happened { base: 1, name: String::new(), what: Happening::Cleared });
        assert_eq!(seen(&h, "open"), (0, 1, None), "too far to go unasked");
    }
}

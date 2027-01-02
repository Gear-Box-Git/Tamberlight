//! Friends, party and company in the interface's words, and where the party is.

use crate::nav::{town_at, where_is};
use crate::view::View;
use crate::wire;
use glam::DVec3;
use serde_json::{json, Value};
use tl_core::social::*;
use tl_core::{war::{WarBoard, WarNews}, EntityId, FrameId, Pose};

/// Nearer than this, people need no marker to be found, metres.
const HERE: f64 = 12.0;
/// A marker sits this far above someone's middle, metres.
const HEAD: f64 = 1.2;

/// The screens know by these words that somebody has to be fetched: `UiWords.ELSEWHERE`.
const ELSEWHERE: &str = "In another copy of the world";

/// People by name, and the body each is at.
pub type Spots = Vec<(u16, String)>;

#[derive(Default)]
pub struct Friends {
    circle: Option<Circle>,
    crew: Vec<Whereabouts>,
    company: Option<CompanyCard>,
    war: Option<WarBoard>,
    /// Companies that ours could challenge, as last asked for.
    rivals: Vec<CompanyTag>,
    /// Whom in sight a war lets us fire on.
    foes: Vec<EntityId>,
}

impl Friends {
    pub fn hear(&mut self, news: &SocialNews) {
        match news {
            SocialNews::Circle(c) => {
                if c.company.as_ref().map(|c| c.id) != self.company.as_ref().map(|c| c.company.id) {
                    self.company = None;
                }
                self.circle = Some((**c).clone());
            }
            SocialNews::Crew(all) => self.crew.clone_from(all),
            SocialNews::Company(card) => self.company = card.as_deref().cloned(),
            SocialNews::War(WarNews::Board(b)) => self.war = Some((**b).clone()),
            SocialNews::War(WarNews::Companies(all)) => self.rivals.clone_from(all),
            SocialNews::War(WarNews::Foes(all)) => self.foes.clone_from(all),
            SocialNews::War(WarNews::Told { .. }) | SocialNews::CompanyChanged | SocialNews::Asked { .. } | SocialNews::CrewSaid { .. } | SocialNews::FirmSaid { .. } | SocialNews::Called { .. } | SocialNews::Lesson(_) | SocialNews::Loan(_) | SocialNews::Wears { .. } => {}
        }
    }

    /// `UiState.social`: the fields of `Circle`, `roster`, those of `CompanyCard` once asked for, `war`, those of
    /// `WarBoard`, and `rivals`, the companies to challenge.
    /// Empty while the server has this switched off.
    pub fn shown(&self) -> Value {
        let Some(c) = &self.circle else { return json!({}) };
        let mut v = wire::to_script(c);
        v["open"] = true.into();
        if let Some(card) = &self.company {
            v["roster"] = wire::to_script(card);
        }
        if let Some(board) = &self.war {
            v["war"] = wire::to_script(board);
            v["rivals"] = wire::to_script(&self.rivals);
        }
        v
    }

    /// Marks those a war lets us fire on. Ships on the combat screens are marked there.
    pub fn show_foes(&self, view: &View, me: EntityId, into: &mut Value) {
        for id in &self.foes {
            if let Some(c) = into["combat"]["contacts"].as_array_mut().and_then(|all| all.iter_mut().find(|c| c["id"] == id.0)) {
                c["foe"] = true.into();
                continue;
            }
            let (Some(at), Some(what)) = (view.pose(*id), view.latest(*id)) else { continue };
            let (name, up) = if what.ship.is_some() { ("Enemy ship", 0.0) } else { ("Enemy", HEAD) };
            let Some(mark) = marker(view, me, Pose { pos: at.pos + at.up() * up, ..at }, name, "danger", 0.0) else { continue };
            if let Some(all) = into["markers"].as_array_mut() {
                all.push(mark);
            } else {
                into["markers"] = json!([mark]);
            }
        }
    }

    /// Who of the party, and of the friends in sight, is where. Nothing while you have no party.
    pub fn there(&self, view: &View) -> (Option<Spots>, Spots) {
        let Some(c) = &self.circle else { return (None, vec![]) };
        let at = |who: Who, body: Option<EntityId>| {
            let near = view.pose(body?);
            town_at(view, near.or_else(|| self.crew.iter().find(|w| w.who == who)?.at)?)
        };
        let mates = || c.parties.iter().flat_map(|p| &p.members).filter(|m| m.who != c.you);
        let party = (!c.parties.is_empty()).then(|| mates().filter_map(|m| Some((at(m.who, m.body)?, m.name.clone()))).collect());
        let others = c.friends.iter().filter(|f| !mates().any(|m| m.who == f.who));
        (party, others.filter_map(|f| Some((at(f.who, f.body)?, f.name.clone()))).collect())
    }

    /// Fills the `crew` key and adds to `markers`.
    pub fn show(&self, view: &View, me: EntityId, into: &mut Value) {
        into["crew"] = json!([]);
        let Some(c) = self.circle.as_ref().filter(|c| !c.parties.is_empty()) else { return };
        let mut crew = Vec::new();
        let mut marks = Vec::new();
        for p in &c.parties {
            for m in &p.members {
                let is_me = m.who == c.you;
                let seen = self.crew.iter().find(|w| w.who == m.who);
                // What is in sight moves smoothly; the rest is told once a second.
                let near = m.body.and_then(|b| view.pose(b));
                let at = near.or(seen.and_then(|w| w.at));
                let told = seen.map_or(Doing::Offline, |w| w.doing);
                let doing = if is_me { "" } else { doing(told) };
                let place = at.filter(|_| m.body.is_some()).map_or(String::new(), |at| where_is(view, at).0);
                crew.push(json!({ "name": m.name, "where": place, "doing": doing, "online": m.body.is_some() || told == Doing::Elsewhere, "leader": p.leader == m.who, "you": is_me }));
                if let Some(at) = at.filter(|_| !is_me && m.body.is_some()) {
                    let head = Pose { pos: at.pos + at.up() * HEAD, ..at };
                    marks.extend(marker(view, me, head, &m.name, "", HERE));
                }
                if let Some(mark) = seen.and_then(|w| w.mark.as_ref()) {
                    let name = if mark.label.is_empty() { format!("{}'s mark", m.name) } else { mark.label.clone() };
                    marks.extend(marker(view, me, mark.at, &name, "best", HERE));
                }
            }
        }
        into["crew"] = crew.into();
        if let Some(all) = into["markers"].as_array_mut() {
            all.extend(marks);
        } else {
            into["markers"] = marks.into();
        }
    }
}

fn doing(d: Doing) -> &'static str {
    match d {
        Doing::Offline => "",
        Doing::OnFoot => "On foot",
        Doing::Aboard => "Aboard a ship",
        Doing::Flying => "Flying",
        Doing::Elsewhere => ELSEWHERE,
    }
}

/// `None` for something nearer than `here` metres, or in the same ship.
pub fn marker(view: &View, me: EntityId, to: Pose, name: &str, tone: &str, here: f64) -> Option<Value> {
    let mine = view.pose(me)?;
    if matches!(to.frame, FrameId::Interior(_)) && to.frame == mine.frame {
        return None;
    }
    let to = view.outside(to, 0)?;
    let away = view.seen_from(mine, to.frame)?.pos.distance(to.pos);
    if away < here {
        return None;
    }
    let ((there, _), (eye, _)) = (view.draw_pose(to)?, view.draw_pose(mine)?);
    // As for places in `nav`: far points lose their digits, so mark the way there.
    let at = eye + (there - eye).normalize_or(DVec3::NEG_Z) * away.min(10_000.0);
    let (at, away) = view.over_the_horizon(view.outside(mine, 0)?, to).unwrap_or((at, away));
    Some(json!({ "name": name, "tone": tone, "distance": away, "position": { "Vector3": [at.x, at.y, at.z] } }))
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::msg::EntityState;
    use tl_core::{Tick, Velocity};
    use tl_world::body;

    fn person(v: &mut View, id: u64, frame: FrameId, pos: DVec3) {
        let pose = Pose { frame, pos, rot: DQuat::IDENTITY };
        v.spawn(EntityState { id: EntityId(id), pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
    }
    fn mate(n: u64, name: &str, online: bool) -> Mate {
        Mate { who: Who(n), name: name.into(), body: online.then_some(EntityId(n)), share: 1, lends: false }
    }
    fn circle(members: Vec<Mate>) -> Circle {
        let parties = if members.is_empty() { vec![] } else { vec![PartyCard { id: 1, leader: Who(1), follows: false, members }] };
        Circle { you: Who(1), friends: vec![], asking: vec![], played_with: vec![], blocked: vec![], lends: false, parties, invites: vec![], link: None, company: None, offers: vec![], founding_fee: 5000, lessons: Lessons::default() }
    }

    #[test]
    fn the_party_is_listed_and_marked_near_and_far() {
        let vantry = FrameId::Body(body::VANTRY);
        let mut v = View::default();
        person(&mut v, 1, vantry, DVec3::ZERO);
        person(&mut v, 2, vantry, DVec3::X * 40.0);
        person(&mut v, 5, vantry, DVec3::X * 3.0);
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        let mut f = Friends::default();
        assert_eq!(f.shown(), json!({}));
        let mut out = json!({ "markers": [{ "name": "Vantry" }] });
        f.show(&v, EntityId(1), &mut out);
        assert_eq!(out, json!({ "crew": [], "markers": [{ "name": "Vantry" }] }), "nothing while it is switched off");

        f.hear(&SocialNews::Circle(Box::new(circle(vec![mate(1, "Ann", true), mate(2, "Bob", true), mate(3, "Cat", true), mate(4, "Dan", false), mate(5, "Eve", true)]))));
        let far = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::Z * 900.0, rot: DQuat::IDENTITY };
        let mark = Some(Marked { at: Pose { frame: vantry, pos: DVec3::Z * 100.0, rot: DQuat::IDENTITY }, label: String::new() });
        f.hear(&SocialNews::Crew(vec![Whereabouts { who: Who(3), at: Some(far), doing: Doing::Flying, mark }]));
        f.show(&v, EntityId(1), &mut out);
        let names: Vec<_> = out["markers"].as_array().unwrap().iter().map(|m| m["name"].as_str().unwrap()).collect();
        assert_eq!(names, ["Vantry", "Bob", "Cat", "Cat's mark"], "not you, nor someone beside you, nor someone away");
        assert!((out["markers"][1]["distance"].as_f64().unwrap() - 40.0).abs() < 0.1);
        assert_eq!(out["crew"][2], json!({ "name": "Cat", "where": "Corrin Ring", "doing": "Flying", "online": true, "leader": false, "you": false }));
        assert_eq!((&out["crew"][3]["online"], &out["crew"][3]["where"]), (&json!(false), &json!("")));
    }

    #[test]
    fn someone_in_another_copy_is_online_but_nowhere_to_be_seen() {
        let mut v = View::default();
        person(&mut v, 1, FrameId::Body(body::CORRIN), DVec3::ZERO);
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        let mut f = Friends::default();
        f.hear(&SocialNews::Circle(Box::new(circle(vec![mate(1, "Ann", true), mate(2, "Bob", false)]))));
        f.hear(&SocialNews::Crew(vec![Whereabouts { who: Who(2), at: None, doing: Doing::Elsewhere, mark: None }]));
        let mut out = json!({});
        f.show(&v, EntityId(1), &mut out);
        assert_eq!(out["crew"][1], json!({ "name": "Bob", "where": "", "doing": ELSEWHERE, "online": true, "leader": false, "you": false }));
        assert_eq!(out["markers"], json!([]));
    }

    #[test]
    fn enemies_in_sight_are_marked_and_no_one_else() {
        let vantry = FrameId::Body(body::VANTRY);
        let mut v = View::default();
        for (id, x) in [(1, 0.0), (2, 5.0), (3, 8.0)] {
            person(&mut v, id, vantry, DVec3::X * x);
        }
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        let mut f = Friends::default();
        f.hear(&SocialNews::War(WarNews::Foes(vec![EntityId(2), EntityId(9), EntityId(40)])));
        let mut out = json!({ "combat": { "contacts": [{ "id": 9 }, { "id": 10 }] } });
        f.show_foes(&v, EntityId(1), &mut out);
        let marks = out["markers"].as_array().unwrap();
        assert_eq!((marks.len(), &marks[0]["name"], &marks[0]["tone"]), (1, &json!("Enemy"), &json!("danger")), "one that is not drawn yet has no mark");
        assert_eq!(out["combat"]["contacts"], json!([{ "id": 9, "foe": true }, { "id": 10 }]));
        f.hear(&SocialNews::War(WarNews::Foes(vec![])));
        let mut out = json!({});
        f.show_foes(&v, EntityId(1), &mut out);
        assert_eq!(out, json!({}));
    }

    #[test]
    fn the_company_card_goes_when_you_leave() {
        let mut f = Friends::default();
        let tag = CompanyTag { id: 7, name: "Lamp".into(), tag: "LMP".into() };
        let mut c = circle(vec![]);
        c.company = Some(tag.clone());
        f.hear(&SocialNews::Circle(Box::new(c.clone())));
        f.hear(&SocialNews::Company(Some(Box::new(CompanyCard { company: tag, bank: 5, ranks: vec![], members: vec![], ships: vec![], bases: vec![], paint: None, here: true }))));
        assert_eq!(f.shown()["roster"]["bank"], 5);
        f.hear(&SocialNews::Circle(Box::new(c)));
        assert_eq!(f.shown()["roster"]["bank"], 5);
        f.hear(&SocialNews::Circle(Box::new(circle(vec![]))));
        assert_eq!(f.shown().get("roster"), None);
    }
}

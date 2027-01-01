use std::collections::{BTreeMap, VecDeque};
use tl_core::{msg::TowerLine, ItemId};

/// How long a pad is kept for a ship that was cleared but has not landed, if others are waiting.
pub const HOLD_SECONDS: u64 = 15 * 60;

#[derive(Clone, Debug, Default)]
struct Pad {
    kept: Option<(ItemId, u64)>,
    /// Ships standing here. More than one only if someone landed without clearance.
    on: Vec<ItemId>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Landing {
    Cleared,
    /// No clearance for this pad: charge [`crate::Jobs::fine`].
    Unauthorised,
}

/// One port's pads and queue. A ship is only ever cleared for an empty pad kept for it alone.
/// Not saved: after a restart, call [`Tower::parked`] for each ship standing on a pad, and ships in
/// flight hail again. Call [`Tower::left`] when a ship takes off, turns away or disappears.
#[derive(Clone, Debug)]
pub struct Tower {
    pads: Vec<Pad>,
    queue: VecDeque<ItemId>,
    /// The last answer each ship was given.
    told: BTreeMap<ItemId, TowerLine>,
}

impl Tower {
    pub fn new(pads: u16) -> Self {
        Self { pads: vec![Pad::default(); usize::from(pads)], queue: VecDeque::new(), told: BTreeMap::new() }
    }

    /// The pad kept for this ship or under it.
    pub fn pad(&self, ship: ItemId) -> Option<u16> {
        self.pads.iter().position(|p| p.kept.is_some_and(|k| k.0 == ship) || p.on.contains(&ship)).map(|p| p as u16)
    }

    fn answer(&self, ship: ItemId) -> Option<TowerLine> {
        if let Some(pad) = self.pad(ship) {
            return Some(TowerLine::Cleared { pad });
        }
        self.queue.iter().position(|s| *s == ship).map(|i| TowerLine::Queue { place: i as u16 + 1 })
    }

    /// A ship asks for a pad, or asks to leave the one it is on. Asking again is harmless. This may
    /// also move other ships on: [`Tower::update`] tells them.
    pub fn hail(&mut self, ship: ItemId, now: u64) -> TowerLine {
        if self.pad(ship).is_none() && !self.queue.contains(&ship) {
            self.queue.push_back(ship);
        }
        for p in &mut self.pads {
            if let Some((s, until)) = &mut p.kept {
                if *s == ship {
                    *until = now + HOLD_SECONDS;
                }
            }
        }
        self.serve_queue(now);
        let line = self.answer(ship).unwrap_or(TowerLine::Queue { place: 1 });
        self.told.insert(ship, line);
        line
    }

    fn serve_queue(&mut self, now: u64) {
        for p in &mut self.pads {
            if p.kept.is_none() && p.on.is_empty() {
                let Some(ship) = self.queue.pop_front() else { return };
                p.kept = Some((ship, now + HOLD_SECONDS));
            }
        }
    }

    /// Call once when a ship touches down on a pad. A ship whose pad this was goes to the front of
    /// the queue; [`Tower::update`] tells it.
    pub fn landed(&mut self, ship: ItemId, pad: u16) -> Landing {
        let pad = usize::from(pad);
        let cleared = self.pads.get(pad).is_some_and(|p| p.kept.is_some_and(|k| k.0 == ship) || p.on.contains(&ship));
        if !cleared {
            if let Some((robbed, _)) = self.pads.get_mut(pad).and_then(|p| p.kept.take()) {
                self.queue.push_front(robbed);
            }
        }
        self.parked(ship, pad as u16);
        if cleared { Landing::Cleared } else { Landing::Unauthorised }
    }

    /// How many pads there are, whether one is empty and kept for nobody, and how many ships wait for one.
    pub fn pads(&self) -> u16 {
        self.pads.len() as u16
    }
    pub fn is_free(&self, pad: u16) -> bool {
        self.pads.get(usize::from(pad)).is_some_and(|p| p.kept.is_none() && p.on.is_empty())
    }
    pub fn waiting(&self) -> usize {
        self.queue.len()
    }

    /// Puts a ship on a pad without judging it, when loading a saved world.
    pub fn parked(&mut self, ship: ItemId, pad: u16) {
        self.left(ship);
        if let Some(p) = self.pads.get_mut(usize::from(pad)) {
            p.on.push(ship);
            self.told.insert(ship, TowerLine::Cleared { pad });
        }
    }

    /// Gives a cleared ship its pad back when loading a saved world, if nothing else has it.
    pub fn keep(&mut self, ship: ItemId, pad: u16, now: u64) -> bool {
        let Some(p) = self.pads.get_mut(usize::from(pad)).filter(|p| p.kept.is_none() && p.on.is_empty()) else { return false };
        p.kept = Some((ship, now + HOLD_SECONDS));
        self.told.insert(ship, TowerLine::Cleared { pad });
        true
    }

    pub fn left(&mut self, ship: ItemId) {
        self.told.remove(&ship);
        self.queue.retain(|s| *s != ship);
        for p in &mut self.pads {
            p.on.retain(|s| *s != ship);
            p.kept = p.kept.filter(|k| k.0 != ship);
        }
    }

    /// Call about once a second. Returns every ship whose answer is not what it was last told.
    /// A ship that is cleared but slow loses its pad to those waiting, and joins the back of the queue.
    pub fn update(&mut self, now: u64) -> Vec<(ItemId, TowerLine)> {
        for p in &mut self.pads {
            if let Some((ship, _)) = p.kept.filter(|k| k.1 <= now && !self.queue.is_empty()) {
                p.kept = None;
                self.queue.push_back(ship);
            }
        }
        self.serve_queue(now);
        let news: Vec<_> = self.told.iter().filter_map(|(s, old)| self.answer(*s).filter(|new| new != old).map(|new| (*s, new))).collect();
        self.told.extend(news.iter().copied());
        news
    }
}

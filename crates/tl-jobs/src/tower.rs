use std::collections::{BTreeMap, VecDeque};
use tl_core::{msg::TowerLine, ItemId};

/// How long a pad is kept for a ship that was cleared but has not landed, if others are waiting.
pub const HOLD_SECONDS: u64 = 15 * 60;

/// A pad for the tower: which ships it is big enough for, and whether it is a hangar that can be shut.
/// Sizes only have to be in order, from 0.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Room {
    pub size: u8,
    pub shut: bool,
    /// Nobody is sent here. Who lands on it by hand still takes it.
    pub by_hand: bool,
}

/// What a ship needs of a pad.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Need {
    pub size: u8,
    /// Only a hangar will do: the ship comes out of the store, which nobody may see.
    pub shut: bool,
    /// Only a pad under the open sky will do.
    pub open: bool,
}

impl Need {
    /// Never a hangar two sizes too large: there are few of those.
    fn met_by(self, room: Room) -> bool {
        !room.by_hand && self.size <= room.size && (room.shut || !self.shut) && !(room.shut && self.open) && (!room.shut || room.size - self.size <= 1)
    }
}

#[derive(Clone, Debug, Default)]
struct Pad {
    room: Room,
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
    queue: VecDeque<(ItemId, Need)>,
    /// What each ship with a pad kept for it asked for.
    needs: BTreeMap<ItemId, Need>,
    /// The last answer each ship was given.
    told: BTreeMap<ItemId, TowerLine>,
}

impl Tower {
    /// Pads that are all alike.
    pub fn new(pads: u16) -> Self {
        Self::with(vec![Room::default(); usize::from(pads)])
    }
    pub fn with(rooms: Vec<Room>) -> Self {
        Self { pads: rooms.into_iter().map(|room| Pad { room, ..Pad::default() }).collect(), queue: VecDeque::new(), needs: BTreeMap::new(), told: BTreeMap::new() }
    }

    /// The pad kept for this ship or under it.
    pub fn pad(&self, ship: ItemId) -> Option<u16> {
        self.pads.iter().position(|p| p.kept.is_some_and(|k| k.0 == ship) || p.on.contains(&ship)).map(|p| p as u16)
    }

    fn answer(&self, ship: ItemId) -> Option<TowerLine> {
        if let Some(pad) = self.pad(ship) {
            return Some(TowerLine::Cleared { pad });
        }
        let i = self.queue.iter().position(|s| s.0 == ship)?;
        // Those who wait for something else are not before it.
        let need = self.queue[i].1;
        let before = self.queue.iter().take(i).filter(|(_, n)| self.pads.iter().any(|p| n.met_by(p.room) && need.met_by(p.room))).count();
        Some(TowerLine::Queue { place: before as u16 + 1 })
    }

    /// [`Tower::hail_for`] a ship that any pad will do for.
    pub fn hail(&mut self, ship: ItemId, now: u64) -> TowerLine {
        self.hail_for(ship, Need::default(), now)
    }

    /// A ship asks for a pad, or asks to leave the one it is on. Asking again is harmless. This may
    /// also move other ships on: [`Tower::update`] tells them.
    pub fn hail_for(&mut self, ship: ItemId, need: Need, now: u64) -> TowerLine {
        self.needs.insert(ship, need);
        if self.pad(ship).is_none() && !self.queue.iter().any(|s| s.0 == ship) {
            self.queue.push_back((ship, need));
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

    /// What the ships that wait are in need of.
    pub fn wanted(&self) -> impl Iterator<Item = Need> + '_ {
        self.queue.iter().map(|q| q.1)
    }
    /// Whether a pad is of the kind that is needed.
    pub fn does(&self, pad: u16, need: Need) -> bool {
        self.pads.get(usize::from(pad)).is_some_and(|p| need.met_by(p.room))
    }

    /// The free pad that fits best. A larger one than needed only if nobody before it waits for that size.
    fn pick(&self, need: Need, before: &VecDeque<(ItemId, Need)>) -> Option<usize> {
        let free = self.pads.iter().enumerate().filter(|(_, p)| p.kept.is_none() && p.on.is_empty() && need.met_by(p.room));
        let fair = free.filter(|(_, p)| {
            need.size == p.room.size || !p.room.shut || !before.iter().any(|(_, n)| n.size > need.size && n.met_by(p.room))
        });
        fair.min_by_key(|(i, p)| (p.room.size, *i)).map(|(i, _)| i)
    }

    fn serve_queue(&mut self, now: u64) {
        let mut still = VecDeque::new();
        while let Some((ship, need)) = self.queue.pop_front() {
            // Both those before it that still wait and those behind it count for a larger hangar.
            let others: VecDeque<_> = still.iter().chain(&self.queue).copied().collect();
            match self.pick(need, &others) {
                Some(i) => self.pads[i].kept = Some((ship, now + HOLD_SECONDS)),
                None => still.push_back((ship, need)),
            }
        }
        self.queue = still;
    }

    /// Call once when a ship touches down on a pad. A ship whose pad this was goes to the front of
    /// the queue; [`Tower::update`] tells it.
    pub fn landed(&mut self, ship: ItemId, pad: u16) -> Landing {
        let pad = usize::from(pad);
        let cleared = self.pads.get(pad).is_some_and(|p| p.kept.is_some_and(|k| k.0 == ship) || p.on.contains(&ship));
        if !cleared {
            if let Some((robbed, _)) = self.pads.get_mut(pad).and_then(|p| p.kept.take()) {
                let need = self.needs.get(&robbed).copied().unwrap_or_default();
                self.queue.push_front((robbed, need));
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
        // It was given this pad, so a pad of this size is sure to do.
        self.needs.insert(ship, Need { size: p.room.size, ..Need::default() });
        self.told.insert(ship, TowerLine::Cleared { pad });
        true
    }

    pub fn left(&mut self, ship: ItemId) {
        self.told.remove(&ship);
        self.needs.remove(&ship);
        self.queue.retain(|s| s.0 != ship);
        for p in &mut self.pads {
            p.on.retain(|s| *s != ship);
            p.kept = p.kept.filter(|k| k.0 != ship);
        }
    }

    /// Call about once a second. Returns every ship whose answer is not what it was last told.
    /// A ship that is cleared but slow loses its pad to those waiting, and joins the back of the queue.
    pub fn update(&mut self, now: u64) -> Vec<(ItemId, TowerLine)> {
        for p in &mut self.pads {
            let wanted = self.queue.iter().any(|(_, n)| n.met_by(p.room));
            if let Some((ship, _)) = p.kept.filter(|k| k.1 <= now && wanted) {
                p.kept = None;
                self.queue.push_back((ship, self.needs.get(&ship).copied().unwrap_or_default()));
            }
        }
        self.serve_queue(now);
        let news: Vec<_> = self.told.iter().filter_map(|(s, old)| self.answer(*s).filter(|new| new != old).map(|new| (*s, new))).collect();
        self.told.extend(news.iter().copied());
        news
    }
}

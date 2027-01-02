//! Copies of a crowded hall. A hall holds `most` players who see each other. Whoever comes after that is in
//! a second copy of it, with the same walls, staff, doors and crates but other players. Parties stay together,
//! and nobody gets away from a fight or from a marshal this way.
//!
//! It is only about who sees, hears and can touch whom. Everyone is at the place where they are, so walking
//! out of the hall, or taking a lift to a hangar, brings everybody back into the same world.

use super::*;
use tl_match::{Halls, Tie, Ties};

/// A hall, by place in `scene()`, and which copy of it.
pub type Copy = (usize, usize);

/// How many players one copy of a hall holds.
const MOST: usize = 100;
/// Whoever steps out comes back to the same copy for this long, seconds.
const BACK_SOON: u64 = 30;

pub struct Copies {
    halls: BTreeMap<usize, Halls>,
    /// Who is in a hall, or was until a moment ago, and since when they are outside.
    of: BTreeMap<AccountId, (Copy, Option<Tick>)>,
}

impl Default for Copies {
    fn default() -> Self {
        let halls = tl_sim::ride::halls().map(|h| (h, Halls::new(MOST))).collect();
        Self { halls, of: BTreeMap::new() }
    }
}

impl Copies {
    /// Where someone is now. `None` outside the halls: whoever is there sees everybody.
    pub fn of(&self, who: AccountId) -> Option<Copy> {
        self.of.get(&who).filter(|o| o.1.is_none()).map(|o| o.0)
    }
    /// Whether two people are in different copies of one hall.
    pub fn apart(&self, a: AccountId, b: AccountId) -> bool {
        parted(self.of(a), self.of(b))
    }
    fn forget(&mut self, who: AccountId) {
        if let Some(((hall, _), _)) = self.of.remove(&who) {
            self.halls.get_mut(&hall).expect("halls stay").leave(who);
        }
    }
}

/// Whether what is in these two places is hidden from each other.
pub fn parted(a: Option<Copy>, b: Option<Copy>) -> bool {
    a.zip(b).is_some_and(|(a, b)| a.0 == b.0 && a.1 != b.1)
}

struct Known<'a>(Option<&'a Circles>);

impl Ties for Known<'_> {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        self.0?.social().tie(a, b)
    }
    fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.0.is_some_and(|c| c.blocked(a, b))
    }
}

/// The hall a pose is in.
fn hall_at(halls: impl Iterator<Item = usize>, pose: &Pose) -> Option<usize> {
    halls.into_iter().find(|h| {
        let b = &scene()[*h];
        b.pose.frame == pose.frame && {
            let at = b.pose.rot.inverse() * (pose.pos + pose.up() * 0.5 - b.pose.pos);
            b.place.volumes("interior").any(|v| v.holds(at))
        }
    })
}

impl<S: Storage> Game<S> {
    /// For tests, which have no hundred players.
    pub fn hall_holds(&mut self, most: usize) {
        self.copies.halls.values_mut().for_each(|h| *h = Halls::new(most));
        self.copies.of.clear();
    }
    /// Which copy of a hall someone is in, and `None` if they are in none.
    pub fn copy_of(&self, who: AccountId) -> Option<Copy> {
        self.copies.of(who)
    }

    /// The copy of a hall that someone is in or would be in if they came now, and who goes there with them.
    pub(super) fn copy_for(&self, who: AccountId, hall: usize) -> (usize, Vec<AccountId>) {
        let halls = &self.copies.halls[&hall];
        let inside: Vec<_> = self.copies.of.iter().filter(|(a, o)| **a != who && o.0.0 == hall).map(|(a, o)| (*a, o.0.1)).collect();
        // Whoever they fight, or hunt for the law, is where they go, full or not.
        if let Some(f) = &self.fight {
            if let Some((_, copy)) = inside.iter().find(|(a, _)| f.after_each_other(who, *a, self.now, self.tick)) {
                return (*copy, vec![who]);
            }
        }
        if let Some(at) = halls.copy_of(who) {
            return (at, vec![who]);
        }
        let crew = self.crew(who);
        let mut group: Vec<_> = inside.iter().filter(|(a, _)| crew.contains(a)).copied().collect();
        // A party that is in the middle of something is not taken out of it to make room.
        if let Some((_, copy)) = group.iter().find(|(a, _)| self.held(*a).is_some()) {
            return (*copy, vec![who]);
        }
        group.push((who, 0));
        let group: Vec<_> = group.into_iter().map(|g| g.0).collect();
        (halls.choose(&group, &Known(self.circles.as_ref())), group)
    }

    fn bring_to(&mut self, copy: Copy, group: &[AccountId], came: Option<AccountId>) {
        self.copies.halls.get_mut(&copy.0).expect("one of the halls").put(copy.1, group);
        for a in group {
            let since = self.copies.of.get(a).and_then(|o| o.1).filter(|_| Some(*a) != came);
            self.copies.of.insert(*a, (copy, since));
        }
    }

    /// People who form a party while they are in different copies of a hall come together.
    fn join_up(&mut self) {
        if self.circles.is_none() || self.copies.of.values().all(|o| o.0.1 == 0) {
            return;
        }
        let all: Vec<_> = self.copies.of.iter().map(|(a, o)| (*a, o.0)).collect();
        let mut done = HashSet::new();
        for (who, (hall, _)) in all {
            if !done.insert(who) {
                continue;
            }
            let group: Vec<_> = self.crew(who).into_iter().filter(|a| self.copies.of.get(a).is_some_and(|o| o.0.0 == hall)).collect();
            done.extend(&group);
            let copies: HashSet<_> = group.iter().map(|a| self.copies.of[a].0).collect();
            if copies.len() > 1 && group.iter().all(|a| self.held(*a).is_none()) {
                let copy = self.copies.halls[&hall].choose(&group, &Known(self.circles.as_ref()));
                self.bring_to((hall, copy), &group, None);
            }
        }
    }

    /// Notes who has come into a hall and who has left one. Before `list`, so that nobody is ever shown to
    /// people they are not with.
    pub(super) fn tend_copies(&mut self) {
        let mut came = Vec::new();
        for (who, p) in &self.people {
            let now = hall_at(self.copies.halls.keys().copied(), &p.pose());
            match (self.copies.of.get_mut(who), now) {
                (Some(((hall, _), None)), Some(h)) if *hall == h => {}
                (_, Some(h)) => came.push((*who, h)),
                (Some((_, since @ None)), None) => *since = Some(self.tick),
                _ => {}
            }
        }
        let gone = |(who, o): (&AccountId, &(Copy, Option<Tick>))| {
            let long = o.1.is_some_and(|t| t.0 + BACK_SOON * SECOND < self.tick.0);
            (long || !self.people.contains_key(who)).then_some(*who)
        };
        let gone: Vec<_> = self.copies.of.iter().filter_map(gone).collect();
        gone.into_iter().for_each(|who| self.copies.forget(who));
        for (who, hall) in came {
            if self.copies.of.get(&who).is_some_and(|o| o.0.0 != hall) {
                self.copies.forget(who);
            }
            let (copy, group) = self.copy_for(who, hall);
            self.bring_to((hall, copy), &group, Some(who));
        }
        if self.tick.0.is_multiple_of(SECOND) {
            self.join_up();
        }
        if let Some(f) = &mut self.fight {
            self.people.keys().for_each(|who| f.set_copy(*who, self.copies.of(*who)));
        }
    }
}

//! Unfinished features, each off unless the server is started with `--preview NAME`. Those in
//! `Preview::OPEN` are finished, and on in every world that `Preview::open_in` names.
//! How to add one: FEATURES.md.

use crate::save::Kind;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Preview {
    /// Shops, refining, orders and contracts.
    Trade,
    /// Ship systems, weapons and computer-run ships. On in every game: the name is kept so that
    /// `--preview combat` is still accepted and clients can ask for it.
    Combat,
    /// Guns on foot, injuries and the law.
    Fight,
    /// Warmth, dose, hunger, breath and blacking out in turns. Nothing without `fight`.
    Survival,
    /// The outposts beyond Corrin and Vantry.
    Outposts,
    /// The faster-than-light drive.
    Wick,
    /// Guns, suits and ship parts of players' own making, in workshops.
    Craft,
    /// Bases of players' own, and workshops for the materials they need.
    Bases,
    /// Friends, parties and companies.
    Social,
    /// Any ship on loan, by saying `/ship NAME`. A tool for tests that stays one: in play, ships are bought.
    Ships,
    /// The written stories. They bring the outposts with them.
    Stories,
    /// Wild animals, and field notes about them.
    Animals,
    /// The simulated residents.
    Life,
    /// Ground vehicles.
    Rovers,
}

impl Preview {
    pub const ALL: [Self; 14] = [Self::Trade, Self::Combat, Self::Fight, Self::Survival, Self::Outposts, Self::Wick, Self::Craft, Self::Bases, Self::Social, Self::Ships, Self::Stories, Self::Animals, Self::Life, Self::Rovers];

    /// Finished. They keep their names, so that tests can run without them and the game can ask.
    pub const OPEN: &[Self] = &[
        Self::Trade,
        Self::Fight,
        Self::Survival,
        Self::Outposts,
        Self::Bases,
        Self::Social,
        Self::Stories,
        Self::Life,
    ];

    /// Those of `OPEN` that are on in a world of this kind.
    pub fn open_in(kind: Kind) -> impl Iterator<Item = Self> {
        // Alone there is nobody to be friends with.
        Self::OPEN.iter().copied().filter(move |p| kind != Kind::Solo || *p != Self::Social)
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Trade => "trade",
            Self::Combat => "combat",
            Self::Fight => "fight",
            Self::Survival => "survival",
            Self::Outposts => "outposts",
            Self::Wick => "wick",
            Self::Craft => "craft",
            Self::Bases => "bases",
            Self::Social => "social",
            Self::Ships => "ships",
            Self::Stories => "stories",
            Self::Animals => "animals",
            Self::Life => "life",
            Self::Rovers => "rovers",
        }
    }

    pub fn from_name(name: &str) -> Result<Self, String> {
        let names = Self::ALL.map(Self::name).join(", ");
        Self::ALL.into_iter().find(|p| p.name() == name).ok_or(format!("--preview is one of {names}, not {name}"))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn friends_are_for_worlds_with_other_people() {
        let on = |kind| Preview::open_in(kind).collect::<Vec<_>>();
        assert_eq!(on(Kind::Online), Preview::OPEN);
        assert!(!on(Kind::Solo).contains(&Preview::Social) && on(Kind::Solo).contains(&Preview::Trade));
    }
}

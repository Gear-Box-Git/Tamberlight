//! Unfinished features, each off unless the server is started with `--preview NAME`.
//! How to add one: FEATURES.md.

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Preview {
    /// Shops, refining, orders and contracts.
    Trade,
    /// Ship systems, weapons and computer-run ships.
    Combat,
    /// Guns on foot, injuries and the law.
    Fight,
    /// The outposts beyond Corrin and Vantry.
    Outposts,
    /// Any ship on loan, by saying `/ship NAME`.
    Ships,
}

impl Preview {
    pub const ALL: [Self; 5] = [Self::Trade, Self::Combat, Self::Fight, Self::Outposts, Self::Ships];

    pub fn name(self) -> &'static str {
        match self {
            Self::Trade => "trade",
            Self::Combat => "combat",
            Self::Fight => "fight",
            Self::Outposts => "outposts",
            Self::Ships => "ships",
        }
    }

    pub fn from_name(name: &str) -> Result<Self, String> {
        let names = Self::ALL.map(Self::name).join(", ");
        Self::ALL.into_iter().find(|p| p.name() == name).ok_or(format!("--preview is one of {names}, not {name}"))
    }
}

use crate::Kind;
use serde::{Deserialize, Serialize};

/// What an animal is doing with its body. The client turns this into a clip.
///
/// Poses that cannot be left at once (lying, head down, tucked) have their own way in and out,
/// so an animal never slides away while its model is still getting up.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Act {
    #[default]
    Stand,
    /// Moving under its own power, or turning on the spot. Speed and turn pick the gait.
    Go,
    /// Moving low and slow.
    Stalk,
    /// Biting on the run, legs still going.
    Snap,
    GrazeStart,
    Graze,
    GrazeStop,
    LieDown,
    Rest,
    GetUp,
    Alert,
    Call,
    Threat,
    Attack,
    Feed,
    Tuck,
    Tucked,
    Untuck,
    Vent,
    DrinkStart,
    Drink,
    DrinkStop,
    Shake,
    Hurt,
    Dead,
}

impl Act {
    /// What follows when a timed act runs out.
    pub fn then(self) -> Option<Act> {
        use Act::*;
        Some(match self {
            GrazeStart => Graze,
            LieDown => Rest,
            Tuck => Tucked,
            DrinkStart => Drink,
            Snap => Go,
            GrazeStop | GetUp | Untuck | DrinkStop | Alert | Call | Threat | Attack | Vent | Shake | Hurt => Stand,
            _ => return None,
        })
    }

    /// How to leave a pose that has to be left properly.
    pub fn way_out(self) -> Option<Act> {
        use Act::*;
        Some(match self {
            Graze => GrazeStop,
            Rest => GetUp,
            Tucked => Untuck,
            Drink => DrinkStop,
            _ => return None,
        })
    }

    pub fn way_in(self) -> Act {
        use Act::*;
        match self {
            Graze => GrazeStart,
            Rest => LieDown,
            Tucked => Tuck,
            Drink => DrinkStart,
            other => other,
        }
    }

    pub fn is_moving(self) -> bool {
        matches!(self, Act::Go | Act::Stalk | Act::Snap)
    }

    /// The clip for this act. `None` for [`Act::Go`], where speed decides.
    pub fn clip(self, kind: Kind) -> Option<&'static str> {
        use Act::*;
        Some(match self {
            Go => return None,
            Stand => "idle",
            Stalk => "stalk",
            Snap => "run_bite",
            GrazeStart => "graze_start",
            Graze => "graze",
            GrazeStop => "graze_stop",
            LieDown => "lie_down",
            Rest => "rest",
            GetUp => "get_up",
            Alert => "alert",
            Call => "call",
            Threat => "threat",
            Attack => match kind {
                Kind::CaveCrab => "pinch",
                Kind::IceEel => "strike",
                _ => "bite",
            },
            Feed => "feed",
            Tuck => "tuck",
            Tucked => "tucked",
            Untuck => "untuck",
            Vent => "vent",
            DrinkStart => "drink_start",
            Drink => "drink",
            DrinkStop => "drink_stop",
            Shake => "shake",
            Hurt => "hurt",
            Dead => "collapse",
        })
    }
}

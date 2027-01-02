//! How a player looks: what the character creator makes, the server keeps and everybody near them sees.
//! It changes nothing about how they move, fight or are paid.

use serde::{Deserialize, Serialize};

/// One of the people that everything worn is made to fit. The names are those of the models.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Build {
    #[default]
    BodyM,
    BodyF,
    BodyM2,
    BodyF2,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Hair {
    Bald,
    Crop,
    #[default]
    Short,
    Curls,
    Tail,
    Bun,
    Bob,
    Half,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Beard {
    #[default]
    None,
    Short,
    Full,
    Moustache,
}

/// Numbers that each have a name, so that one added later leaves old saves readable.
macro_rules! named {
    ($(#[$doc:meta])* $name:ident: $number:ty, $($field:ident)+) => {
        $(#[$doc])*
        #[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
        #[serde(default)]
        pub struct $name {
            $(pub $field: $number,)+
        }

        impl $name {
            pub fn each(&mut self) -> Vec<&mut $number> {
                vec![$(&mut self.$field),+]
            }
        }
    };
}

named! {
    /// Shares of other heads blended into the face, in hundredths. What is left is the body's own.
    /// The names are those of the blend shapes in `client/assets/character/looks`, after `head_`.
    Heads: u8, ada bela chen dov emil femi goro hana
}

named! {
    /// How far each feature is moved from the middle, -100 to 100. Also the names of blend shapes.
    Shape: i8, nose nose_wide nose_tip hook bridge chin chin_wide jaw cheeks cheekbones mouth mouth_high lips smile
        brow eye_open eye_slant eye_fold ears face_long old
}

named! {
    /// What is on the skin, each from 0 to 100.
    Marks: u8, stubble freckles blush liner shadow lipstick scar_brow scar_cheek scar_lip
}

named! {
    /// How heavily somebody is built, each from -100 to 100. `client/character/person_figure.gd` says what each widens.
    Figure: i8, build chest belly arms legs
}

pub type Rgb = [u8; 3];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Look {
    pub body: Build,
    pub heads: Heads,
    pub shape: Shape,
    pub figure: Figure,
    /// From fair, 0, to deep, 100.
    pub skin: u8,
    /// From cool to warm, -100 to 100.
    pub warmth: i8,
    pub hair: Hair,
    pub hair_colour: Rgb,
    /// How much of the hair has gone grey, 0 to 100.
    pub grey: u8,
    pub beard: Beard,
    pub eyes: Rgb,
    pub glasses: bool,
    pub marks: Marks,
    pub lip_colour: Rgb,
    pub shadow_colour: Rgb,
}

impl Default for Look {
    fn default() -> Self {
        Self {
            body: Build::default(),
            heads: Heads::default(),
            shape: Shape::default(),
            figure: Figure::default(),
            skin: 25,
            warmth: 0,
            hair: Hair::default(),
            hair_colour: [70, 50, 36],
            grey: 0,
            beard: Beard::default(),
            eyes: [104, 76, 44],
            glasses: false,
            marks: Marks::default(),
            lip_colour: [150, 60, 60],
            shadow_colour: [90, 70, 80],
        }
    }
}

/// Where a look is changed after the first time. Any point of these names, in whatever place it stands.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Work {
    /// Hair, beard, glasses and make-up.
    Stylist,
    /// Face, body, skin, eyes and scars.
    Clinic,
}

impl Work {
    pub const ALL: [Work; 2] = [Work::Stylist, Work::Clinic];

    pub fn at(point: &str) -> Option<Self> {
        Self::ALL.into_iter().find(|w| w.point() == point)
    }
    pub fn point(self) -> &'static str {
        match self {
            Work::Stylist => "term_stylist",
            Work::Clinic => "term_clinic",
        }
    }
    /// Credits for one visit, however much is changed.
    pub fn price(self) -> i64 {
        match self {
            Work::Stylist => 40,
            Work::Clinic => 250,
        }
    }
    /// On the map.
    pub fn name(self) -> &'static str {
        match self {
            Work::Stylist => "Stylist",
            Work::Clinic => "Clinic",
        }
    }
}

impl Look {
    /// No more heads than this go into one face.
    pub const HEADS: usize = 4;

    /// This look with only what is done there taken from `new`. `client/ui/screens/look_screen.gd` has the same list.
    pub fn changed_at(self, work: Work, new: Look) -> Look {
        // `style` gives the hair and make-up, `rest` everything else.
        let (style, rest) = match work {
            Work::Stylist => (new, self),
            Work::Clinic => (self, new),
        };
        Look {
            hair: style.hair,
            hair_colour: style.hair_colour,
            grey: style.grey,
            beard: style.beard,
            glasses: style.glasses,
            lip_colour: style.lip_colour,
            shadow_colour: style.shadow_colour,
            marks: Marks {
                stubble: style.marks.stubble,
                blush: style.marks.blush,
                liner: style.marks.liner,
                shadow: style.marks.shadow,
                lipstick: style.marks.lipstick,
                freckles: rest.marks.freckles,
                scar_brow: rest.marks.scar_brow,
                scar_cheek: rest.marks.scar_cheek,
                scar_lip: rest.marks.scar_lip,
            },
            body: rest.body,
            heads: rest.heads,
            shape: rest.shape,
            figure: rest.figure,
            skin: rest.skin,
            warmth: rest.warmth,
            eyes: rest.eyes,
        }
    }

    /// The same look with every number within its limits. Looks that come from players go through this.
    pub fn cleaned(mut self) -> Self {
        for x in self.shape.each().into_iter().chain(self.figure.each()) {
            *x = (*x).clamp(-100, 100);
        }
        for x in self.marks.each() {
            *x = (*x).min(100);
        }
        self.skin = self.skin.min(100);
        self.grey = self.grey.min(100);
        self.warmth = self.warmth.clamp(-100, 100);
        let mut shares = self.heads.each();
        // The largest stay. Of equal ones the first does, so that cleaning twice changes nothing.
        shares.sort_by_key(|x| std::cmp::Reverse(**x));
        for x in shares.iter_mut().skip(Self::HEADS) {
            **x = 0;
        }
        let total: u32 = shares.iter().map(|x| u32::from(**x)).sum();
        if total > 100 {
            for x in shares {
                *x = (u32::from(*x) * 100 / total) as u8;
            }
        }
        self
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_look_from_a_player_is_brought_within_limits_once_and_for_all() {
        let mut wild = Look { skin: 255, warmth: -128, grey: 200, ..Look::default() };
        wild.heads.each().into_iter().for_each(|x| *x = 255);
        wild.shape.each().into_iter().chain(wild.figure.each()).for_each(|x| *x = -128);
        wild.marks.each().into_iter().for_each(|x| *x = 255);
        let mut tame = wild.cleaned();
        assert_eq!(tame, tame.cleaned());
        assert_eq!((tame.skin, tame.warmth, tame.grey), (100, -100, 100));
        assert!(tame.shape.each().iter().chain(&tame.figure.each()).all(|x| **x == -100));
        assert!(tame.marks.each().iter().all(|x| **x == 100));
        let heads: Vec<u8> = tame.heads.each().into_iter().map(|x| *x).collect();
        assert_eq!(heads, [25, 25, 25, 25, 0, 0, 0, 0]);
    }

    #[test]
    fn a_look_saved_before_a_feature_existed_still_opens() {
        let old = r#"{"body":"body_f","shape":{"nose":-40},"hair":"bun","heads":{"chen":30}}"#;
        let look: Look = serde_json::from_str(old).unwrap();
        assert_eq!((look.body, look.hair, look.shape.nose, look.heads.chen), (Build::BodyF, Hair::Bun, -40, 30));
        assert_eq!((look.skin, look.shape.jaw), (Look::default().skin, 0));
        let text = serde_json::to_string(&look).unwrap();
        assert_eq!(serde_json::from_str::<Look>(&text).unwrap(), look);
    }
}

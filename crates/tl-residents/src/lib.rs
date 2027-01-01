//! The people of Tamber: named characters and what they remember, the six stories,
//! and the 5,000 simulated residents.
//!
//! The server plays the stories with `--preview stories`: see `crates/tl-server/src/tales.rs`. The
//! simulated residents come with them: see `residents.rs` beside it. This crate has no clock, network, storage or engine: the caller
//! passes in the time and what happened, and carries out what comes back. Money is only ever
//! *asked for* here ([`story::Notice::Pay`]); the ledger moves it.

pub mod cast;
pub mod clock;
pub mod crowd;
pub mod memory;
pub mod residents;
pub mod setting;
pub mod stage;
pub mod story;
pub mod ways;

pub use cast::{Character, Deed, Line};
pub use memory::Memories;
pub use residents::Population;
pub use setting::Setting;
pub use stage::Stages;
pub use story::{Story, StoryRun};

pub use tl_core::story::STORY_GOOD;

use std::{collections::BTreeMap, fmt, fs, path::Path};

/// Everything in `data/characters` and `data/stories`, loaded and checked against each other.
#[derive(Clone, Debug)]
pub struct Library {
    pub characters: BTreeMap<String, Character>,
    pub stories: BTreeMap<String, Story>,
    pub setting: Setting,
}

/// Every problem found, not just the first, so a writer can fix them in one go.
#[derive(Clone, Debug)]
pub struct DataErrors(pub Vec<String>);

impl fmt::Display for DataErrors {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0.join("\n"))
    }
}

impl std::error::Error for DataErrors {}

impl Library {
    /// `data` is the repository's `data` folder.
    pub fn load(data: &Path) -> Result<Self, DataErrors> {
        let mut errors = Vec::new();
        let characters = read_folder::<Character>(&data.join("characters"), |c| &c.id, &mut errors);
        let stories = read_folder::<Story>(&data.join("stories"), |s| &s.id, &mut errors);
        let folder = data.join("characters/setting");
        let places = read_file(&folder.join("places.ron"), &mut errors);
        let rules = read_file(&folder.join("residents.ron"), &mut errors);
        let spots = read_file::<crowd::Listed>(&folder.join("spots.ron"), &mut errors);
        let (Some(places), Some(rules), Some(spots)) = (places, rules, spots) else { return Err(DataErrors(errors)) };
        let library = Library { characters, stories, setting: Setting { places, rules, stands: spots.into_stands() } };
        library.check(&mut errors);
        if errors.is_empty() { Ok(library) } else { Err(DataErrors(errors)) }
    }

    fn check(&self, errors: &mut Vec<String>) {
        self.setting.check(&self.characters, errors);
        for c in self.characters.values() {
            c.check(&self.setting, errors);
        }
        for s in self.stories.values() {
            s.check(&self.characters, &self.setting, errors);
        }
        let mut seen = BTreeMap::new();
        for line in self.lines() {
            line.check(errors);
            if seen.insert(&line.id, ()).is_some() {
                errors.push(format!("line id {} is used twice", line.id));
            }
        }
    }

    /// Every spoken line, for subtitles, voice recording and checks.
    pub fn lines(&self) -> impl Iterator<Item = &Line> {
        self.characters
            .values()
            .flat_map(Character::lines)
            .chain(self.stories.values().flat_map(Story::lines))
            .chain(self.setting.rules.small_talk.iter().flat_map(|t| &t.lines))
    }
}

fn read_file<T: serde::de::DeserializeOwned>(path: &Path, errors: &mut Vec<String>) -> Option<T> {
    let options = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME);
    let result = fs::read_to_string(path)
        .map_err(|e| e.to_string())
        .and_then(|text| options.from_str(&text).map_err(|e| e.to_string()));
    match result {
        Ok(value) => Some(value),
        Err(e) => {
            errors.push(format!("{}: {e}", path.display()));
            None
        }
    }
}

fn read_folder<T: serde::de::DeserializeOwned>(
    folder: &Path,
    id: fn(&T) -> &String,
    errors: &mut Vec<String>,
) -> BTreeMap<String, T> {
    let mut found = BTreeMap::new();
    let entries = match fs::read_dir(folder) {
        Ok(entries) => entries,
        Err(e) => {
            errors.push(format!("{}: {e}", folder.display()));
            return found;
        }
    };
    let mut paths: Vec<_> = entries.flatten().map(|e| e.path()).collect();
    paths.sort();
    for path in paths.iter().filter(|p| p.extension().is_some_and(|e| e == "ron")) {
        let Some(value) = read_file::<T>(path, errors) else { continue };
        let key = id(&value).clone();
        if path.file_stem().is_none_or(|stem| stem != key.as_str()) {
            errors.push(format!("{}: id is {key}, which is not the file name", path.display()));
        }
        found.insert(key, value);
    }
    found
}

/// Spreads any number over the whole of u64. Used wherever people need to differ but repeat.
pub(crate) fn mix(mut x: u64) -> u64 {
    x = x.wrapping_add(0x9e37_79b9_7f4a_7c15);
    x = (x ^ (x >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
    x ^ (x >> 31)
}

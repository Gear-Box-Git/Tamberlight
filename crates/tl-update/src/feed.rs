//! What a release holds: every file, and the pieces each is made of. Written by `publish`, read by `install`.

use crate::{Error, Result};
use serde::{de, Deserialize, Deserializer, Serialize, Serializer};
use std::{collections::HashSet, fmt, io::Read};

pub const FORMAT: u32 = 1;
/// No piece is larger once unpacked, so that none can fill the memory.
pub const LARGEST_PIECE: u32 = 4 << 20;
const LARGEST_FEED: u64 = 64 << 20;
const LARGEST_GAME: u64 = 64 << 30;
/// Our own note of what is installed, which no release may bring.
pub const NOTE: &str = "installed.json";

#[derive(Clone, Copy, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct Sha(pub [u8; 32]);

impl Sha {
    pub fn of(data: &[u8]) -> Self {
        Self::from(ring::digest::digest(&ring::digest::SHA256, data))
    }

    pub fn parse(hex: &str) -> Option<Self> {
        let mut out = [0; 32];
        if hex.len() != 64 || !hex.bytes().all(|b| b.is_ascii_hexdigit()) {
            return None;
        }
        for (i, byte) in out.iter_mut().enumerate() {
            *byte = u8::from_str_radix(&hex[2 * i..2 * i + 2], 16).ok()?;
        }
        Some(Self(out))
    }
}

impl From<ring::digest::Digest> for Sha {
    fn from(d: ring::digest::Digest) -> Self {
        Self(d.as_ref().try_into().expect("SHA-256 has 32 bytes"))
    }
}

impl fmt::Display for Sha {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        self.0.iter().try_for_each(|b| write!(f, "{b:02x}"))
    }
}

impl fmt::Debug for Sha {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "{self}")
    }
}

impl Serialize for Sha {
    fn serialize<S: Serializer>(&self, s: S) -> std::result::Result<S::Ok, S::Error> {
        s.collect_str(self)
    }
}

impl<'de> Deserialize<'de> for Sha {
    fn deserialize<D: Deserializer<'de>>(d: D) -> std::result::Result<Self, D::Error> {
        Sha::parse(&String::deserialize(d)?).ok_or_else(|| de::Error::custom("not a SHA-256"))
    }
}

/// A part of one or more files. In the pack it is compressed with zstd, unless `packed` equals `size`.
#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Piece {
    pub sha: Sha,
    pub size: u32,
    /// Which of `Feed::packs` it is in, and where.
    pub pack: u16,
    pub at: u64,
    pub packed: u32,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct FileRow {
    /// With `/` between folders on every system.
    pub path: String,
    pub size: u64,
    pub sha: Sha,
    /// May be started, which Linux wants to know.
    #[serde(default)]
    pub run: bool,
    /// In order; each a place in `Feed::pieces`.
    pub pieces: Vec<u32>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Feed {
    pub format: u32,
    /// The line in version.txt.
    pub version: String,
    /// The file to start.
    pub program: String,
    /// Files of the same release that hold the pieces.
    pub packs: Vec<String>,
    pub pieces: Vec<Piece>,
    pub files: Vec<FileRow>,
    /// The newest launcher. Its path is only a name.
    #[serde(default)]
    pub launcher: Option<FileRow>,
}

impl Feed {
    pub fn size(&self) -> u64 {
        self.files.iter().map(|f| f.size).sum()
    }

    /// Reads and checks one. Everything in it is a claim until `check` has passed.
    pub fn read(data: &[u8]) -> Result<Self> {
        let bad = |why: String| Error::Damaged(format!("list of files: {why}"));
        let mut text = Vec::new();
        let plain = zstd::Decoder::new(data).map_err(|e| bad(e.to_string()))?;
        plain.take(LARGEST_FEED + 1).read_to_end(&mut text).map_err(|e| bad(e.to_string()))?;
        if text.len() as u64 > LARGEST_FEED {
            return Err(bad("far too long".into()));
        }
        #[derive(Deserialize)]
        struct Head {
            format: u32,
        }
        let head: Head = serde_json::from_slice(&text).map_err(|e| bad(e.to_string()))?;
        if head.format != FORMAT {
            return Err(Error::TooNew);
        }
        let feed: Self = serde_json::from_slice(&text).map_err(|e| bad(e.to_string()))?;
        feed.check().map_err(bad)?;
        Ok(feed)
    }

    pub fn write(&self) -> Vec<u8> {
        let text = serde_json::to_vec(self).expect("plain data");
        zstd::encode_all(&text[..], 19).expect("writing to memory")
    }

    pub fn check(&self) -> std::result::Result<(), String> {
        if let Some(p) = self.packs.iter().find(|p| !plain_name(p)) {
            return Err(format!("odd name {p:?}"));
        }
        for p in &self.pieces {
            let fits = (1..=LARGEST_PIECE).contains(&p.size) && (1..=p.size).contains(&p.packed);
            if !fits || p.pack as usize >= self.packs.len() || p.at > 1 << 40 {
                return Err(format!("odd piece {}", p.sha));
            }
        }
        let (mut names, mut folders, mut total) = (HashSet::new(), HashSet::new(), 0u64);
        for f in self.files.iter().chain(&self.launcher) {
            let mut sum = 0u64;
            for &i in &f.pieces {
                sum += u64::from(self.pieces.get(i as usize).ok_or("a piece that is not there")?.size);
            }
            if sum != f.size {
                return Err(format!("the pieces of {:?} do not add up", f.path));
            }
            total = total.saturating_add(sum);
        }
        if total > LARGEST_GAME {
            return Err("far too large".into());
        }
        for f in &self.files {
            if !safe_path(&f.path) {
                return Err(format!("odd path {:?}", f.path));
            }
            // Windows takes names that differ only in capitals for the same file.
            let low = f.path.to_lowercase();
            for (i, _) in low.match_indices('/') {
                folders.insert(low[..i].to_string());
            }
            if !names.insert(low) {
                return Err(format!("{:?} is there twice", f.path));
            }
        }
        if let Some(both) = names.iter().find(|n| folders.contains(*n)) {
            return Err(format!("{both:?} is a file and a folder"));
        }
        if self.launcher.as_ref().is_some_and(|l| !plain_name(&l.path)) {
            return Err("odd launcher".into());
        }
        if !self.files.iter().any(|f| f.path == self.program) {
            return Err("no program to start".into());
        }
        Ok(())
    }
}

/// Letters, digits, `.`, `_` and `-`, and not hidden: safe in an address and as a file name.
pub fn plain_name(name: &str) -> bool {
    (1..=100).contains(&name.len())
        && name.starts_with(|c: char| c.is_ascii_alphanumeric())
        && name.bytes().all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
}

/// True if the path stays inside the folder it is put in, on Windows too.
fn safe_path(path: &str) -> bool {
    let reserved = |part: &str| {
        let stem = part.split('.').next().unwrap_or("").trim_end().to_ascii_uppercase();
        let numbered = |with: &str| stem.strip_prefix(with).is_some_and(|n| n.chars().count() == 1);
        ["CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$"].contains(&&*stem) || numbered("COM") || numbered("LPT")
    };
    path.len() <= 200
        && !path.eq_ignore_ascii_case(NOTE)
        // What `install` calls a file that is not finished.
        && !path.to_ascii_lowercase().ends_with(".part")
        && path.split('/').all(|part| {
            !part.is_empty()
                && !part.starts_with('.')
                && !part.ends_with(['.', ' '])
                && !part.contains(|c: char| c.is_control() || "<>:\"|?*\\".contains(c))
                && !reserved(part)
        })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn feed() -> Feed {
        let sha = Sha::of(b"abc");
        Feed {
            format: FORMAT,
            version: "today".into(),
            program: "a/Game.exe".into(),
            packs: vec!["update-1.pack".into()],
            pieces: vec![Piece { sha, size: 3, pack: 0, at: 0, packed: 3 }],
            files: vec![FileRow { path: "a/Game.exe".into(), size: 3, sha, run: true, pieces: vec![0] }],
            launcher: None,
        }
    }

    fn with(change: impl FnOnce(&mut Feed)) -> Result<Feed> {
        let mut f = feed();
        change(&mut f);
        Feed::read(&f.write())
    }

    #[test]
    fn a_good_feed_comes_back_the_same() {
        assert_eq!(with(|_| ()).unwrap().files[0].sha, Sha::of(b"abc"));
    }

    #[test]
    fn paths_cannot_leave_the_folder() {
        let bad = [
            "../x", "a/../../x", "/etc/x", "C:/x", "C:x", "a\\..\\x", "a//x", "", "a/", ".", "x.", "x ", "NUL", "a/con.txt", "com1", "LPT1 .x",
            "x:stream", "installed.json", "Installed.JSON", "a/Game.pck.part", ".hidden", "a/\u{7}", "x?",
        ];
        for path in bad {
            let got = with(|f| {
                f.files[0].path = path.into();
                f.program = path.into();
            });
            assert!(matches!(got, Err(Error::Damaged(_))), "{path:?} was let through");
        }
        for path in ["HOW TO PLAY.txt", "data/a.b/c-d_e.ron", "consul.txt", "compass"] {
            assert!(safe_path(path), "{path:?} was refused");
        }
    }

    #[test]
    fn claims_that_do_not_hold_are_refused() {
        let changes: [fn(&mut Feed); 10] = [
            |f| f.files[0].size = 4,
            |f| f.files[0].pieces = vec![7],
            |f| f.pieces[0].pack = 1,
            |f| f.pieces[0].size = LARGEST_PIECE + 1,
            |f| f.pieces[0].packed = 4,
            |f| f.packs[0] = "../../elsewhere/x".into(),
            |f| f.program = "other".into(),
            |f| f.files.push(FileRow { path: "A/game.EXE".into(), ..f.files[0].clone() }),
            |f| f.files.push(FileRow { path: "a".into(), ..f.files[0].clone() }),
            |f| f.launcher = Some(FileRow { path: "../x".into(), ..f.files[0].clone() }),
        ];
        for (i, change) in changes.into_iter().enumerate() {
            assert!(matches!(with(change), Err(Error::Damaged(_))), "change {i} was let through");
        }
        assert_eq!(with(|f| f.format = 2).unwrap_err(), Error::TooNew);
        assert!(Feed::read(b"not zstd at all").is_err());
    }
}

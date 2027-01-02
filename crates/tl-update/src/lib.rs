//! Installs the game and fetches only what changed since. README.md says how it fits together.
//!
//! Everything that is downloaded is described by a `Feed`, which each release carries. Nothing is run, and nothing of
//! the installed game is touched, before every byte of the new one has been checked against it.

pub mod cut;
pub mod feed;
pub mod http;
pub mod install;
pub mod patience;
pub mod publish;
pub mod tidy;

/// Where releases come from. Nothing else is ever asked, except the file store that GitHub itself sends us on to.
pub const REPOSITORY: &str = "Gear-Box-Git/Tamberlight";

/// What can be installed: the game or the server by itself, for this system.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Product {
    Game,
    Server,
}

impl Product {
    /// The folder it lives in, beside the launcher.
    pub fn folder(self) -> &'static str {
        match self {
            Product::Game => "game",
            Product::Server => "server",
        }
    }

    /// The file in a release that describes it.
    pub fn feed_name(self) -> String {
        let system = if cfg!(windows) { "windows" } else { "linux" };
        format!("update-{}-{system}.json.zst", self.folder())
    }
}

/// What went wrong, in words for the player.
#[derive(Debug, Clone, PartialEq)]
pub enum Error {
    Offline(String),
    TooMany,
    NoRelease,
    Busy,
    AlreadyUpdating,
    Space { need: u64, have: u64 },
    Damaged(String),
    Stopped,
    TooNew,
    Disk(String),
    /// Another program did not let go of this file.
    Held(String),
    /// A virus scanner or a rule of Windows does not want this file.
    Refused(String),
}

impl std::error::Error for Error {}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        match self {
            Error::Offline(why) => write!(f, "Could not reach GitHub, where the game is kept. {why}"),
            Error::TooMany => write!(f, "GitHub has had too many questions from this network. Try again in an hour."),
            Error::NoRelease => write!(f, "No release of the game can be installed this way yet."),
            Error::Busy => write!(f, "Tamberlight or its server is still running. Close it, then try again."),
            Error::AlreadyUpdating => write!(f, "Tamberlight is already being updated in another window."),
            Error::Space { need, have } => {
                write!(f, "Not enough room on this drive: {} needed, {} free.", size(*need), size(*have))
            }
            Error::Damaged(what) => write!(f, "What arrived is not what was published ({what}), so it was not used."),
            Error::Stopped => write!(f, "Stopped. What has arrived is kept for next time."),
            Error::TooNew => write!(f, "This launcher is too old for the newest release. Download the new one."),
            Error::Held(file) => write!(
                f,
                "Another program is still using {file}. Most likely your antivirus is checking it. Wait a few minutes and try again, or restart the computer first. What has arrived is kept."
            ),
            Error::Refused(file) => write!(
                f,
                "Windows or your antivirus blocked {file}. Look in the antivirus under blocked files, allow Tamberlight there, then try again."
            ),
            Error::Disk(why) => write!(f, "A file could not be written or read. {why}"),
        }
    }
}

pub type Result<T> = std::result::Result<T, Error>;

/// Says which file a system error was about.
pub(crate) fn disk(path: &std::path::Path) -> impl Fn(std::io::Error) -> Error + '_ {
    move |e| Error::Disk(format!("{}: {e}", path.display()))
}

/// Bytes as a person reads them.
pub fn size(bytes: u64) -> String {
    match bytes {
        0..1_000_000 => format!("{} KB", bytes.div_ceil(1000)),
        1_000_000..1_000_000_000 => format!("{} MB", bytes.div_ceil(1_000_000)),
        _ => format!("{:.1} GB", bytes as f64 / 1e9),
    }
}

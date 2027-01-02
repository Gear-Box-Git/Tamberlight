//! What the launcher does, in a thread of its own or in the terminal.

use crate::{system, Options, AT_HOME};
use std::{
    path::PathBuf,
    process::{Child, Command, ExitCode},
    sync::{atomic::Ordering::Relaxed, Arc, Mutex},
    thread,
    time::{Duration, Instant},
};
use tl_update::{
    http::Release,
    install::{Home, Progress, Step},
    patience::{self, note, patient, Stop},
    size, Error, Product, Result,
};

/// What the window shows.
#[derive(Clone, Debug, PartialEq)]
pub enum Stage {
    /// Nothing is done yet. Asks where to put the game.
    Setup,
    Looking,
    /// `update` shows how far it is. True if there is a game to play meanwhile.
    Updating { to: String, can_play: bool },
    Ready { version: String },
    Starting,
    /// It ran, and has ended.
    Played,
    Failed { why: String, can_play: bool },
    AskRemove,
    Removing,
    Removed,
}

pub struct Shared {
    pub stage: Mutex<Stage>,
    pub progress: Progress,
    /// The player would rather play than wait for the update.
    pub play_now: std::sync::atomic::AtomicBool,
}

impl Shared {
    pub fn new(stage: Stage) -> Arc<Self> {
        Arc::new(Self { stage: Mutex::new(stage), progress: Progress::default(), play_now: Default::default() })
    }

    pub fn stage(&self) -> Stage {
        self.stage.lock().unwrap_or_else(|e| e.into_inner()).clone()
    }

    pub fn show(&self, stage: Stage) {
        note(&format!("{stage:?}"));
        *self.stage.lock().unwrap_or_else(|e| e.into_inner()) = stage;
    }
}

/// Brings what is installed up to date, or installs it. Returns the version if anything was done.
fn bring_up_to_date(o: &Options, home: &Home, check: bool, shared: &Shared) -> Result<Option<String>> {
    shared.show(Stage::Looking);
    let lock = home.lock()?;
    home.recover(&lock, &shared.progress)?;
    let installed = home.installed();
    let site = o.site();
    let releases = match home.releases(&site, &shared.progress) {
        // Playing needs no connection.
        Err(Error::Offline(_) | Error::TooMany) if installed.is_some() && !check => return Ok(None),
        other => other?,
    };
    let mend = || -> Option<Release> {
        // The one that is there, if it can still be had.
        let tag = installed.as_ref().map(|i| &i.release.tag);
        releases.iter().find(|r| Some(&r.tag) == tag).or(releases.first()).cloned()
    };
    let wanted = match &o.release {
        // Chosen by hand, so an older one is fine too.
        Some(tag) => Some(releases.iter().find(|r| r.tag == *tag).cloned().ok_or(Error::NoRelease)?),
        None => home.newer(&releases),
    };
    let release = match wanted {
        Some(r) => r,
        None if installed.is_some() && !check => return Ok(None),
        None => mend().ok_or(Error::NoRelease)?,
    };
    shared.show(Stage::Updating { to: release.tag.clone(), can_play: installed.is_some() });
    let feed = home.feed(&site, &release)?;
    home.update(&site, &release, &feed, &lock, &shared.progress)?;
    if home.product == Product::Game {
        settle(o, home, &release, &feed, shared);
    }
    Ok(Some(release.tag))
}

/// Puts the launcher beside the game and where the player looks for programs. The game is in place by now, so if
/// any of this fails, that is no reason to say so: the next update tries again.
fn settle(o: &Options, home: &Home, release: &Release, feed: &tl_update::feed::Feed, shared: &Shared) {
    let own = home.root.join(if cfg!(windows) { format!("{AT_HOME}.exe") } else { AT_HOME.into() });
    let Ok(running) = std::env::current_exe() else { return };
    if !own.exists() {
        if let Err(e) = patient(&shared.progress, &own, patience::LONG, Stop::Heed, || std::fs::copy(&running, &own)) {
            return note(&format!("the launcher was not put beside the game: {e}"));
        }
    }
    if let Err(e) = home.launcher(&o.site(), release, feed, &own, &shared.progress) {
        note(&format!("the launcher itself was not updated: {e}"));
    }
    // Tests leave the desktop alone.
    if o.shortcuts {
        if let Err(e) = system::settle(&own, &home.root, feed.size()) {
            note(&format!("no shortcut was made: {e}"));
        }
    }
}

fn start(home: &Home, progress: &Progress) -> Result<Child> {
    let program = home.program().ok_or(Error::Damaged("the game is not whole".into()))?;
    let folder = home.current();
    patient(progress, &program, patience::LONG, Stop::Ignore, || Command::new(&program).current_dir(&folder).spawn())
}

/// Starts the game and says how that went. The window hides meanwhile.
fn play(home: &Home, shared: &Shared) {
    shared.show(Stage::Starting);
    let began = Instant::now();
    let mut game = match start(home, &shared.progress) {
        Ok(game) => game,
        Err(e) => return shared.show(Stage::Failed { why: e.to_string(), can_play: false }),
    };
    // A game that cannot start ends at once. After this it is on its own.
    while began.elapsed() < Duration::from_secs(40) {
        match game.try_wait() {
            Ok(None) => thread::sleep(Duration::from_millis(200)),
            Ok(Some(how)) if !how.success() => {
                note(&format!("the game ended at once: {how}"));
                let why = "Tamberlight closed by itself. It needs a graphics card with Vulkan: try the newest driver from the card's maker, \
                           or let Check files look for damage."
                    .into();
                return shared.show(Stage::Failed { why, can_play: true });
            }
            _ => break,
        }
    }
    shared.show(Stage::Played);
}

/// For the window. `folder` is where the player wants it, if they were asked.
pub fn go(o: Arc<Options>, shared: Arc<Shared>, folder: PathBuf, check: bool) {
    shared.progress.stop.store(false, Relaxed);
    shared.play_now.store(false, Relaxed);
    patience::open_log(&folder);
    note(&format!("--- {} {}, {} {}, folder {}", env!("CARGO_PKG_NAME"), env!("CARGO_PKG_VERSION"), std::env::consts::OS, std::env::consts::ARCH, folder.display()));
    shared.show(Stage::Looking);
    thread::spawn(move || {
        let home = Home::new(folder, o.home.product);
        let first = home.installed().is_none();
        match bring_up_to_date(&o, &home, check, &shared) {
            Ok(Some(version)) if first || check || !o.start => shared.show(Stage::Ready { version }),
            Ok(None) if !o.start => shared.show(Stage::Ready { version: String::new() }),
            Ok(_) => play(&home, &shared),
            Err(Error::Stopped) if shared.play_now.load(Relaxed) => play(&home, &shared),
            Err(e) => shared.show(Stage::Failed { why: e.to_string(), can_play: home.installed().is_some() && e != Error::AlreadyUpdating }),
        }
    });
}

pub fn only_play(o: &Options, shared: Arc<Shared>, folder: PathBuf) {
    let home = Home::new(folder, o.home.product);
    shared.show(Stage::Starting);
    thread::spawn(move || play(&home, &shared));
}

pub fn remove(o: Arc<Options>, shared: Arc<Shared>) {
    shared.show(Stage::Removing);
    thread::spawn(move || match uninstall(&o, &shared.progress) {
        Ok(()) => shared.show(Stage::Removed),
        Err(e) => shared.show(Stage::Failed { why: e.to_string(), can_play: false }),
    });
}

fn uninstall(o: &Options, progress: &Progress) -> Result<()> {
    patience::open_log(&o.home.root);
    let lock = o.home.lock()?;
    o.home.uninstall(&lock, progress)?;
    drop(lock);
    patience::close_log();
    let _ = std::fs::remove_file(o.home.root.join(patience::LOG_NAME));
    if o.home.product == Product::Game {
        system::unsettle(&o.home.root, AT_HOME, o.shortcuts);
    }
    Ok(())
}

pub fn in_terminal(o: &Options) -> ExitCode {
    let shared = Shared::new(Stage::Looking);
    if o.uninstall {
        return match uninstall(o, &shared.progress) {
            Ok(()) => {
                println!("Removed. Anything of yours that was in {} is still there.", o.home.root.display());
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("{e}");
                ExitCode::FAILURE
            }
        };
    }
    if o.look {
        // Shows that this system can reach GitHub and trusts it, which the tests on one computer cannot.
        return match o.site().releases(o.home.product).map(|r| o.home.newer(&r)) {
            Ok(Some(r)) => {
                println!("{} of {} can be installed.", r.tag, r.published);
                ExitCode::SUCCESS
            }
            Ok(None) => {
                println!("GitHub answered, and has nothing newer to install.");
                ExitCode::SUCCESS
            }
            Err(e @ Error::TooMany) => {
                println!("GitHub answered. {e}");
                ExitCode::SUCCESS
            }
            Err(e) => {
                eprintln!("{e}");
                ExitCode::FAILURE
            }
        };
    }
    println!("Folder: {}", o.home.root.display());
    patience::open_log(&o.home.root);
    let done = thread::scope(|s| {
        let all = s.spawn(|| bring_up_to_date(o, &o.home, o.check, &shared));
        let (mut last, mut waits) = ((Step::Looking, 101), false);
        while !all.is_finished() {
            let (step, total) = (shared.progress.step(), shared.progress.total.load(Relaxed));
            let part = (shared.progress.done.load(Relaxed) * 100).checked_div(total).unwrap_or(0).min(100) / 10 * 10;
            if total > 0 && (step, part) != last {
                last = (step, part);
                println!("{} {}, {part}%", words(step), size(total));
            }
            let now = shared.progress.waiting.load(Relaxed) > 0;
            if now && !waits {
                println!("{WAITING}");
            }
            waits = now;
            thread::sleep(Duration::from_millis(100));
        }
        all.join().unwrap_or(Err(Error::Stopped))
    });
    match done {
        Ok(Some(version)) => println!("{version} is installed."),
        Ok(None) => println!("Nothing newer to install."),
        Err(e) => {
            note(&format!("failed: {e}"));
            eprintln!("{e}");
            if let Some(log) = patience::log_path() {
                eprintln!("The log: {}", log.display());
            }
            return ExitCode::FAILURE;
        }
    }
    if o.home.product == Product::Server {
        let how = if cfg!(windows) { "start-server.bat" } else { "start-server.sh" };
        println!("Start the server with {}", o.home.current().join(how).display());
    }
    if o.start {
        if let Err(e) = start(&o.home, &shared.progress) {
            eprintln!("{e}");
            return ExitCode::FAILURE;
        }
    }
    ExitCode::SUCCESS
}

/// While another program holds a file.
pub const WAITING: &str = if cfg!(windows) { "Waiting for Windows to finish checking a file" } else { "Waiting for another program to let go of a file" };

pub fn words(step: Step) -> &'static str {
    match step {
        Step::Looking => "Looking for the newest version",
        Step::Comparing => "Comparing with what you have:",
        Step::Downloading => "Downloading",
        Step::Checking => "Checking",
        Step::Swapping => "Putting it in place",
    }
}

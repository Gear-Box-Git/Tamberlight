#![cfg_attr(windows, windows_subsystem = "windows")]
//! The installer and launcher, one program. README.md says what players see and what each option does.

mod draw;
mod system;
mod window;
mod work;

use std::{path::PathBuf, process::ExitCode};
use tl_update::{http::Site, install::Home, Product};

const HELP: &str = "Installs Tamberlight, keeps it up to date and starts it.

  --folder FOLDER   where to install, or where it is installed
  --server          the server by itself, without a window: installs or updates it, and does not start it
  --no-window       say what happens in the terminal
  --no-start        do not start the game afterwards
  --release TAG     this release, whatever is newest
  --check           read every file, and fetch again what is damaged or missing
  --uninstall       remove the game; saved games and settings stay
  --look            only ask GitHub for the newest release, and say what it is
  --local PORT      for tests: releases from a server on this computer, and no shortcuts
  --shortcuts       for tests: make them all the same";

/// What the program goes by once installed. By this name it knows that it is at home.
const AT_HOME: &str = "tamberlight-launcher";

pub struct Options {
    pub home: Home,
    /// Opened from where it was downloaded to, so ask before doing anything.
    pub setup: bool,
    pub window: bool,
    pub start: bool,
    pub check: bool,
    pub uninstall: bool,
    pub look: bool,
    pub release: Option<String>,
    pub local: Option<u16>,
    pub shortcuts: bool,
}

impl Options {
    pub fn site(&self) -> Site {
        self.local.map_or_else(Site::github, Site::local)
    }
}

fn read(mut args: impl Iterator<Item = String>) -> Result<Option<Options>, String> {
    let own = std::env::current_exe().map_err(|e| e.to_string())?;
    let beside = own.parent().map(PathBuf::from).unwrap_or_default();
    let at_home = own.file_stem().is_some_and(|n| n.eq_ignore_ascii_case(AT_HOME));
    let (mut folder, mut product) = (None, Product::Game);
    let (mut window, mut start, mut check, mut uninstall, mut look, mut local, mut shortcuts) = (true, true, false, false, false, None, false);
    let mut release = None;
    while let Some(a) = args.next() {
        let mut value = || args.next().ok_or(format!("{a} needs a value"));
        match &*a {
            "--folder" => folder = Some(PathBuf::from(value()?)),
            "--server" => (product, window, start) = (Product::Server, false, false),
            "--no-window" => window = false,
            "--no-start" => start = false,
            "--check" => check = true,
            "--uninstall" => uninstall = true,
            "--look" => (look, window) = (true, false),
            "--release" => release = Some(value()?),
            "--shortcuts" => shortcuts = true,
            "--local" => local = Some(value()?.parse().map_err(|_| "--local takes a port")?),
            "--help" | "-h" => return Ok(None),
            _ => return Err(format!("unknown option {a}; try --help")),
        }
    }
    let setup = folder.is_none() && !at_home && window;
    let usual = if at_home || product == Product::Server { beside } else { system::usual_folder() };
    let root = std::path::absolute(folder.unwrap_or(usual)).map_err(|e| e.to_string())?;
    Ok(Some(Options { home: Home::new(root, product), setup, window, start, check, uninstall, look, release, local, shortcuts: shortcuts || local.is_none() }))
}

fn main() -> ExitCode {
    system::use_terminal();
    let mut args = std::env::args().skip(1).peekable();
    // To look at the window without one, in every state it has.
    if args.peek().is_some_and(|a| a == "--pictures") {
        return window::pictures(&PathBuf::from(args.nth(1).unwrap_or_default()));
    }
    let options = match read(args) {
        Ok(Some(o)) => o,
        Ok(None) => {
            println!("{HELP}");
            return ExitCode::SUCCESS;
        }
        Err(e) => {
            eprintln!("{e}");
            return ExitCode::FAILURE;
        }
    };
    if options.window && system::has_screen() {
        return window::run(options);
    }
    work::in_terminal(&options)
}

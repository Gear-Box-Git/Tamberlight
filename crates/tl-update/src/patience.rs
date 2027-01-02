//! Waits for other programs to let go of a file. On Windows a virus scanner opens every new program the moment it is
//! written, and until it has read it all, nobody else may open, rename or delete it. That passes by itself, so it is
//! no reason to stop. What happens goes into a log, for when it does not pass.

use crate::{disk, install::Progress, Error, Result};
use std::{
    fs::{self, File, OpenOptions},
    io::{self, Write},
    path::{Path, PathBuf},
    sync::{atomic::Ordering::Relaxed, Mutex},
    thread,
    time::{Duration, Instant},
};

/// How long a scanner may take, in milliseconds. A slow one needs half a minute for a large program.
pub const LONG: u64 = 90_000;
/// For what may also mean that the game runs, or that we are not allowed.
pub const SHORT: u64 = 8_000;

/// What to do when a file stays busy.
#[derive(Clone, Copy, PartialEq)]
pub enum Stop {
    /// The player may stop it.
    Heed,
    /// Half way through a swap it has to go on.
    Ignore,
}

/// Another program has the file open, as Windows says it: in use, partly locked, shown in memory, or still being
/// deleted. Access denied is what it says for a folder with an open file in it, and for some scanners.
fn held(e: &io::Error) -> bool {
    cfg!(windows) && matches!(e.raw_os_error(), Some(5 | 32 | 33 | 145 | 303 | 1224))
}

/// The scanner did not like the file, or Windows is told to run only what it knows.
pub fn refused(e: &io::Error) -> bool {
    cfg!(windows) && matches!(e.raw_os_error(), Some(225 | 226 | 1260 | 4551))
}

/// Does it, again and again while another program holds the file.
pub fn patient<T>(progress: &Progress, path: &Path, most: u64, stop: Stop, what: impl FnMut() -> io::Result<T>) -> Result<T> {
    wait(progress, path, most, stop, held, what)
}

fn wait<T>(progress: &Progress, path: &Path, most: u64, stop: Stop, held: fn(&io::Error) -> bool, mut what: impl FnMut() -> io::Result<T>) -> Result<T> {
    let (began, most) = (Instant::now(), Duration::from_millis(most.min(progress.patience.load(Relaxed))));
    let (mut pause, mut shown) = (20, false);
    let done = loop {
        match what() {
            Err(e) if held(&e) && began.elapsed() < most => {
                if stop == Stop::Heed && progress.stop.load(Relaxed) {
                    break Err(Error::Stopped);
                }
                // Most are over before anybody could read about them.
                if !shown && began.elapsed() > Duration::from_millis(700) {
                    shown = true;
                    progress.waiting.fetch_add(1, Relaxed);
                    note(&format!("waiting for {}: {e}", path.display()));
                }
                thread::sleep(Duration::from_millis(pause));
                pause = (pause * 2).min(500);
            }
            Err(e) if held(&e) => {
                note(&format!("gave up on {} after {} s: {e}", path.display(), began.elapsed().as_secs()));
                break Err(Error::Held(name(path)));
            }
            Err(e) if refused(&e) => {
                note(&format!("{}: {e}", path.display()));
                break Err(Error::Refused(name(path)));
            }
            other => break other.map_err(disk(path)),
        }
    };
    if shown {
        progress.waiting.fetch_sub(1, Relaxed);
        if done.is_ok() {
            note(&format!("got {} after {:.1} s", path.display(), began.elapsed().as_secs_f32()));
        }
    }
    done
}

pub fn name(path: &Path) -> String {
    let name = path.file_name().unwrap_or(path.as_os_str()).to_string_lossy();
    name.strip_suffix(".part").unwrap_or(&name).to_string()
}

static LOG: Mutex<Option<(PathBuf, File)>> = Mutex::new(None);
pub const LOG_NAME: &str = "install-log.txt";

/// Keeps a log in this folder, or among the temporary files if that cannot be.
pub fn open_log(folder: &Path) {
    let open = |folder: &Path| {
        fs::create_dir_all(folder).ok()?;
        let path = folder.join(LOG_NAME);
        // Years of starts must not fill the disk.
        let long = fs::metadata(&path).is_ok_and(|m| m.len() > 500_000);
        let file = OpenOptions::new().create(true).write(true).append(!long).truncate(long).open(&path).ok()?;
        Some((path, file))
    };
    let mut log = LOG.lock().unwrap_or_else(|e| e.into_inner());
    if log.as_ref().is_none_or(|(path, _)| path.parent() != Some(folder)) {
        *log = open(folder).or_else(|| open(&std::env::temp_dir().join("Tamberlight")));
    }
}

/// Lets go of the log, so that its folder can be deleted.
pub fn close_log() {
    *LOG.lock().unwrap_or_else(|e| e.into_inner()) = None;
}

pub fn log_path() -> Option<PathBuf> {
    LOG.lock().unwrap_or_else(|e| e.into_inner()).as_ref().map(|(path, _)| path.clone())
}

pub fn note(text: &str) {
    if let Some((_, file)) = &mut *LOG.lock().unwrap_or_else(|e| e.into_inner()) {
        let _ = writeln!(file, "{} {text}\r", now());
    }
}

/// Like 2027-01-02 09:48:36, in UTC.
fn now() -> String {
    let s = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |d| d.as_secs());
    let (days, s) = (s / 86400, s % 86400);
    // Years that begin in March, so that the odd day comes last.
    let z = days + 719_468;
    let (era, of_era) = (z / 146_097, z % 146_097);
    let year = (of_era - of_era / 1460 + of_era / 36_524 - of_era / 146_096) / 365;
    let day = of_era - (365 * year + year / 4 - year / 100);
    let m = (5 * day + 2) / 153;
    let (d, month) = (day - (153 * m + 2) / 5 + 1, if m < 10 { m + 3 } else { m - 9 });
    format!("{}-{month:02}-{d:02} {:02}:{:02}:{:02}", era * 400 + year + u64::from(month < 3), s / 3600, s / 60 % 60, s % 60)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn busy(e: &io::Error) -> bool {
        e.raw_os_error() == Some(32)
    }

    #[test]
    fn waits_while_it_is_held_and_says_so() {
        let (p, began) = (Progress::default(), Instant::now());
        let mut seen = false;
        let got = wait(&p, Path::new("a/x.exe.part"), LONG, Stop::Heed, busy, || {
            seen |= p.waiting.load(Relaxed) > 0;
            if began.elapsed() < Duration::from_millis(1500) { Err(io::Error::from_raw_os_error(32)) } else { Ok(7) }
        });
        assert_eq!((got, seen, p.waiting.load(Relaxed)), (Ok(7), true, 0));
    }

    #[test]
    fn gives_up_in_the_end_or_when_told() {
        let p = Progress::default();
        let never = || Err::<(), _>(io::Error::from_raw_os_error(32));
        assert_eq!(wait(&p, Path::new("a/x.exe.part"), 50, Stop::Heed, busy, never), Err(Error::Held("x.exe".into())));
        p.stop.store(true, Relaxed);
        assert_eq!(wait(&p, Path::new("x"), LONG, Stop::Heed, busy, never), Err(Error::Stopped));
        // Another kind of trouble does not pass, so there is no wait.
        let began = Instant::now();
        assert!(matches!(wait(&p, Path::new("x"), LONG, Stop::Ignore, busy, || Err::<(), _>(io::Error::from_raw_os_error(2))), Err(Error::Disk(_))));
        assert!(began.elapsed() < Duration::from_secs(1));
    }

    #[test]
    fn the_log_has_the_right_day() {
        let n = now();
        assert!(n.starts_with("20") && n.len() == 19, "{n}");
    }
}

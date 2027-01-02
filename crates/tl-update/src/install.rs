//! Puts a release in place. In the folder that the player chose:
//!
//! - `game/`   what is installed, with a note (`installed.json`) of what that is
//! - `next/`   the new one while it is being put together; files that are not finished end in `.part`
//! - `old/`    the last one, for the moment that it takes to swap the two
//! - `lock`    held while anything changes
//!
//! `next` is filled from pieces of the installed game and from the download, and checked. Only then do the folders
//! swap. Stopped at any moment, by the player or by a power cut, the next start either goes on with `next` or finishes
//! the swap. A file that we did not put there is never deleted: it moves along to the new folder.

use crate::{
    disk,
    feed::{Feed, FileRow, Piece, Sha, NOTE},
    http::{Release, Site},
    Error, Product, Result,
};
use rayon::prelude::*;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fs::{self, File, OpenOptions, TryLockError},
    io::{self, Read, Seek, SeekFrom, Write},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicBool, AtomicU64, AtomicU8, Ordering::Relaxed},
        Mutex,
    },
    thread,
    time::Duration,
};

/// Asked for at once, over this many connections.
const RANGE: u64 = 4 << 20;
const CONNECTIONS: usize = 6;
/// Small gaps between wanted pieces are fetched too, since asking again takes longer.
const GAP: u64 = 64 << 10;
const TRIES: u32 = 6;
const LARGEST_FEED: u64 = 64 << 20;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(u8)]
pub enum Step {
    Looking,
    Comparing,
    Downloading,
    Checking,
    Swapping,
}

/// What the window shows while `update` runs, and how it is told to stop.
#[derive(Default)]
pub struct Progress {
    step: AtomicU8,
    pub done: AtomicU64,
    pub total: AtomicU64,
    pub stop: AtomicBool,
}

impl Progress {
    pub fn step(&self) -> Step {
        [Step::Looking, Step::Comparing, Step::Downloading, Step::Checking, Step::Swapping][self.step.load(Relaxed) as usize]
    }

    fn begin(&self, step: Step, total: u64) {
        self.done.store(0, Relaxed);
        self.total.store(total, Relaxed);
        self.step.store(step as u8, Relaxed);
    }

    fn go_on(&self) -> Result<()> {
        if self.stop.load(Relaxed) {
            return Err(Error::Stopped);
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Installed {
    pub release: Release,
    pub feed: Feed,
}

pub struct Home {
    /// The folder that the player chose.
    pub root: PathBuf,
    pub product: Product,
}

/// Held while anything in the folder changes.
pub struct Lock(#[allow(dead_code)] File);

impl Home {
    pub fn new(root: impl Into<PathBuf>, product: Product) -> Self {
        Self { root: root.into(), product }
    }

    pub fn current(&self) -> PathBuf {
        self.root.join(self.product.folder())
    }

    fn next(&self) -> PathBuf {
        self.root.join(format!("{}-next", self.product.folder()))
    }

    fn old(&self) -> PathBuf {
        self.root.join(format!("{}-old", self.product.folder()))
    }

    pub fn lock(&self) -> Result<Lock> {
        fs::create_dir_all(&self.root).map_err(disk(&self.root))?;
        let path = self.root.join("lock");
        let file = OpenOptions::new().write(true).create(true).truncate(false).open(&path).map_err(disk(&path))?;
        match file.try_lock() {
            Ok(()) => Ok(Lock(file)),
            Err(TryLockError::WouldBlock) => Err(Error::AlreadyUpdating),
            Err(TryLockError::Error(e)) => Err(disk(&path)(e)),
        }
    }

    /// What is installed and looks whole. `repair` and `update` look closer.
    pub fn installed(&self) -> Option<Installed> {
        let folder = self.current();
        let note = read_note(&folder)?;
        let whole = |f: &FileRow| fs::metadata(folder.join(&f.path)).is_ok_and(|m| m.is_file() && m.len() == f.size);
        note.feed.files.iter().all(whole).then_some(note)
    }

    /// The program to start.
    pub fn program(&self) -> Option<PathBuf> {
        Some(self.current().join(self.installed()?.feed.program))
    }

    /// The release to move to, if any. Never goes back to an older one, for example when a release is withdrawn,
    /// because saves may not open in it. Test releases are for those who have one, and for everybody while there is
    /// nothing else.
    pub fn newer(&self, releases: &[Release]) -> Option<Release> {
        let Some(now) = read_note(&self.current()).map(|n| n.release) else {
            return releases.iter().find(|r| !r.test).or(releases.first()).cloned();
        };
        releases.iter().find(|r| (now.test || !r.test) && r.published > now.published).cloned()
    }

    /// Finishes a swap that was cut short. Call with the lock, before looking at what is installed.
    pub fn recover(&self, _: &Lock) -> Result<()> {
        let (current, next, old) = (self.current(), self.next(), self.old());
        if !old.exists() {
            return Ok(());
        }
        if !current.exists() {
            // The note is written last, so with it `next` is whole.
            let from = if read_note(&next).is_some() { &next } else { &old };
            rename(from, &current)?;
        }
        if old.exists() {
            self.clear_old()?;
        }
        Ok(())
    }

    /// Moves what we did not put in `old` to the folder that took its place, and deletes the rest.
    fn clear_old(&self) -> Result<()> {
        let (current, old) = (self.current(), self.old());
        let mut ours = HashSet::from([NOTE.to_string()]);
        for folder in [&current, &old] {
            ours.extend(read_note(folder).into_iter().flat_map(|n| n.feed.files).map(|f| f.path));
        }
        if carry(&old, &current, "", &ours)? {
            return fs::remove_dir_all(&old).map_err(disk(&old));
        }
        // Something of the player's is in both folders. Keep the old one under a name of its own.
        let kept = (1..).map(|n| self.root.join(format!("{}-kept-{n}", self.product.folder()))).find(|p| !p.exists());
        rename(&old, &kept.expect("a free number"))
    }

    /// Fetches the description of a release.
    pub fn feed(&self, site: &Site, release: &Release) -> Result<Feed> {
        let name = self.product.feed_name();
        let data = again(&Progress::default(), || {
            let data = site.file(&release.tag, &name, LARGEST_FEED)?;
            if release.sha.is_some_and(|sha| sha != Sha::of(&data)) {
                return Err(Error::Damaged(name.clone()));
            }
            Ok(data)
        })?;
        Feed::read(&data)
    }

    /// Makes `current` hold exactly the release, and whatever the player keeps there. Also mends an installed one.
    pub fn update(&self, site: &Site, release: &Release, feed: &Feed, _: &Lock, progress: &Progress) -> Result<()> {
        let (current, next) = (self.current(), self.next());
        let had = read_note(&current);
        fs::create_dir_all(&next).map_err(disk(&next))?;
        clean(&next, "", &feed.files.iter().map(|f| f.path.clone()).collect())?;
        progress.begin(Step::Comparing, feed.size());

        // Where each piece can be had without downloading it.
        let mut here: HashMap<Sha, (PathBuf, u64)> = HashMap::new();
        let mut same: HashMap<Sha, PathBuf> = HashMap::new();
        for f in had.iter().flat_map(|n| &n.feed.files) {
            let (path, mut at) = (current.join(&f.path), 0);
            for p in f.pieces.iter().filter_map(|&i| had.as_ref()?.feed.pieces.get(i as usize)) {
                here.entry(p.sha).or_insert_with(|| (path.clone(), at));
                at += u64::from(p.size);
            }
            same.entry(f.sha).or_insert(path);
        }
        let room = fs4::available_space(&self.root).map_err(disk(&self.root))?;
        let started: u64 = feed.files.iter().map(|f| fs::metadata(part(&next, f)).map_or(0, |m| used(&m))).sum();
        let need: u64 = feed.files.iter().filter(|f| !same.contains_key(&f.sha) && !next.join(&f.path).exists()).map(|f| f.size).sum();
        let need = need.saturating_sub(started) + (50 << 20);
        if need > room {
            return Err(Error::Space { need, have: room });
        }

        // Files that are already there, whole, and then pieces.
        let wanted: Mutex<BTreeMap<InPack, (u32, Vec<Place>)>> = Mutex::default();
        feed.files.par_iter().try_for_each(|f| {
            let path = next.join(&f.path);
            let folder = path.parent().expect("is in a folder");
            fs::create_dir_all(folder).map_err(disk(folder))?;
            if path.exists() {
                if hash(&path, progress)? == (f.size, f.sha) {
                    return Ok(());
                }
                fs::remove_file(&path).map_err(disk(&path))?;
            }
            if let Some(from) = same.get(&f.sha) {
                if hash(from, progress).is_ok_and(|h| h == (f.size, f.sha)) {
                    // A second name for the same file costs no room. Nothing writes to it under either name.
                    if fs::hard_link(from, &path).is_err() {
                        fs::copy(from, &path).map_err(disk(&path))?;
                    }
                    return set_run(&path, f.run);
                }
                progress.go_on()?;
            }
            let path = part(&next, f);
            let out = OpenOptions::new().read(true).write(true).create(true).truncate(false).open(&path).map_err(disk(&path))?;
            out.set_len(f.size).map_err(disk(&path))?;
            let mut at = 0;
            let places: Vec<(u32, u64)> = f
                .pieces
                .iter()
                .map(|&i| {
                    at += u64::from(feed.pieces[i as usize].size);
                    (i, at - u64::from(feed.pieces[i as usize].size))
                })
                .collect();
            places.par_iter().try_for_each(|&(i, at)| {
                progress.go_on()?;
                let p = &feed.pieces[i as usize];
                let have = |path: &Path, at: u64| read_at(path, at, p.size).ok().filter(|d| Sha::of(d) == p.sha);
                if have(&path, at).is_none() {
                    match here.get(&p.sha).and_then(|(path, at)| have(path, *at)) {
                        Some(data) => write_at(&path, at, &data)?,
                        None => {
                            let mut wanted = wanted.lock().unwrap_or_else(|e| e.into_inner());
                            wanted.entry((p.pack, p.at)).or_insert((i, Vec::new())).1.push((path.clone(), at));
                        }
                    }
                }
                progress.done.fetch_add(u64::from(p.size), Relaxed);
                Ok(())
            })
        })?;

        let wanted: Vec<(&Piece, Vec<Place>)> =
            wanted.into_inner().unwrap_or_else(|e| e.into_inner()).into_values().map(|(i, places)| (&feed.pieces[i as usize], places)).collect();
        download(site, &release.tag, feed, &wanted, progress)?;

        progress.begin(Step::Checking, feed.size());
        feed.files.par_iter().try_for_each(|f| {
            let (from, to) = (part(&next, f), next.join(&f.path));
            if to.exists() {
                progress.done.fetch_add(f.size, Relaxed);
                return Ok(());
            }
            if hash(&from, progress)? != (f.size, f.sha) {
                let _ = fs::remove_file(&from);
                return Err(Error::Damaged(f.path.clone()));
            }
            set_run(&from, f.run)?;
            OpenOptions::new().write(true).open(&from).and_then(|f| f.sync_all()).map_err(disk(&from))?;
            rename(&from, &to)
        })?;
        progress.go_on()?;
        progress.begin(Step::Swapping, 0);
        if let Some(had) = &had {
            in_use(&current, &had.feed)?;
        }
        let note = next.join(NOTE);
        let text = serde_json::to_vec(&Installed { release: release.clone(), feed: feed.clone() }).expect("plain data");
        let half = self.root.join(format!("{NOTE}.part"));
        File::create(&half).and_then(|mut f| f.write_all(&text).and_then(|()| f.sync_all())).map_err(disk(&half))?;
        rename(&half, &note)?;
        sync_folder(&next);
        self.swap()
    }

    fn swap(&self) -> Result<()> {
        let (current, next, old) = (self.current(), self.next(), self.old());
        if current.exists() {
            // Windows refuses this while a program in it runs.
            rename(&current, &old).map_err(|_| Error::Busy)?;
        }
        if let Err(e) = rename(&next, &current) {
            if old.exists() {
                rename(&old, &current)?;
            }
            return Err(e);
        }
        sync_folder(&self.root);
        if old.exists() {
            // The new one is in place. If a file of the old one cannot go yet, the next start tries again.
            let _ = self.clear_old();
        }
        Ok(())
    }

    /// Fetches the newest launcher beside `to`, checks it, and puts it in place. True if it was not the same already.
    pub fn launcher(&self, site: &Site, release: &Release, feed: &Feed, to: &Path, progress: &Progress) -> Result<bool> {
        let Some(row) = &feed.launcher else { return Ok(false) };
        if hash(to, progress).is_ok_and(|h| h == (row.size, row.sha)) {
            return Ok(false);
        }
        let new = to.with_extension("new");
        File::create(&new).and_then(|f| f.set_len(row.size)).map_err(disk(&new))?;
        let (mut at, mut wanted) = (0, BTreeMap::new());
        for p in row.pieces.iter().map(|&i| &feed.pieces[i as usize]) {
            wanted.entry((p.pack, p.at)).or_insert((p, Vec::new())).1.push((new.clone(), at));
            at += u64::from(p.size);
        }
        let wanted: Vec<_> = wanted.into_values().collect();
        let fetched = download(site, &release.tag, feed, &wanted, progress).and_then(|()| {
            if hash(&new, progress)? != (row.size, row.sha) {
                return Err(Error::Damaged(row.path.clone()));
            }
            set_run(&new, true)?;
            File::open(&new).and_then(|f| if cfg!(windows) { Ok(()) } else { f.sync_all() }).map_err(disk(&new))
        });
        if let Err(e) = fetched {
            let _ = fs::remove_file(&new);
            return Err(e);
        }
        replace_program(&new, to)?;
        Ok(true)
    }

    /// Deletes what we installed, and leaves what the player put there. Saves and settings are elsewhere.
    pub fn uninstall(&self, lock: &Lock) -> Result<()> {
        self.recover(lock)?;
        let (current, next) = (self.current(), self.next());
        if let Some(note) = read_note(&current) {
            in_use(&current, &note.feed)?;
            // Programs first: if one still runs, nothing else has gone yet.
            let (programs, rest): (Vec<_>, Vec<_>) = note.feed.files.iter().partition(|f| program(f));
            for f in programs.into_iter().chain(rest) {
                let path = current.join(&f.path);
                match fs::remove_file(&path) {
                    Err(e) if e.kind() == io::ErrorKind::PermissionDenied && program(f) => return Err(Error::Busy),
                    Err(e) if e.kind() != io::ErrorKind::NotFound => return Err(disk(&path)(e)),
                    _ => {}
                }
            }
            for log in ["frame-rate.txt", "look-cost.txt", "speed-test.txt", NOTE] {
                let _ = fs::remove_file(current.join(log));
            }
        }
        remove_empty(&current);
        if next.exists() {
            fs::remove_dir_all(&next).map_err(disk(&next))?;
        }
        Ok(())
    }
}

/// A file, and where in it a piece goes.
type Place = (PathBuf, u64);
/// Which pack a piece is in, and where.
type InPack = (u16, u64);

fn download(site: &Site, tag: &str, feed: &Feed, wanted: &[(&Piece, Vec<Place>)], progress: &Progress) -> Result<()> {
    progress.begin(Step::Downloading, wanted.iter().map(|(p, _)| u64::from(p.packed)).sum());
    let mut ranges: Vec<&[(&Piece, Vec<Place>)]> = Vec::new();
    let mut from = 0;
    for i in 1..=wanted.len() {
        let (first, last) = (wanted[from].0, wanted[i - 1].0);
        let joins = wanted.get(i).is_some_and(|(p, _)| {
            p.pack == last.pack
                && p.at >= last.at + u64::from(last.packed)
                && p.at - (last.at + u64::from(last.packed)) <= GAP
                && p.at + u64::from(p.packed) - first.at <= RANGE
        });
        if !joins {
            ranges.push(&wanted[from..i]);
            from = i;
        }
    }
    let (turn, failed) = (AtomicU64::new(0), Mutex::new(None));
    thread::scope(|s| {
        for _ in 0..CONNECTIONS.min(ranges.len()) {
            s.spawn(|| {
                while let Some(range) = ranges.get(turn.fetch_add(1, Relaxed) as usize) {
                    if failed.lock().unwrap_or_else(|e| e.into_inner()).is_some() {
                        return;
                    }
                    // What has arrived stays, and the next try asks for the rest.
                    let mut rest = *range;
                    if let Err(e) = again(progress, || fetch(site, tag, feed, &mut rest, progress)) {
                        failed.lock().unwrap_or_else(|e| e.into_inner()).get_or_insert(e);
                        return;
                    }
                }
            });
        }
    });
    failed.into_inner().unwrap_or_else(|e| e.into_inner()).map_or(Ok(()), Err)
}

/// Fetches neighbouring pieces in one go, and writes each one as soon as it is whole and right.
fn fetch(site: &Site, tag: &str, feed: &Feed, rest: &mut &[(&Piece, Vec<Place>)], progress: &Progress) -> Result<()> {
    let (Some((first, _)), Some((last, _))) = (rest.first(), rest.last()) else { return Ok(()) };
    let (from, to) = (first.at, last.at + u64::from(last.packed));
    let (mut have, mut start) = (Vec::new(), from);
    let counted = AtomicU64::new(0);
    let done = site.part(tag, &feed.packs[first.pack as usize], from, to - from, &mut |some| {
        progress.go_on()?;
        have.extend_from_slice(some);
        progress.done.fetch_add(some.len() as u64, Relaxed);
        counted.fetch_add(some.len() as u64, Relaxed);
        while let Some((p, places)) = rest.first() {
            let begin = (p.at - start) as usize;
            let end = begin + p.packed as usize;
            if have.len() < end {
                break;
            }
            let data = unpack(p, &have[begin..end])?;
            for (path, at) in places {
                write_at(path, *at, &data)?;
            }
            have.drain(..end);
            start += end as u64;
            *rest = &rest[1..];
            counted.fetch_sub((counted.load(Relaxed)).min(u64::from(p.packed)), Relaxed);
        }
        Ok(())
    });
    // Take back what was counted but has to come again, or lay between the pieces.
    progress.done.fetch_sub(counted.load(Relaxed), Relaxed);
    done
}

fn unpack(p: &Piece, data: &[u8]) -> Result<Vec<u8>> {
    let plain = if p.packed == p.size { Ok(data.to_vec()) } else { zstd::bulk::decompress(data, p.size as usize) };
    plain.ok().filter(|d| d.len() == p.size as usize && Sha::of(d) == p.sha).ok_or_else(|| Error::Damaged("a piece of the game".into()))
}

/// Tries again after what may pass: a bad line, or a piece damaged on its way.
fn again<T>(progress: &Progress, mut what: impl FnMut() -> Result<T>) -> Result<T> {
    let mut tries = 0;
    loop {
        match what() {
            Err(Error::Offline(_) | Error::Damaged(_)) if tries + 1 < TRIES => {
                let wait = if cfg!(debug_assertions) { 10 } else { 500 << tries };
                for _ in 0..wait / 10 {
                    progress.go_on()?;
                    thread::sleep(Duration::from_millis(10));
                }
                tries += 1;
            }
            done => return done,
        }
    }
}

fn read_note(folder: &Path) -> Option<Installed> {
    let note: Installed = serde_json::from_slice(&fs::read(folder.join(NOTE)).ok()?).ok()?;
    note.feed.check().ok()?;
    Some(note)
}

fn part(next: &Path, f: &FileRow) -> PathBuf {
    next.join(format!("{}.part", f.path))
}

/// Size and SHA-256.
fn hash(path: &Path, progress: &Progress) -> Result<(u64, Sha)> {
    let mut f = File::open(path).map_err(disk(path))?;
    let (mut sum, mut size, mut some) = (ring::digest::Context::new(&ring::digest::SHA256), 0, vec![0; 1 << 20]);
    loop {
        progress.go_on()?;
        let n = f.read(&mut some).map_err(disk(path))?;
        if n == 0 {
            return Ok((size, sum.finish().into()));
        }
        sum.update(&some[..n]);
        size += n as u64;
        progress.done.fetch_add(n as u64, Relaxed);
    }
}

fn read_at(path: &Path, at: u64, size: u32) -> io::Result<Vec<u8>> {
    let mut f = File::open(path)?;
    f.seek(SeekFrom::Start(at))?;
    let mut data = vec![0; size as usize];
    f.read_exact(&mut data)?;
    Ok(data)
}

fn write_at(path: &Path, at: u64, data: &[u8]) -> Result<()> {
    let mut f = OpenOptions::new().write(true).open(path).map_err(disk(path))?;
    f.seek(SeekFrom::Start(at)).and_then(|_| f.write_all(data)).map_err(disk(path))
}

/// Room a half filled file really takes.
#[cfg(unix)]
fn used(m: &fs::Metadata) -> u64 {
    std::os::unix::fs::MetadataExt::blocks(m) * 512
}

#[cfg(not(unix))]
fn used(m: &fs::Metadata) -> u64 {
    m.len()
}

/// Windows lets virus scanners hold a new file for a moment.
fn rename(from: &Path, to: &Path) -> Result<()> {
    let tries = if cfg!(windows) { 30 } else { 1 };
    for _ in 1..tries {
        if fs::rename(from, to).is_ok() {
            return Ok(());
        }
        thread::sleep(Duration::from_millis(100));
    }
    fs::rename(from, to).map_err(disk(from))
}

fn sync_folder(path: &Path) {
    if cfg!(unix) {
        let _ = File::open(path).and_then(|f| f.sync_all());
    }
}

#[cfg(unix)]
fn set_run(path: &Path, run: bool) -> Result<()> {
    use std::os::unix::fs::PermissionsExt;
    fs::set_permissions(path, fs::Permissions::from_mode(if run { 0o755 } else { 0o644 })).map_err(disk(path))
}

#[cfg(not(unix))]
fn set_run(_: &Path, _: bool) -> Result<()> {
    Ok(())
}

fn program(f: &FileRow) -> bool {
    f.run || f.path.ends_with(".exe")
}

/// Both systems refuse to open a program for writing while it runs.
fn in_use(folder: &Path, feed: &Feed) -> Result<()> {
    for f in feed.files.iter().filter(|f| program(f)) {
        match OpenOptions::new().append(true).open(folder.join(&f.path)) {
            Err(e) if e.kind() == io::ErrorKind::NotFound => {}
            Err(e) if [io::ErrorKind::ExecutableFileBusy, io::ErrorKind::PermissionDenied].contains(&e.kind()) || e.raw_os_error() == Some(32) => {
                return Err(Error::Busy);
            }
            _ => {}
        }
    }
    Ok(())
}

/// A program that runs can be renamed on both systems, but not replaced on Windows.
fn replace_program(new: &Path, to: &Path) -> Result<()> {
    let old = to.with_extension("old");
    let _ = fs::remove_file(&old);
    if cfg!(windows) && to.exists() {
        rename(to, &old)?;
        if let Err(e) = rename(new, to) {
            rename(&old, to)?;
            return Err(e);
        }
        let _ = fs::remove_file(&old);
        return Ok(());
    }
    rename(new, to)
}

/// Deletes what is in `next` but not in the feed, such as what is left of an older update.
fn clean(folder: &Path, under: &str, ours: &HashSet<String>) -> Result<()> {
    let here = folder.join(under);
    for e in fs::read_dir(&here).map_err(disk(&here))? {
        let e = e.map_err(disk(&here))?;
        let name = e.file_name().to_string_lossy().to_string();
        let path = if under.is_empty() { name } else { format!("{under}/{name}") };
        let is_folder = e.file_type().map_err(disk(&here))?.is_dir();
        if is_folder {
            clean(folder, &path, ours)?;
            let _ = fs::remove_dir(e.path());
        } else if !ours.contains(path.strip_suffix(".part").unwrap_or(&path)) {
            fs::remove_file(e.path()).map_err(disk(&e.path()))?;
        }
    }
    Ok(())
}

/// Moves what is not ours from one folder to the other. False if something had to stay, because its place is taken.
fn carry(from: &Path, to: &Path, under: &str, ours: &HashSet<String>) -> Result<bool> {
    let (here, mut all) = (from.join(under), true);
    for e in fs::read_dir(&here).map_err(disk(&here))? {
        let e = e.map_err(disk(&here))?;
        let Ok(name) = e.file_name().into_string() else {
            all = false;
            continue;
        };
        let path = if under.is_empty() { name } else { format!("{under}/{name}") };
        if ours.contains(&path) {
            continue;
        }
        let (folder, goal) = (format!("{path}/"), to.join(&path));
        if e.file_type().map_err(disk(&here))?.is_dir() && ours.iter().any(|o| o.starts_with(&folder)) {
            all &= carry(from, to, &path, ours)?;
        } else if goal.symlink_metadata().is_ok() {
            all = false;
        } else {
            if let Some(parent) = goal.parent() {
                fs::create_dir_all(parent).map_err(disk(parent))?;
            }
            rename(&e.path(), &goal)?;
        }
    }
    Ok(all)
}

fn remove_empty(folder: &Path) {
    for e in fs::read_dir(folder).into_iter().flatten().flatten() {
        if e.file_type().is_ok_and(|t| t.is_dir()) {
            remove_empty(&e.path());
        }
    }
    let _ = fs::remove_dir(folder);
}

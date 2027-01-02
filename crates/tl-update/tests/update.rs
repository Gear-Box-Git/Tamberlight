//! Releases are made, served by a small web server on this computer that can misbehave, installed and updated.

use std::{
    collections::HashMap,
    fs,
    io::{BufRead, BufReader, Write},
    net::{TcpListener, TcpStream},
    path::{Path, PathBuf},
    sync::{
        atomic::{AtomicU64, Ordering::SeqCst},
        Arc, Mutex,
    },
    thread,
};
use tl_update::{
    feed::{Feed, Sha},
    http::{Release, Site},
    install::{Home, Progress},
    publish::{publish, Build},
    Error, Product,
};

#[derive(Default)]
struct Shelf {
    /// By "tag/name".
    files: Mutex<HashMap<String, Vec<u8>>>,
    /// In the order they came out.
    tags: Mutex<Vec<(String, bool)>>,
    sent: AtomicU64,
    /// How often each stretch of a file was asked for, by the file and where the stretch ends.
    asked: Mutex<HashMap<(String, usize), u32>>,
    fault: Mutex<Fault>,
}

/// What the server does wrong.
#[derive(Default, Clone, Copy, PartialEq, Debug)]
enum Fault {
    #[default]
    None,
    /// Every second answer for the same stretch ends half way, the first one too.
    CutsOff,
    /// Every second one has a wrong byte in it.
    Garbles,
    /// Every answer has.
    AlwaysGarbles,
    /// After so many more bytes, nothing any more.
    DiesAfter(u64),
    /// Sends the whole file whatever was asked.
    IgnoresRange,
    /// Answers the first two questions for the releases with an error.
    BusyAtFirst,
    /// Sends everybody on to another site.
    SendsAway,
}

struct Server {
    shelf: Arc<Shelf>,
    port: u16,
}

impl Server {
    fn start() -> Self {
        let listener = TcpListener::bind("127.0.0.1:0").unwrap();
        let (shelf, port) = (Arc::new(Shelf::default()), listener.local_addr().unwrap().port());
        let for_all = shelf.clone();
        thread::spawn(move || {
            for stream in listener.incoming().flatten() {
                let shelf = for_all.clone();
                thread::spawn(move || while answer(&stream, &shelf, port).is_some() {});
            }
        });
        Self { shelf, port }
    }

    fn site(&self) -> Site {
        Site::local(self.port)
    }

    fn fault(&self, fault: Fault) {
        self.shelf.asked.lock().unwrap().clear();
        *self.shelf.fault.lock().unwrap() = fault;
    }

    /// Bytes sent since last asked.
    fn sent(&self) -> u64 {
        self.shelf.sent.swap(0, SeqCst)
    }

    fn release(&self, tag: &str, test: bool, game: &Path, launcher: Option<PathBuf>) {
        let out = game.with_extension("release");
        let name = Product::Game.feed_name().replace("update-", "").replace(".json.zst", "");
        let build = Build { name, folder: game.into(), program: "Game.exe".into(), launcher };
        publish(&[build], &out, 300_000).unwrap();
        for f in fs::read_dir(&out).unwrap().flatten() {
            self.shelf.files.lock().unwrap().insert(format!("{tag}/{}", f.file_name().to_string_lossy()), fs::read(f.path()).unwrap());
        }
        fs::remove_dir_all(out).unwrap();
        self.shelf.tags.lock().unwrap().push((tag.into(), test));
    }
}

fn answer(mut stream: &TcpStream, shelf: &Shelf, port: u16) -> Option<()> {
    let mut lines = BufReader::new(stream).lines();
    let ask = lines.next()?.ok()?;
    let mut range = None;
    for line in lines {
        let line = line.ok()?.to_lowercase();
        if let Some(r) = line.strip_prefix("range: bytes=") {
            let (from, to) = r.split_once('-')?;
            range = Some((from.parse::<usize>().ok()?, to.parse::<usize>().ok()?));
        }
        if line.is_empty() {
            break;
        }
    }
    let path = ask.split(' ').nth(1)?;
    let mut say = |status: &str, more: &str, body: &[u8], length: usize| {
        write!(stream, "HTTP/1.1 {status}\r\nContent-Length: {length}\r\n{more}\r\n").ok()?;
        stream.write_all(body).ok()?;
        (body.len() == length).then_some(())
    };
    if path.starts_with("/releases") {
        if *shelf.fault.lock().unwrap() == Fault::BusyAtFirst {
            let mut asked = shelf.asked.lock().unwrap();
            let times = asked.entry(("/releases".into(), 0)).or_default();
            *times += 1;
            if *times <= 2 {
                return say("502 Bad Gateway", "", b"", 0);
            }
        }
        let files = shelf.files.lock().unwrap();
        let rows: Vec<_> = shelf.tags.lock().unwrap().iter().enumerate().map(|(n, (tag, test))| {
            let assets: Vec<_> = files.iter().filter_map(|(k, v)| {
                let name = k.strip_prefix(&format!("{tag}/"))?;
                Some(serde_json::json!({"name": name, "digest": format!("sha256:{}", Sha::of(v))}))
            }).collect();
            serde_json::json!({"tag_name": tag, "published_at": format!("2027-01-{:02}T00:00:00Z", n + 1), "prerelease": test, "draft": false, "assets": assets})
        }).collect();
        let text = serde_json::to_vec(&rows).unwrap();
        return say("200 OK", "", &text, text.len());
    }
    let fault = *shelf.fault.lock().unwrap();
    if let Some(file) = path.strip_prefix("/download/") {
        // As GitHub does, to an address of its own.
        let to = if fault == Fault::SendsAway { "http://example.com/x".into() } else { format!("http://127.0.0.1:{port}/store/{file}") };
        return say("302 Found", &format!("Location: {to}\r\n"), b"", 0);
    }
    let Some(data) = shelf.files.lock().unwrap().get(path.strip_prefix("/store/")?).cloned() else { return say("404 Not Found", "", b"", 0) };
    let (from, to) = range.unwrap_or((0, data.len() - 1));
    let mut part = data[from..=to].to_vec();
    // Each stretch by itself: many are fetched at once, and one count for all could spoil every try at the same one.
    let odd = {
        let mut asked = shelf.asked.lock().unwrap();
        let times = asked.entry((path.to_string(), to)).or_default();
        *times += 1;
        *times % 2 == 1
    };
    let before = shelf.sent.fetch_add(part.len() as u64, SeqCst);
    let length = part.len();
    match fault {
        Fault::CutsOff if odd => part.truncate(length / 2),
        Fault::Garbles if odd => part[length / 2] ^= 1,
        Fault::AlwaysGarbles => part[length / 2] ^= 1,
        Fault::DiesAfter(n) if before + length as u64 > n => part.truncate(n.saturating_sub(before) as usize),
        Fault::IgnoresRange => return say("200 OK", "", &data, data.len()),
        _ => {}
    }
    match range {
        Some(_) => say("206 Partial Content", "", &part, length),
        None => say("200 OK", "", &part, length),
    }
}

struct Folder(PathBuf);

impl Folder {
    fn new(name: &str) -> Self {
        // A space and a letter that is not English, as in many real paths.
        let path = std::env::temp_dir().join(format!("tl update é {name} {}", std::process::id()));
        let _ = fs::remove_dir_all(&path);
        fs::create_dir_all(&path).unwrap();
        Self(path)
    }
}

impl Drop for Folder {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

/// Looks random, so it does not get smaller.
fn noise(seed: u64, n: usize) -> Vec<u8> {
    let mut x = seed.wrapping_mul(0x9e37_79b9_7f4a_7c15) | 1;
    (0..n)
        .map(|_| {
            x ^= x << 13;
            x ^= x >> 7;
            x ^= x << 17;
            x as u8
        })
        .collect()
}

/// A game of a few files. `n` is its version: a large file changes in the middle, a small one wholly.
fn game(at: &Path, n: u64) -> PathBuf {
    let folder = at.join(format!("game-{n}"));
    let put = |name: &str, data: &[u8]| {
        let path = folder.join(name);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, data).unwrap();
    };
    put("version.txt", format!("version {n}\n").as_bytes());
    put("Game.exe", &noise(1, 400_000));
    let mut big = noise(2, 5 << 20);
    big[3_000_000..3_000_100].copy_from_slice(&noise(n + 100, 100));
    put("Game.pck", &big);
    put("data/ships/tern.ron", b"the same in every version");
    put("data/new.ron", &noise(n + 200, 1000));
    put(&format!("data/only-{n}.ron"), b"x");
    put("data/empty.ron", b"");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(folder.join("Game.exe"), fs::Permissions::from_mode(0o755)).unwrap();
    }
    folder
}

fn tree(at: &Path) -> HashMap<String, Vec<u8>> {
    fn walk(root: &Path, at: &Path, out: &mut HashMap<String, Vec<u8>>) {
        for e in fs::read_dir(at).unwrap().flatten() {
            if e.file_type().unwrap().is_dir() {
                walk(root, &e.path(), out);
            } else {
                out.insert(e.path().strip_prefix(root).unwrap().to_string_lossy().replace('\\', "/"), fs::read(e.path()).unwrap());
            }
        }
    }
    let mut out = HashMap::new();
    walk(at, at, &mut out);
    out
}

/// What the launcher does.
fn bring_up_to_date(home: &Home, site: &Site, progress: &Progress) -> Result<Option<Release>, Error> {
    let lock = home.lock()?;
    home.recover(&lock, progress)?;
    let Some(release) = home.newer(&home.releases(site, progress)?) else { return Ok(None) };
    let feed = home.feed(site, &release)?;
    home.update(site, &release, &feed, &lock, progress)?;
    Ok(Some(release))
}

fn go(home: &Home, server: &Server) -> Result<Option<Release>, Error> {
    bring_up_to_date(home, &server.site(), &Progress::default())
}

/// The installed game is exactly this one, with `more` beside it, and nothing is left over.
fn holds(home: &Home, game: &Path, more: &[&str]) {
    let mut got = tree(&home.current());
    assert!(got.remove("installed.json").is_some());
    for name in more {
        assert!(got.remove(*name).is_some(), "{name} is gone");
    }
    let want = tree(game);
    let names = |t: &HashMap<String, Vec<u8>>| t.keys().cloned().collect::<std::collections::BTreeSet<_>>();
    assert_eq!(names(&got), names(&want));
    assert!(got == want, "a file differs");
    let mut beside: Vec<_> = fs::read_dir(&home.root).unwrap().flatten().map(|e| e.file_name().to_string_lossy().to_string()).collect();
    beside.sort();
    assert_eq!(beside, ["game", "lock"]);
    assert!(home.installed().is_some());
}

struct Scene {
    folder: Folder,
    server: Server,
    home: Home,
}

impl Scene {
    fn new(name: &str) -> Self {
        let folder = Folder::new(name);
        let home = Home::new(folder.0.join("home"), Product::Game);
        Self { folder, server: Server::start(), home }
    }

    fn release(&self, n: u64) -> PathBuf {
        let game = game(&self.folder.0, n);
        self.server.release(&format!("test-{n}"), true, &game, None);
        game
    }

    fn go(&self) -> Result<Option<Release>, Error> {
        go(&self.home, &self.server)
    }
}

#[test]
fn installs_then_fetches_only_what_changed() {
    let s = Scene::new("small");
    let one = s.release(1);
    assert_eq!(s.go().unwrap().unwrap().tag, "test-1");
    holds(&s.home, &one, &[]);
    assert!(s.server.sent() > 5 << 20);
    assert_eq!(s.go().unwrap(), None);
    assert_eq!(s.server.sent(), 0);
    let two = s.release(2);
    s.go().unwrap();
    holds(&s.home, &two, &[]);
    let sent = s.server.sent();
    assert!(sent < 1_200_000, "fetched {sent} bytes for one changed piece of 1 MB");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        assert_eq!(fs::metadata(s.home.program().unwrap()).unwrap().permissions().mode() & 0o777, 0o755);
    }
}

#[test]
fn what_the_player_put_there_stays() {
    let s = Scene::new("keeps");
    s.release(1);
    s.go().unwrap();
    let mine = ["frame-rate.txt", "tamberlight-world/world.tlsave", "data/ships/mine.ron"];
    for m in mine {
        let path = s.home.current().join(m);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        fs::write(path, m).unwrap();
    }
    let two = s.release(2);
    s.go().unwrap();
    holds(&s.home, &two, &mine);
    s.home.uninstall(&s.home.lock().unwrap(), &Progress::default()).unwrap();
    let left = tree(&s.home.current());
    assert_eq!(left.len(), 2, "{:?}", left.keys()); // the log goes with the game
    assert_eq!(left["tamberlight-world/world.tlsave"], mine[1].as_bytes());
}

#[test]
fn a_bad_line_only_costs_time() {
    for fault in [Fault::CutsOff, Fault::Garbles] {
        let s = Scene::new(&format!("{fault:?}"));
        let one = s.release(1);
        s.server.fault(fault);
        s.go().unwrap();
        holds(&s.home, &one, &[]);
    }
}

#[test]
fn what_is_wrong_is_never_used() {
    let s = Scene::new("wrong");
    let one = s.release(1);
    s.go().unwrap();
    s.release(2);
    for fault in [Fault::AlwaysGarbles, Fault::IgnoresRange, Fault::SendsAway, Fault::DiesAfter(0)] {
        s.server.fault(fault);
        s.server.sent();
        let got = s.go().unwrap_err();
        assert!(matches!(got, Error::Damaged(_) | Error::Offline(_)), "{fault:?}: {got:?}");
        assert_eq!(s.home.installed().unwrap().release.tag, "test-1");
        assert_eq!(fs::read(s.home.current().join("version.txt")).unwrap(), b"version 1\n");
    }
    // A feed that is not the one the release page names, though it is sound in itself.
    s.server.fault(Fault::None);
    let releases = s.server.site().releases(Product::Game).unwrap();
    let name = Product::Game.feed_name();
    {
        let mut files = s.server.shelf.files.lock().unwrap();
        let other = files[&format!("test-1/{name}")].clone();
        files.insert(format!("test-2/{name}"), other);
    }
    assert_eq!(s.home.feed(&s.server.site(), &releases[0]).unwrap_err(), Error::Damaged(name));
    let _ = one;
}

#[test]
fn a_stopped_download_goes_on_where_it_was() {
    let s = Scene::new("stopped");
    let one = s.release(1);
    s.server.fault(Fault::DiesAfter(3_500_000));
    assert!(matches!(s.go().unwrap_err(), Error::Offline(_)));
    assert!(s.home.installed().is_none() && !s.home.current().exists());
    s.server.fault(Fault::None);
    s.server.sent();
    s.go().unwrap();
    holds(&s.home, &one, &[]);
    let sent = s.server.sent();
    assert!(sent < 4_500_000, "fetched {sent} bytes again");

    // By the player, before it began.
    let two = s.release(2);
    let progress = Progress::default();
    progress.stop.store(true, SeqCst);
    assert_eq!(bring_up_to_date(&s.home, &s.server.site(), &progress).unwrap_err(), Error::Stopped);
    assert_eq!(s.home.installed().unwrap().release.tag, "test-1");
    // What is left of one update does not disturb the next one.
    let three = s.release(3);
    s.go().unwrap();
    holds(&s.home, &three, &[]);
    let _ = two;
}

#[test]
fn a_swap_cut_short_is_finished() {
    let s = Scene::new("swap");
    let one = s.release(1);
    s.go().unwrap();
    fs::write(s.home.current().join("mine.txt"), "mine").unwrap();
    let two = s.release(2);
    // The new one whole in `next`, as at the moment before the swap.
    let other = Home::new(s.folder.0.join("other"), Product::Game);
    go(&other, &s.server).unwrap();
    let (current, next, old) = (s.home.current(), s.home.root.join("game-next"), s.home.root.join("game-old"));

    // Cut between the two renames.
    fs::rename(&current, &old).unwrap();
    fs::rename(other.current(), &next).unwrap();
    s.home.recover(&s.home.lock().unwrap(), &Progress::default()).unwrap();
    holds(&s.home, &two, &["mine.txt"]);

    // Cut after both.
    go(&other, &s.server).unwrap();
    fs::rename(&current, &old).unwrap();
    fs::rename(other.current(), &current).unwrap();
    s.home.recover(&s.home.lock().unwrap(), &Progress::default()).unwrap();
    holds(&s.home, &two, &["mine.txt"]);

    // The new one not whole: the old one comes back.
    fs::rename(&current, &old).unwrap();
    fs::create_dir(&next).unwrap();
    fs::write(next.join("Game.pck.part"), "half").unwrap();
    s.home.recover(&s.home.lock().unwrap(), &Progress::default()).unwrap();
    assert!(s.home.installed().is_some() && current.join("mine.txt").exists());

    // The player's own file in both: neither is lost.
    fs::create_dir(&old).unwrap();
    fs::write(old.join("mine.txt"), "older").unwrap();
    s.home.recover(&s.home.lock().unwrap(), &Progress::default()).unwrap();
    assert_eq!(fs::read(s.home.root.join("game-kept-1/mine.txt")).unwrap(), b"older");
    assert_eq!(fs::read(current.join("mine.txt")).unwrap(), b"mine");
    let _ = one;
}

#[test]
fn damage_is_mended() {
    let s = Scene::new("mend");
    let one = s.release(1);
    s.go().unwrap();
    s.server.sent();
    let site = s.server.site();
    let mend = || {
        let lock = s.home.lock().unwrap();
        let release = site.releases(Product::Game).unwrap().remove(0);
        let feed = s.home.feed(&site, &release).unwrap();
        s.home.update(&site, &release, &feed, &lock, &Progress::default()).unwrap();
        holds(&s.home, &one, &[]);
    };
    // A wrong byte, which its size does not show, and a file that is gone, which a quick look does.
    let pck = s.home.current().join("Game.pck");
    let mut data = fs::read(&pck).unwrap();
    data[1_500_000] ^= 1;
    fs::write(&pck, data).unwrap();
    assert!(s.home.installed().is_some());
    mend();
    assert!(s.server.sent() < 1_300_000);
    fs::remove_file(s.home.current().join("data/new.ron")).unwrap();
    assert!(s.home.installed().is_none());
    mend();
    // The note itself.
    fs::write(s.home.current().join("installed.json"), "{").unwrap();
    assert!(s.home.installed().is_none());
    mend();
}

#[test]
fn which_release_is_for_whom() {
    let s = Scene::new("which");
    let release = |tag: &str, day: u8, test| Release { tag: tag.into(), published: format!("2027-01-{day:02}T00:00:00Z"), test, sha: None };
    let (a, b, c) = (release("test-1", 1, true), release("v1", 2, false), release("test-2", 3, true));
    let pick = |home: &Home, all: &[&Release]| home.newer(&all.iter().map(|r| (*r).clone()).collect::<Vec<_>>()).map(|r| r.tag);
    // A new player gets the finished game once there is one.
    assert_eq!(pick(&s.home, &[&a]).unwrap(), "test-1");
    assert_eq!(pick(&s.home, &[&c, &b, &a]).unwrap(), "v1");
    assert_eq!(pick(&s.home, &[]), None);
    // Someone with a test build goes on getting them, and never goes back.
    s.release(1);
    s.go().unwrap();
    assert_eq!(pick(&s.home, &[&c, &b, &a]).unwrap(), "test-2");
    assert_eq!(pick(&s.home, &[&a]), None);
    assert_eq!(pick(&s.home, &[]), None);
}

#[test]
fn only_one_at_a_time_and_never_under_a_running_game() {
    let s = Scene::new("busy");
    s.release(1);
    let held = s.home.lock().unwrap();
    assert_eq!(s.go().unwrap_err(), Error::AlreadyUpdating);
    drop(held);
    #[cfg(target_os = "linux")]
    {
        // A real program, so that it can run. Not one of the small tools: on newer systems those are all one
        // program, which does not work under another name.
        let game = s.folder.0.join("game-9");
        fs::create_dir(&game).unwrap();
        fs::copy("/bin/bash", game.join("Game.exe")).unwrap();
        fs::write(game.join("version.txt"), "9").unwrap();
        s.server.release("test-9", true, &game, None);
        s.go().unwrap();
        let waits = ["-c", "read -r line"];
        let mut running = std::process::Command::new(s.home.program().unwrap()).args(waits).stdin(std::process::Stdio::piped()).spawn().unwrap();
        let two = s.release(10);
        assert!(running.try_wait().unwrap().is_none(), "the stand-in for the game did not run");
        assert_eq!(s.go().unwrap_err(), Error::Busy);
        running.kill().unwrap();
        running.wait().unwrap();
        s.server.sent();
        s.go().unwrap();
        assert!(s.server.sent() < 100_000, "what had arrived was thrown away");
        holds(&s.home, &two, &[]);
    }
}

#[test]
fn the_launcher_replaces_itself() {
    let s = Scene::new("self");
    let game = game(&s.folder.0, 1);
    let new = s.folder.0.join("tamberlight-setup");
    fs::write(&new, noise(7, 2_000_000)).unwrap();
    s.server.release("test-1", true, &game, Some(new.clone()));
    let (site, mine) = (s.server.site(), s.folder.0.join("Launcher.exe"));
    fs::write(&mine, "an old one").unwrap();
    let release = site.releases(Product::Game).unwrap().remove(0);
    let feed: Feed = s.home.feed(&site, &release).unwrap();
    s.server.fault(Fault::AlwaysGarbles);
    assert!(s.home.launcher(&site, &release, &feed, &mine, &Progress::default()).is_err());
    assert_eq!(fs::read(&mine).unwrap(), b"an old one");
    s.server.fault(Fault::None);
    assert!(s.home.launcher(&site, &release, &feed, &mine, &Progress::default()).unwrap());
    assert!(fs::read(&mine).unwrap() == fs::read(&new).unwrap());
    assert!(!s.home.launcher(&site, &release, &feed, &mine, &Progress::default()).unwrap());
    assert!(!mine.with_extension("new").exists() && !mine.with_extension("old").exists());
}

/// A virus scanner that takes every new program the moment it is there, before we can, and keeps it for a while.
#[cfg(windows)]
struct Scanner(Arc<std::sync::atomic::AtomicBool>, Option<thread::JoinHandle<u32>>);

#[cfg(windows)]
impl Scanner {
    fn start(folder: PathBuf, hold: std::time::Duration, again: bool) -> Self {
        use std::os::windows::fs::OpenOptionsExt;
        let stop = Arc::new(std::sync::atomic::AtomicBool::new(false));
        let seen = stop.clone();
        Self(stop, Some(thread::spawn(move || {
            let mut times = 0;
            let mut done = std::collections::HashSet::new();
            while !seen.load(SeqCst) {
                for name in ["Game.exe", "Game.exe.part", "Game.pck", "Game.pck.part", "installed.json"] {
                    let path = folder.join(name);
                    if !again && done.contains(name) {
                        continue;
                    }
                    // Nobody else may read, write, rename or delete it meanwhile. Fails while we have it open.
                    if let Ok(_held) = fs::OpenOptions::new().read(true).share_mode(0).open(&path) {
                        times += 1;
                        done.insert(name);
                        thread::sleep(hold);
                    }
                }
                thread::yield_now();
            }
            times
        })))
    }

    fn stop(mut self) -> u32 {
        self.0.store(true, SeqCst);
        self.1.take().unwrap().join().unwrap()
    }
}

#[cfg(windows)]
#[test]
fn a_virus_scanner_only_costs_time() {
    let s = Scene::new("scanner");
    let hold = std::time::Duration::from_millis(1500);
    for n in 1..=2 {
        let game = s.release(n);
        let scanner = Scanner::start(s.home.root.join("game-next"), hold, false);
        let got = s.go();
        assert!(scanner.stop() > 0, "the scanner never got hold of a file");
        got.unwrap();
        holds(&s.home, &game, &[]);
    }
    // In the installed game too, which has to move aside.
    let three = s.release(3);
    let scanner = Scanner::start(s.home.current(), hold, false);
    let got = s.go();
    assert!(scanner.stop() > 0);
    got.unwrap();
    holds(&s.home, &three, &[]);
}

#[cfg(windows)]
#[test]
fn a_file_that_is_never_let_go_is_named_and_what_arrived_is_kept() {
    use std::os::windows::fs::OpenOptionsExt;
    let s = Scene::new("held");
    let one = s.release(1);
    let next = s.home.root.join("game-next");
    fs::create_dir_all(&next).unwrap();
    let path = next.join("Game.exe.part");
    fs::write(&path, "").unwrap();
    let held = fs::OpenOptions::new().read(true).share_mode(0).open(&path).unwrap();
    let progress = Progress::default();
    progress.patience.store(1000, SeqCst);
    assert_eq!(bring_up_to_date(&s.home, &s.server.site(), &progress).unwrap_err(), Error::Held("Game.exe".into()));
    drop(held);
    s.go().unwrap();
    holds(&s.home, &one, &[]);
}

/// The first question to GitHub may fail too.
#[test]
fn asks_again_for_the_releases() {
    let s = Scene::new("first");
    let one = s.release(1);
    s.server.fault(Fault::BusyAtFirst);
    s.go().unwrap();
    holds(&s.home, &one, &[]);
}

/// Part of a real file, over the real line: `cargo test -p tl-update -- --ignored`.
#[test]
#[ignore = "asks GitHub"]
fn github_sends_parts() {
    let site = Site::github();
    for _ in 0..2 {
        let mut got = Vec::new();
        site.part("test-6", "tamberlight-server-linux.zip", 0, 4, &mut |d| {
            got.extend_from_slice(d);
            Ok(())
        })
        .unwrap();
        assert_eq!(got, b"PK\x03\x04");
    }
}

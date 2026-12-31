//! The whole first delivery with everything real but the player: the server program, its save file,
//! the network code and a bad line between. It runs in real time and takes about half an hour, so it
//! is not part of an ordinary run:
//!
//!     cargo build --release -p tl-server
//!     cargo test --release -p tl-bots --test online -- --ignored --nocapture

use std::{
    io::{BufRead, BufReader},
    net::SocketAddr,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    time::{Duration, Instant},
};
use tl_bots::{net_link::NetBot, pilot::Stage};
use tl_net::{badlink::{BadLink, Quality}, ConnectOptions, Identity};

/// The server program, stopped dead when dropped.
struct Program(Child, SocketAddr);

impl Program {
    fn start(save: &Path, port: u16) -> Self {
        let target = std::env::current_exe().unwrap();
        let name = format!("tamberlight-server{}", std::env::consts::EXE_SUFFIX);
        let program = target.ancestors().map(|d| d.join(&name)).find(|p| p.is_file()).expect("build it first: cargo build --release -p tl-server");
        let mut child = Command::new(program)
            .args(["--port", &port.to_string(), "--bind", "127.0.0.1", "--with-parent", "--start", "flat", "--data"])
            .arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"))
            .arg("--save")
            .arg(save)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .unwrap();
        let mut line = String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut line).unwrap();
        let port = line.strip_prefix("LISTENING port=").and_then(|l| l.split(' ').next()).unwrap_or_else(|| panic!("said {line:?}"));
        Self(child, ([127, 0, 0, 1], port.parse().unwrap()).into())
    }
}

impl Drop for Program {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

struct Folder(PathBuf);
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

/// Four players at once. Returns what went wrong.
fn play(line: Quality, kill_every_s: Option<u64>) -> Vec<String> {
    let folder = Folder(std::env::temp_dir().join(format!("tl-online-{:016x}", rand::random::<u64>())));
    let mut server = Some(Program::start(&folder.0, 0));
    let addr = server.as_ref().unwrap().1;
    let bad = BadLink::start(addr, line).unwrap();
    let mut accounts = vec![];
    let mut bots: Vec<NetBot> = (0..4)
        .map(|n| {
            let id = Identity::generate().unwrap();
            accounts.push(id.account());
            NetBot::new(ConnectOptions::new(bad.addr().to_string(), format!("Bot {n}"), id)).unwrap()
        })
        .collect();
    let (start, mut last, mut kills, mut told) = (Instant::now(), Instant::now(), 0, 0);
    while !bots.iter().all(|b| b.pilot.stage == Stage::Paid || b.link.ended.is_some()) && start.elapsed() < Duration::from_secs(3600) {
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        bots.iter_mut().for_each(|b| b.frame(dt));
        if kill_every_s.is_some_and(|s| start.elapsed().as_secs() > s * (kills + 1)) {
            kills += 1;
            drop(server.take());
            server = Some(Program::start(&folder.0, addr.port()));
        }
        if start.elapsed().as_secs() / 60 > told {
            told += 1;
            println!("{told} min, {kills} kills: {:?}", bots.iter().map(|b| (b.pilot.stage, b.link.joins)).collect::<Vec<_>>());
        }
        std::thread::sleep(Duration::from_millis(8));
    }
    let mut faults = vec![];
    for (n, b) in bots.iter().enumerate() {
        println!("bot {n}: {:?} after {:.0} s, joined {} times, refused {:?}", b.pilot.stage, b.seconds(), b.link.joins, b.pilot.refusals);
        faults.extend(b.pilot.faults.iter().map(|f| format!("bot {n}: {f}")));
        if b.pilot.stage != Stage::Paid {
            faults.push(format!("bot {n}: stuck {:?} at {:?}, job step {:?}, {:?}", b.pilot.stage, b.pilot.position(), b.pilot.job_stage, b.link.ended));
        }
    }
    drop((bots, server));
    // The save file itself, after the server was stopped dead.
    let store = tl_store::SqliteStore::open(folder.0.join("world.tlsave")).unwrap();
    let mut ledger = tl_ledger::Ledger::open(store).unwrap();
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let content = tl_jobs::Content::load(&data).unwrap();
    let due = content.new_player.credits + content.jobs["first_delivery"].pay;
    for (n, a) in accounts.iter().enumerate() {
        if ledger.credits(*a) != due {
            faults.push(format!("bot {n}: has {} credits, not {due}", ledger.credits(*a)));
        }
    }
    if let Err(e) = ledger.audit() {
        faults.push(format!("the books: {e}"));
    }
    faults
}

#[test]
#[ignore = "real time, about half an hour"]
fn four_players_deliver_at_150_ms_and_3_percent_loss() {
    // Quality takes the round trip; this is 150 ms each way.
    assert_eq!(play(Quality::new(300, 30, 3.0), None), Vec::<String>::new());
}

#[test]
#[ignore = "real time, about half an hour"]
fn four_players_deliver_while_the_program_is_killed_every_97_seconds() {
    assert_eq!(play(Quality::new(300, 30, 3.0), Some(97)), Vec::<String>::new());
}

use crate::{
    cluster::{Cluster, Strangers},
    game::{Game, Start},
    preview::Preview,
    save::{claim, Kind},
};
use std::{
    collections::{BTreeSet, HashMap, HashSet},
    fs,
    io::Write,
    path::{Path, PathBuf},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use tl_core::{msg::Refusal, AccountId, SNAPSHOT_HZ, TICK_HZ};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_market::MarketSpec;
use tl_match::{Limits, ShardId};
use tl_net::{Identity, RefuseReason, Server, ServerEvent, ServerOptions};
use tl_store::SqliteStore;

pub struct HostOptions {
    pub bind: std::net::SocketAddr,
    /// Holds the save and the server's identity.
    pub folder: PathBuf,
    /// The game's `data` folder.
    pub data: PathBuf,
    /// Most at once in each copy of the system.
    pub players: usize,
    /// How many copies of the system to run.
    pub shards: usize,
    pub start: Start,
    /// Unfinished features to switch on.
    pub previews: BTreeSet<Preview>,
    /// Online, single player or for tests. No save is ever opened as another kind.
    pub kind: Kind,
    /// Days that every trade is kept in detail, `None` for ever. See `Game::history_days`.
    pub history_days: Option<u32>,
}

/// A game that is online.
pub struct Host {
    games: Cluster<SqliteStore>,
    net: Server,
    online: HashSet<AccountId>,
    /// Print who comes and goes, for the person at the window.
    pub tell: bool,
    names: HashMap<AccountId, String>,
}

/// Ticks between working out who can hear whom, while the same people speak.
pub const HEARING_EVERY: u64 = 6;

/// Players feel a tick this long, so the log tells of it, but not over and over.
const SLOW: Duration = Duration::from_millis(200);
const SLOW_AGAIN: Duration = Duration::from_secs(1);

fn unix_now() -> u64 {
    SystemTime::now().duration_since(UNIX_EPOCH).map_or(0, |d| d.as_secs())
}

fn load_ships(folder: &Path) -> Result<std::collections::HashMap<String, ShipSpec>, String> {
    let bad = |p: &Path, e: String| format!("{}: {e}", p.display());
    let mut ships = std::collections::HashMap::new();
    for entry in fs::read_dir(folder).map_err(|e| bad(folder, e.to_string()))? {
        let path = entry.map_err(|e| bad(folder, e.to_string()))?.path();
        if path.extension().is_some_and(|e| e == "ron") {
            let text = fs::read_to_string(&path).map_err(|e| bad(&path, e.to_string()))?;
            let name = path.file_stem().unwrap_or_default().to_string_lossy().into_owned();
            ships.insert(name, ShipSpec::from_ron(&text).map_err(|e| bad(&path, e))?);
        }
    }
    Ok(ships)
}

/// The save of one copy of the system. The first has the name every server's save has.
fn save_file(folder: &Path, n: usize) -> PathBuf {
    folder.join(if n == 0 { "world.tlsave".into() } else { format!("world-{}.tlsave", n + 1) })
}

fn open(options: &HostOptions, n: usize, now: u64) -> Result<Game<SqliteStore>, String> {
    let testing = options.kind == Kind::Test;
    // The save is opened first: its lock is what stops a second server on one folder.
    let mut store = SqliteStore::open(save_file(&options.folder, n)).map_err(|e| e.to_string())?;
    claim(&mut store, options.kind)?;
    let content = Content::load(&options.data).map_err(|e| e.0)?;
    let mut game = Game::open(store, content, load_ships(&options.data.join("ships"))?, now)?;
    game.start = options.start;
    game.history_days = options.history_days;
    let path = options.data.join("market/places.ron");
    let text = fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
    game.market = Some(MarketSpec::from_ron(&text)?);
    if options.previews.contains(&Preview::Social) {
        game.social = Some(tl_social::Rules::load(&options.data)?);
    }
    game.data = Some(options.data.clone());
    for preview in &options.previews {
        match game.turn_on(*preview) {
            // Not every name has something behind it yet.
            Err(why) if testing => eprintln!("{why}"),
            result => result?,
        }
    }
    if testing {
        game.allow_tests();
    }
    Ok(game)
}

/// Some places are kept for friends and for strangers, once there is somewhere else to go.
fn limits(players: usize, shards: usize) -> Limits {
    let part = |n: usize| if shards > 1 { players / n } else { 0 };
    Limits { players, spare: part(10), strangers: part(5), over: part(50), ..Limits::default() }
}

impl Host {
    pub fn start(mut options: HostOptions) -> Result<Self, String> {
        fs::create_dir_all(&options.folder).map_err(|e| format!("{}: {e}", options.folder.display()))?;
        // Copies that were run before stay open, since people's ships are in them.
        let before = (0..).take_while(|n| save_file(&options.folder, *n).exists()).count();
        let shards = options.shards.max(before).max(1);
        let now = unix_now();
        options.previews.extend(Preview::open_in(options.kind));
        if options.kind == Kind::Test {
            // Everything unfinished is there to be tried.
            options.previews = Preview::ALL.into();
        }
        if options.previews.contains(&Preview::Stories) {
            options.previews.insert(Preview::Outposts);
        }
        tl_world::set_outposts(options.previews.contains(&Preview::Outposts));
        let games = (0..shards).map(|n| open(&options, n, now)).collect::<Result<_, _>>()?;
        let mut games = Cluster::new(games, limits(options.players, shards));
        games.set_now(now);
        let identity = Identity::load_or_create(&options.folder.join("server.key")).map_err(|e| e.to_string())?;
        let net = ServerOptions { bind: options.bind, identity, max_connections: options.players * shards * 2 + 16 };
        let net = Server::start(net).map_err(|e| format!("{}: {e}", options.bind))?;
        net.finished(games.tick());
        Ok(Self { games, net, online: HashSet::new(), tell: false, names: HashMap::new() })
    }

    /// The only copy of the system, or the first of them.
    pub fn game(&mut self) -> &mut Game<SqliteStore> {
        self.games.game_mut(ShardId(0)).expect("there is always one")
    }

    pub fn net(&self) -> &Server {
        &self.net
    }

    /// One tick: what players asked for, then the world, then what they see.
    pub fn tick(&mut self) {
        self.games.set_now(unix_now());
        while let Some(event) = self.net.poll() {
            match event {
                ServerEvent::Join { account, conn, name } => {
                    match self.games.join(account, &name, &Strangers) {
                        Ok(_) => {
                            self.net.accept(account, conn, self.games.tick());
                            if self.online.insert(account) {
                                self.say(format_args!("{name} joined ({} here)", self.online.len()));
                            }
                            self.names.insert(account, name);
                        }
                        Err(Refusal::NoSpace) => {
                            self.net.refuse(account, RefuseReason::Full);
                            self.say(format_args!("{name} could not join: the server is full"));
                        }
                        Err(Refusal::NotAllowed) => self.net.refuse(account, RefuseReason::NotAllowed),
                        // Something here is broken for now; their client will try again.
                        Err(_) => self.net.refuse(account, RefuseReason::Restarting),
                    }
                }
                ServerEvent::Leave { account, on_purpose } => {
                    if self.online.remove(&account) {
                        let name = self.names.remove(&account).unwrap_or_default();
                        let how = if on_purpose { "left" } else { "lost the connection" };
                        self.say(format_args!("{name} {how} ({} here)", self.online.len()));
                    }
                    self.games.leave(account, on_purpose);
                }
                ServerEvent::Request { account, id, tx, action } => {
                    let result = self.games.request(account, tx, action);
                    self.deliver();
                    self.net.reply(account, id, result);
                    // They connect again by themselves, to a world that is new to them.
                    for who in self.games.take_moved() {
                        self.net.refuse(who, RefuseReason::Restarting);
                    }
                    // Only test worlds do this, and they have one copy.
                    if self.game().take_jump() {
                        for who in &self.online {
                            self.net.refuse(*who, RefuseReason::Restarting);
                        }
                    }
                }
            }
            // In order, so a `Leave` never overtakes what was said before it.
            self.deliver();
        }
        let net = &self.net;
        self.games.step(|who, tick| net.take_input(who, tick));
        let tick = self.games.tick();
        self.net.finished(tick);
        self.deliver();
        let (speaking, new) = self.net.speaking();
        if new || tick.0.is_multiple_of(HEARING_EVERY) {
            let mut hearing = HashMap::new();
            for (_, game) in self.games.games() {
                let here: Vec<_> = speaking.iter().copied().filter(|a| game.has(*a)).collect();
                hearing.extend(game.hearing(&here));
            }
            self.net.set_hearing(hearing);
        }
        if tick.0.is_multiple_of(u64::from(TICK_HZ / SNAPSHOT_HZ)) {
            for (_, game) in self.games.games() {
                let packed = game.sight().encode();
                let here: Vec<_> = self.online.iter().copied().filter(|w| game.has(*w)).collect();
                for (who, picked) in here.iter().zip(game.picked(&here)) {
                    if let Some((mut snap, own)) = game.own_view(*who) {
                        let seen: Vec<_> = picked.into_iter().filter_map(|i| packed[i].as_ref()).collect();
                        self.net.snapshot_packed(*who, &mut snap, &seen, own.map(|o| o.to_bytes()).as_deref());
                    }
                }
            }
        }
    }

    fn say(&self, what: std::fmt::Arguments) {
        if self.tell {
            // Nobody may be reading it any more, and the world goes on without them.
            let _ = writeln!(std::io::stdout(), "{what}");
        }
    }

    fn deliver(&mut self) {
        for (to, msg) in self.games.take_out() {
            self.net.send(to, msg);
        }
    }

    /// Runs at the right speed until `stop` says so, then saves and tells everyone.
    pub fn run(mut self, stop: impl Fn() -> bool) {
        let step = Duration::from_secs(1) / TICK_HZ;
        let mut next = Instant::now();
        let mut complained = Instant::now();
        let mut slow = complained.checked_sub(SLOW_AGAIN).unwrap_or(complained);
        while !stop() {
            let now = Instant::now();
            if now < next {
                std::thread::sleep(next - now);
            } else if now - next > Duration::from_millis(500) {
                // Too far behind to catch up: let the world run slow instead of in jumps.
                if complained.elapsed() > Duration::from_secs(10) {
                    eprintln!("running behind by {} ms", (now - next).as_millis());
                    complained = now;
                }
                next = now;
            }
            self.tick();
            let took = now.elapsed();
            if took > SLOW && slow.elapsed() > SLOW_AGAIN {
                eprintln!("tick {} took {} ms with {} online", self.game().tick().0, took.as_millis(), self.online.len());
                slow = Instant::now();
            }
            next += step;
        }
        self.stop();
    }

    pub fn stop(mut self) {
        self.games.save();
        self.net.shutdown();
    }
}

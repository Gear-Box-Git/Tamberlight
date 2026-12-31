use crate::{
    game::{Game, Start},
    preview::Preview,
    save::{claim, Kind},
};
use std::{
    collections::{BTreeSet, HashSet},
    fs,
    path::{Path, PathBuf},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};
use tl_core::{msg::Refusal, AccountId, SNAPSHOT_HZ, TICK_HZ};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_market::MarketSpec;
use tl_net::{Identity, RefuseReason, Server, ServerEvent, ServerOptions};
use tl_store::SqliteStore;

pub struct HostOptions {
    pub bind: std::net::SocketAddr,
    /// Holds the save and the server's identity.
    pub folder: PathBuf,
    /// The game's `data` folder.
    pub data: PathBuf,
    pub players: usize,
    pub start: Start,
    /// Unfinished features to switch on.
    pub previews: BTreeSet<Preview>,
    /// Online, single player or for tests. No save is ever opened as another kind.
    pub kind: Kind,
}

/// A game that is online.
pub struct Host {
    pub game: Game<SqliteStore>,
    net: Server,
    online: HashSet<AccountId>,
    players: usize,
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

impl Host {
    pub fn start(mut options: HostOptions) -> Result<Self, String> {
        if options.previews.contains(&Preview::Stories) && !options.previews.contains(&Preview::Outposts) {
            options.previews.insert(Preview::Outposts);
        }
        fs::create_dir_all(&options.folder).map_err(|e| format!("{}: {e}", options.folder.display()))?;
        // The save is opened first: its lock is what stops a second server on one folder.
        let mut store = SqliteStore::open(options.folder.join("world.tlsave")).map_err(|e| e.to_string())?;
        claim(&mut store, options.kind)?;
        let testing = options.kind == Kind::Test;
        // Everything unfinished is there to be tried.
        let previews = if testing { Preview::ALL.into() } else { options.previews };
        let content = Content::load(&options.data).map_err(|e| e.0)?;
        tl_world::set_outposts(previews.contains(&Preview::Outposts));
        let mut game = Game::open(store, content, load_ships(&options.data.join("ships"))?, unix_now())?;
        game.start = options.start;
        let path = options.data.join("market/places.ron");
        let text = fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        game.market = Some(MarketSpec::from_ron(&text)?);
        if previews.contains(&Preview::Social) {
            game.social = Some(tl_social::Rules::load(&options.data)?);
        }
        game.data = Some(options.data.clone());
        for preview in previews {
            match game.turn_on(preview) {
                // Not every name has something behind it yet.
                Err(why) if testing => eprintln!("{why}"),
                result => result?,
            }
        }
        if testing {
            game.allow_tests();
        }
        let identity = Identity::load_or_create(&options.folder.join("server.key")).map_err(|e| e.to_string())?;
        let net = ServerOptions { bind: options.bind, identity, max_connections: options.players * 2 + 16 };
        let net = Server::start(net).map_err(|e| format!("{}: {e}", options.bind))?;
        net.finished(game.tick());
        Ok(Self { game, net, online: HashSet::new(), players: options.players })
    }

    pub fn net(&self) -> &Server {
        &self.net
    }

    /// One tick: what players asked for, then the world, then what they see.
    pub fn tick(&mut self) {
        self.game.set_now(unix_now());
        while let Some(event) = self.net.poll() {
            match event {
                ServerEvent::Join { account, conn, name } => {
                    // Someone who dropped out has a body here still, and keeps their place.
                    if !self.game.has(account) && self.game.people() >= self.players && !self.game.free_a_place() {
                        self.net.refuse(account, RefuseReason::Full);
                        continue;
                    }
                    match self.game.join(account, &name) {
                        Ok(_) => {
                            self.net.accept(account, conn, self.game.tick());
                            self.online.insert(account);
                        }
                        Err(Refusal::NotAllowed) => self.net.refuse(account, RefuseReason::NotAllowed),
                        // Something here is broken for now; their client will try again.
                        Err(_) => self.net.refuse(account, RefuseReason::Restarting),
                    }
                }
                ServerEvent::Leave { account, on_purpose } => {
                    self.online.remove(&account);
                    if on_purpose {
                        self.game.quit(account);
                    } else {
                        self.game.leave(account);
                    }
                }
                ServerEvent::Request { account, id, tx, action } => {
                    let result = self.game.request(account, tx, action);
                    self.deliver();
                    self.net.reply(account, id, result);
                    if self.game.take_jump() {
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
        self.game.step(|who, tick| net.take_input(who, tick));
        let tick = self.game.tick();
        self.net.finished(tick);
        self.deliver();
        let (speaking, new) = self.net.speaking();
        if new || tick.0.is_multiple_of(HEARING_EVERY) {
            self.net.set_hearing(self.game.hearing(&speaking));
        }
        if tick.0.is_multiple_of(u64::from(TICK_HZ / SNAPSHOT_HZ)) {
            let packed = self.game.sight().encode();
            for who in &self.online {
                if let Some((mut snap, own)) = self.game.own_view(*who) {
                    let seen: Vec<_> = self.game.picked(*who).into_iter().filter_map(|i| packed[i].as_ref()).collect();
                    self.net.snapshot_packed(*who, &mut snap, &seen, own.map(|o| o.to_bytes()).as_deref());
                }
            }
        }
    }

    fn deliver(&mut self) {
        for (to, msg) in self.game.take_out() {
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
                eprintln!("tick {} took {} ms with {} online", self.game.tick().0, took.as_millis(), self.online.len());
                slow = Instant::now();
            }
            next += step;
        }
        self.stop();
    }

    pub fn stop(mut self) {
        self.game.save();
        self.net.shutdown();
    }
}

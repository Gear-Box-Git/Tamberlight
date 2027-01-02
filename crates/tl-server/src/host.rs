use crate::{
    cluster::{Cluster, Strangers},
    game::{Game, Start},
    preview::Preview,
    save::{claim, Kind, KIND_PERSON},
};
use std::{
    collections::{BTreeSet, HashMap, HashSet, VecDeque},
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
use tl_ledger::{Behind, Storage as _};
use tl_net::{Identity, RefuseReason, RequestId, Server, ServerEvent, ServerOptions};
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
    /// For tests: how much longer each save takes, as on a slow disk.
    pub slow_disk: Duration,
}

/// What the save of a running server is kept in.
pub type Disk = Behind<SqliteStore>;

/// Answers that are held back until what they tell of is on the disk. Whoever gets none, because the server
/// stopped first, asks again and is served once.
struct Held<I>(VecDeque<(Answer<I>, Vec<u64>)>);

/// Who asked, which question it was, and what came of it.
type Answer<I> = (AccountId, I, Result<(), Refusal>);

impl<I> Held<I> {
    /// `before` and `after` are what `Cluster::queued` was around the request. Gives back the answer if it can go at once.
    fn add(&mut self, answer: Answer<I>, before: &[u64], after: Vec<u64>) -> Option<Answer<I>> {
        // Something done again changes nothing, but the first time may not be on the disk yet.
        let again = || answer.2.is_ok() && self.0.iter().any(|h| h.0.0 == answer.0);
        if before == after && !again() {
            return Some(answer);
        }
        self.0.push_back((answer, after));
        None
    }
    /// The answers whose time has come, in order.
    fn ready(&mut self, written: &[u64]) -> Vec<Answer<I>> {
        let mut out = Vec::new();
        while let Some((answer, _)) = self.0.pop_front_if(|h| h.1.iter().zip(written).all(|(at, w)| w >= at)) {
            out.push(answer);
        }
        out
    }
}

/// People who want to come in. Letting one in takes some milliseconds, and after a restart hundreds come at
/// once, so they wait their turn and the world goes on for those who are inside.
#[derive(Default)]
struct Queue(VecDeque<(AccountId, Vec<ServerEvent>)>);

/// How much of a tick goes into letting people in, if more than one is waiting.
const LET_IN: Duration = Duration::from_millis(10);

impl Queue {
    /// Keeps an event that has to wait, and gives back one that does not. What somebody does after they have
    /// knocked waits behind it.
    fn hold(&mut self, event: ServerEvent) -> Option<ServerEvent> {
        let (ServerEvent::Join { account, .. } | ServerEvent::Leave { account, .. } | ServerEvent::Request { account, .. }) = &event;
        let account = *account;
        if let Some((_, later)) = self.0.iter_mut().find(|w| w.0 == account) {
            later.push(event);
        } else if matches!(event, ServerEvent::Join { .. }) {
            self.0.push_back((account, vec![event]));
        } else {
            return Some(event);
        }
        None
    }
    /// The next one's turn, if there is time. One comes in every tick, however long it takes.
    fn next(&mut self, spent: Duration) -> Option<Vec<ServerEvent>> {
        if spent >= LET_IN { None } else { Some(self.0.pop_front()?.1) }
    }
}

/// A game that is online.
pub struct Host {
    games: Cluster<Disk>,
    net: Server,
    held: Held<RequestId>,
    queue: Queue,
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

fn open(options: &HostOptions, n: usize, now: u64) -> Result<Game<Disk>, String> {
    let testing = options.kind == Kind::Test;
    // The save is opened first: its lock is what stops a second server on one folder.
    let mut store = SqliteStore::open(save_file(&options.folder, n)).map_err(|e| e.to_string())?;
    claim(&mut store, options.kind)?;
    store.slowed = options.slow_disk;
    let mut store = Behind::new(store).map_err(|e| e.to_string())?;
    // Read at every join. The first must not wait for the disk either.
    store.records(KIND_PERSON).map_err(|e| e.to_string())?;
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
        Ok(Self { games, net, held: Held(VecDeque::new()), queue: Queue::default(), online: HashSet::new(), tell: false, names: HashMap::new() })
    }

    /// The only copy of the system, or the first of them.
    pub fn game(&mut self) -> &mut Game<Disk> {
        self.games.game_mut(ShardId(0)).expect("there is always one")
    }

    pub fn net(&self) -> &Server {
        &self.net
    }

    /// One tick: what players asked for, then the world, then what they see.
    pub fn tick(&mut self) {
        self.games.set_now(unix_now());
        self.answer();
        while let Some(event) = self.net.poll() {
            if let Some(event) = self.queue.hold(event) {
                self.take(event);
            }
        }
        let start = Instant::now();
        while let Some(events) = self.queue.next(start.elapsed()) {
            events.into_iter().for_each(|e| self.take(e));
        }
        let net = &self.net;
        self.games.step(|who, tick| net.take_input(who, tick));
        let tick = self.games.tick();
        self.net.finished(tick);
        self.deliver();
        self.answer();
        let (speaking, new) = self.net.speaking();
        if new || tick.0.is_multiple_of(HEARING_EVERY) {
            let mut hearing = HashMap::new();
            for game in self.games.games_mut() {
                let here: Vec<_> = speaking.iter().copied().filter(|t| game.has(t.who)).collect();
                hearing.extend(game.on_air(&here));
            }
            self.deliver(); // names, before the voices that they belong to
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

    /// Does what one event asks for, and sends what comes of it. In order, so a `Leave` never overtakes
    /// what was said before it.
    fn take(&mut self, event: ServerEvent) {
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
                let before = self.games.queued();
                let result = self.games.request(account, tx, action);
                self.deliver();
                if let Some((account, id, result)) = self.held.add((account, id, result), &before, self.games.queued()) {
                    self.net.reply(account, id, result);
                }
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
        self.deliver();
    }

    fn say(&self, what: std::fmt::Arguments) {
        if self.tell {
            // Nobody may be reading it any more, and the world goes on without them.
            let _ = writeln!(std::io::stdout(), "{what}");
        }
    }

    /// Tells players that what they asked for is done, once it would survive a power cut.
    fn answer(&mut self) {
        for (who, id, result) in self.held.ready(&self.games.written()) {
            self.net.reply(who, id, result);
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
        if let Err(e) = self.games.flush() {
            eprintln!("the world could not be saved at the end: {e}");
        }
        self.answer();
        self.net.shutdown();
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_rush_waits_its_turn_and_keeps_its_order() {
        let (ann, bob, cat) = (AccountId(1), AccountId(2), AccountId(3));
        let left = |account| ServerEvent::Leave { account, on_purpose: false };
        let mut q = Queue::default();
        let net = Server::start(ServerOptions { bind: ([127, 0, 0, 1], 0).into(), ..ServerOptions::new(Identity::generate().unwrap()) }).unwrap();
        let knock = |who: &Identity| tl_net::Client::connect(tl_net::ConnectOptions::new(net.local_addr().unwrap().to_string(), "Ann", who.clone())).unwrap();
        // A real one, because only the network makes them.
        let who = Identity::generate().unwrap();
        let _client = knock(&who);
        let join = loop {
            if let Some(e) = net.poll() {
                break e;
            }
            std::thread::sleep(Duration::from_millis(5));
        };
        let renamed = |account| match &join {
            ServerEvent::Join { conn, name, .. } => ServerEvent::Join { account, conn: *conn, name: name.clone() },
            other => panic!("{other:?}"),
        };
        assert_eq!(q.hold(left(cat)), Some(left(cat)), "nobody waits who is inside");
        assert!([renamed(ann), renamed(bob), left(ann), renamed(ann)].into_iter().all(|e| q.hold(e).is_none()));
        assert_eq!(q.hold(left(cat)), Some(left(cat)), "nor because others wait");
        assert_eq!(q.next(Duration::ZERO), Some(vec![renamed(ann), left(ann), renamed(ann)]));
        assert_eq!(q.next(LET_IN), None, "bob waits for the next tick");
        assert_eq!(q.next(Duration::ZERO), Some(vec![renamed(bob)]));
        assert_eq!(q.next(Duration::ZERO), None);
    }

    #[test]
    fn done_is_only_said_of_what_is_on_the_disk() {
        let (ann, bob) = (AccountId(1), AccountId(2));
        let mut held = Held(VecDeque::new());
        // Looking around costs nothing and waits for nothing.
        assert!(held.add((bob, 1, Ok(())), &[4, 4], vec![4, 4]).is_some());
        // Ann buys something, and then it is sent again after she lost the connection.
        assert!(held.add((ann, 2, Ok(())), &[4, 4], vec![5, 4]).is_none());
        assert!(held.add((ann, 3, Ok(())), &[5, 4], vec![5, 4]).is_none());
        // Nobody waits to hear of what did not happen.
        assert!(held.add((ann, 4, Err(Refusal::Busy)), &[5, 4], vec![5, 4]).is_some());
        // Bob moves to the other copy of the world, and both disks have to know.
        assert!(held.add((bob, 5, Ok(())), &[5, 4], vec![6, 5]).is_none());
        let mut ids = |written: [u64; 2]| held.ready(&written).iter().map(|a| a.1).collect::<Vec<_>>();
        assert_eq!(ids([4, 4]), [0; 0]);
        assert_eq!(ids([5, 4]), [2, 3]);
        assert_eq!(ids([6, 4]), [0; 0]);
        assert_eq!(ids([6, 5]), [5]);
    }
}

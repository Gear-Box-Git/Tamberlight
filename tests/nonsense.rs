//! The real server program on this computer, talked to by clients that are broken or rude, while an
//! honest player goes on playing. Nothing they send may stop it, slow it down for long, fill its
//! memory or spoil its save. And a server that cannot start has to say why.
//!
//!     cargo test --release -p tl-bots --test nonsense -- --include-ignored --nocapture

use glam::{DQuat, DVec3};
use quinn::{Connection, Endpoint, RecvStream, SendStream};
use std::{
    future::Future,
    io::{BufRead, BufReader},
    net::SocketAddr,
    path::{Path, PathBuf},
    process::{Child, Command, Stdio},
    sync::{atomic::{AtomicBool, AtomicU32, Ordering}, Arc, Mutex},
    time::{Duration, Instant},
};
use tl_bots::sim_link::Rng;
use tl_combat::Ask;
use tl_core::{deal::DealAsk, make::MakeAsk, msg::*, ship::PilotInput, social::{SocialAsk, Who, Whom}, test::TestAsk, EntityId, FrameId, ItemId, Pose, Tick};
use tl_net::{Client, ClientEvent, ConnectOptions, Identity, InputClock};
use tl_server::preview::Preview;
use tokio::time::{sleep, timeout};

// The program

/// Built here, because Cargo only builds programs of the crate it tests.
fn program() -> PathBuf {
    static BUILT: std::sync::Once = std::sync::Once::new();
    BUILT.call_once(|| {
        let mut c = Command::new(env!("CARGO"));
        c.args(["build", "--quiet", "--locked", "-p", "tl-server"]).current_dir(env!("CARGO_MANIFEST_DIR"));
        if !cfg!(debug_assertions) {
            c.arg("--release");
        }
        assert!(c.status().unwrap().success());
    });
    let name = format!("tamberlight-server{}", std::env::consts::EXE_SUFFIX);
    let me = std::env::current_exe().unwrap();
    // The test's own program is in the same folder, or in one below.
    let found = me.ancestors().map(|d| d.join(&name)).find(|p| p.is_file());
    found.expect("Cargo put it somewhere else")
}

fn command(save: &Path, args: &[&str]) -> Command {
    let mut c = Command::new(program());
    c.args(["--port", "0", "--bind", "127.0.0.1", "--with-parent", "--data"]);
    c.arg(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).arg("--save").arg(save).args(args);
    c.stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped());
    c
}

struct Program {
    child: Child,
    addr: SocketAddr,
    /// What it said on its error output.
    said: Arc<Mutex<String>>,
}

impl Program {
    /// `Err` is what it said before it stopped.
    fn start(save: &Path, args: &[&str]) -> Result<Self, String> {
        let mut child = command(save, args).spawn().unwrap();
        let (said, to) = (Arc::new(Mutex::new(String::new())), child.stderr.take().unwrap());
        let keep = said.clone();
        let reader = std::thread::spawn(move || {
            for l in BufReader::new(to).lines().map_while(Result::ok) {
                let mut s = keep.lock().unwrap();
                if s.len() < 1 << 20 {
                    s.push_str(&l);
                    s.push('\n');
                }
            }
        });
        let mut line = String::new();
        BufReader::new(child.stdout.take().unwrap()).read_line(&mut line).unwrap();
        let Some(port) = line.strip_prefix("LISTENING port=").and_then(|l| l.split(' ').next()) else {
            let status = child.wait().unwrap();
            reader.join().unwrap();
            assert!(!status.success(), "did not start, and says that all is well");
            return Err(said.lock().unwrap().clone());
        };
        Ok(Self { child, addr: ([127, 0, 0, 1], port.parse().unwrap()).into(), said })
    }
    /// Megabytes of memory in use. Only known on Linux.
    fn memory(&self) -> f64 {
        let text = std::fs::read_to_string(format!("/proc/{}/status", self.child.id())).unwrap_or_default();
        let kb = text.lines().find_map(|l| l.strip_prefix("VmRSS:")?.trim().strip_suffix(" kB")?.trim().parse::<f64>().ok());
        kb.unwrap_or(0.0) / 1024.0
    }
    fn alive(&mut self) -> bool {
        self.child.try_wait().unwrap().is_none()
    }
    /// Asks it to stop, as closing the game does. Returns whether it did, in time.
    fn stop(&mut self) -> bool {
        drop(self.child.stdin.take());
        let since = Instant::now();
        while since.elapsed() < Duration::from_secs(15) {
            if !self.alive() {
                return true;
            }
            std::thread::sleep(Duration::from_millis(50));
        }
        false
    }
}
impl Drop for Program {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

struct Folder(PathBuf);
impl Folder {
    fn new() -> Self {
        Self(std::env::temp_dir().join(format!("tl-nonsense-{:016x}", rand::random::<u64>())))
    }
    fn save(&self) -> PathBuf {
        self.0.join("world.tlsave")
    }
    fn audit(&self) -> Result<(), String> {
        let store = tl_store::SqliteStore::open(self.save()).map_err(|e| e.to_string())?;
        let mut ledger = tl_ledger::Ledger::open(store).map_err(|e| e.to_string())?;
        ledger.audit().map(|_| ()).map_err(|e| format!("the books: {e}"))
    }
}
impl Drop for Folder {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

// The honest player

#[derive(Clone, Debug, Default)]
struct Served {
    /// Longest wait for a snapshot and for an answer, seconds.
    gap: f64,
    answer: f64,
    joins: u32,
    ended: Option<String>,
    snapshots: u32,
}
struct Honest {
    now: Arc<Mutex<Served>>,
    stop: Arc<AtomicBool>,
    thread: Option<std::thread::JoinHandle<()>>,
}
impl Honest {
    fn start(addr: SocketAddr) -> Self {
        let (now, stop) = (Arc::new(Mutex::new(Served::default())), Arc::new(AtomicBool::new(false)));
        let (served, end) = (now.clone(), stop.clone());
        let thread = std::thread::spawn(move || {
            let mut client = Client::connect(ConnectOptions::new(addr.to_string(), "Honest", Identity::generate().unwrap())).unwrap();
            let (mut clock, mut heard, mut last) = (None::<InputClock>, Instant::now(), Instant::now());
            let mut asked: Option<(u32, Instant)> = None;
            let mut next = Instant::now();
            while !end.load(Ordering::Relaxed) {
                while let Some(e) = client.poll() {
                    let mut s = served.lock().unwrap();
                    match e {
                        ClientEvent::Connected { tick, rtt, .. } => {
                            clock = Some(InputClock::new(tick, rtt.as_secs_f64()));
                            s.joins += 1;
                            heard = Instant::now();
                        }
                        ClientEvent::Ended(why) => s.ended = Some(format!("{why:?}")),
                        ClientEvent::Snapshot { snap, margin, .. } => {
                            if let Some(c) = &mut clock {
                                c.feedback(snap.tick, margin);
                            }
                            s.snapshots += 1;
                            heard = Instant::now();
                        }
                        ClientEvent::Message(ToClient::Reply { seq, .. }) if asked.is_some_and(|a| a.0 == seq) => {
                            s.answer = s.answer.max(asked.take().unwrap().1.elapsed().as_secs_f64());
                        }
                        _ => {}
                    }
                }
                {
                    let mut s = served.lock().unwrap();
                    if s.joins > 0 {
                        s.gap = s.gap.max(heard.elapsed().as_secs_f64());
                        s.answer = s.answer.max(asked.map_or(0.0, |a| a.1.elapsed().as_secs_f64()));
                    }
                }
                let ticks: Vec<_> = clock.as_mut().map(|c| c.advance(last.elapsed().as_secs_f64()).collect()).unwrap_or_default();
                last = Instant::now();
                for tick in ticks {
                    client.send_input(InputFrame { tick, control: Control::Pilot(PilotInput { gear_down: true, ..Default::default() }) });
                }
                if clock.is_some() && asked.is_none() && next <= Instant::now() {
                    asked = client.request(Action::HailTower { station: tl_world::body::CORRIN }).map(|s| (s, Instant::now()));
                    next = Instant::now() + Duration::from_millis(300);
                }
                std::thread::sleep(Duration::from_millis(4));
            }
        });
        let me = Self { now, stop, thread: Some(thread) };
        let since = Instant::now();
        while me.now.lock().unwrap().snapshots == 0 {
            assert!(since.elapsed() < Duration::from_secs(10), "an honest player cannot get in: {:?}", me.now.lock().unwrap());
            std::thread::sleep(Duration::from_millis(20));
        }
        me
    }
    /// How it went since the last call.
    fn take(&self) -> Served {
        let mut s = self.now.lock().unwrap();
        let was = s.clone();
        *s = Served { joins: 1, ..Served::default() };
        was
    }
}
impl Drop for Honest {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
        let _ = self.thread.take().unwrap().join();
    }
}

// The rude ones, who speak the language without the good manners of `tl_net::Client`

#[derive(Clone)]
struct Key {
    cert: Vec<u8>,
    key: Vec<u8>,
}
impl Key {
    fn new() -> Self {
        let key = rcgen::KeyPair::generate().unwrap();
        let cert = rcgen::CertificateParams::new(vec!["tamberlight".to_string()]).unwrap().self_signed(&key).unwrap();
        Self { cert: cert.der().to_vec(), key: key.serialize_der() }
    }
}

#[derive(Debug)]
struct AnyServer(Arc<rustls::crypto::CryptoProvider>);
impl rustls::client::danger::ServerCertVerifier for AnyServer {
    fn verify_server_cert(&self, _: &rustls::pki_types::CertificateDer<'_>, _: &[rustls::pki_types::CertificateDer<'_>], _: &rustls::pki_types::ServerName<'_>, _: &[u8], _: rustls::pki_types::UnixTime) -> Result<rustls::client::danger::ServerCertVerified, rustls::Error> {
        Ok(rustls::client::danger::ServerCertVerified::assertion())
    }
    fn verify_tls12_signature(&self, _: &[u8], _: &rustls::pki_types::CertificateDer<'_>, _: &rustls::DigitallySignedStruct) -> Result<rustls::client::danger::HandshakeSignatureValid, rustls::Error> {
        Err(rustls::Error::General("TLS 1.3 only".into()))
    }
    fn verify_tls13_signature(&self, m: &[u8], c: &rustls::pki_types::CertificateDer<'_>, d: &rustls::DigitallySignedStruct) -> Result<rustls::client::danger::HandshakeSignatureValid, rustls::Error> {
        rustls::crypto::verify_tls13_signature(m, c, d, &self.0.signature_verification_algorithms)
    }
    fn supported_verify_schemes(&self) -> Vec<rustls::SignatureScheme> {
        self.0.signature_verification_algorithms.supported_schemes()
    }
}

// As in `tl-net`, which says why.
#[allow(deprecated)]
fn config(key: &Key, speaks: &[u8]) -> quinn::ClientConfig {
    let provider = Arc::new(rustls::crypto::ring::default_provider());
    let chain = vec![key.cert.clone().into()];
    let secret = rustls::pki_types::PrivatePkcs8KeyDer::from(key.key.clone()).into();
    let tls = rustls::ClientConfig::builder_with_provider(provider.clone()).with_protocol_versions(&[&rustls::version::TLS13]).unwrap();
    let mut tls = tls.dangerous().with_custom_certificate_verifier(Arc::new(AnyServer(provider))).with_client_auth_cert(chain, secret).unwrap();
    tls.alpn_protocols = vec![speaks.to_vec()];
    quinn::ClientConfig::new(Arc::new(quinn::crypto::rustls::QuicClientConfig::try_from(tls).unwrap()))
}

struct Rude {
    link: Connection,
    tx: SendStream,
    rx: RecvStream,
    tick: u64,
}
#[derive(Clone)]
struct Crowd {
    end: Endpoint,
    addr: SocketAddr,
    /// How often one of them was let in, or nothing was tried at all.
    ins: Arc<AtomicU32>,
}
impl Crowd {
    async fn link(&self, key: &Key) -> Option<Connection> {
        timeout(Duration::from_secs(3), self.end.connect_with(config(key, b"tamberlight"), self.addr, "tamberlight").ok()?).await.ok()?.ok()
    }
    /// Greets and asks to come in, under any name.
    async fn knock(&self, key: &Key, name: &str, session: u128, first: u32) -> Option<Rude> {
        let link = self.link(key).await?;
        let (mut tx, rx) = link.open_bi().await.ok()?;
        let mut hello = b"TLGT".to_vec();
        hello.extend(tl_net::wire::version().to_le_bytes());
        hello.extend(framed(&(name, session, first)));
        tx.write_all(&hello).await.ok()?;
        Some(Rude { link, tx, rx, tick: 0 })
    }
    /// As `knock`, and is let in.
    async fn join(&self, key: &Key) -> Option<Rude> {
        let mut r = self.knock(key, "Rude", rand::random(), 1).await?;
        r.tick = r.accepted().await?;
        self.ins.fetch_add(1, Ordering::Relaxed);
        Some(r)
    }
}
fn framed<T: serde::Serialize>(v: &T) -> Vec<u8> {
    let body = postcard::to_stdvec(v).unwrap();
    [(body.len() as u32).to_le_bytes().to_vec(), body].concat()
}
fn asks(actions: impl IntoIterator<Item = Action>, from: u32) -> Vec<u8> {
    actions.into_iter().enumerate().flat_map(|(i, action)| framed(&Request { seq: from.wrapping_add(i as u32), action })).collect()
}
impl Rude {
    /// The code the server closed with, if it did.
    async fn closed(&self, secs: u64) -> Option<u64> {
        match timeout(Duration::from_secs(secs), self.link.closed()).await.ok()? {
            quinn::ConnectionError::ApplicationClosed(c) => Some(c.error_code.into()),
            _ => Some(0),
        }
    }
    /// The server's tick, from the first thing it says to whoever it lets in.
    async fn accepted(&mut self) -> Option<u64> {
        let mut head = [0; 5];
        timeout(Duration::from_secs(2), self.rx.read_exact(&mut head)).await.ok()?.ok()?;
        let mut rest = vec![0; u32::from_le_bytes(head[..4].try_into().ok()?) as usize - 1];
        self.rx.read_exact(&mut rest).await.ok()?;
        postcard::take_from_bytes::<u64>(&rest).ok().map(|t| t.0).filter(|_| head[4] == 0)
    }
    /// Reads for a while, or until nothing comes for a moment.
    async fn listen(&mut self) {
        let since = Instant::now();
        while since.elapsed() < Duration::from_secs(1) && matches!(timeout(Duration::from_millis(300), self.rx.read_chunk(1 << 16, true)).await, Ok(Ok(Some(_)))) {}
    }
}

const BAD: [f64; 8] = [f64::NAN, f64::INFINITY, f64::NEG_INFINITY, f64::MAX, f64::MIN, 1.0e308, -0.0, f64::MIN_POSITIVE];
fn bad(rng: &mut Rng) -> f64 {
    BAD[(rng.unit() * BAD.len() as f64) as usize]
}
fn bad3(rng: &mut Rng) -> DVec3 {
    DVec3::new(bad(rng), bad(rng), bad(rng))
}
fn words() -> Vec<String> {
    let one = ["", " ", "\0", "\u{7}\u{1b}[31mred\u{1b}[0m", "\u{202e}backwards", "\u{feff}\u{200d}\u{200b}", "../../../../etc/passwd", "'; DROP TABLE records; --", "{}%s%n", "🚀🚀🚀", "seat_", "seat_pilot", "door_main_1", "/tow", "/TOW ", "e\u{301}\u{301}\u{301}\u{301}"];
    let long = ["x".repeat(64), "x".repeat(65), "é".repeat(200), "\u{301}".repeat(200), "x".repeat(400), "x".repeat(7900), "\n".repeat(300)];
    one.into_iter().map(String::from).chain(long).collect()
}

/// Requests nobody honest makes, a few hundred of them.
fn nonsense(rng: &mut Rng) -> Vec<Action> {
    let ids = [0, 1, 2, 5, 7, 8, 9, 10, 1000, u64::MAX].map(EntityId);
    let mut out = vec![
        Action::PlotBurn { to: None }, Action::PlotWick { to: None },
        Action::Deal(DealAsk::Shop),
        Action::Deal(DealAsk::Sell { items: vec![ItemId(0); 64], at_least: i64::MIN }), Action::Deal(DealAsk::Sell { items: vec![ItemId(1); 5000 / 16], at_least: 0 }),
        Action::Make(MakeAsk::Bring { items: vec![ItemId(u128::MAX); 64] }), Action::Make(MakeAsk::Bench), Action::Make(MakeAsk::Mine), Action::Make(MakeAsk::Base), Action::Make(MakeAsk::Ground),
        Action::Make(MakeAsk::Reclaim), Action::Make(MakeAsk::Abandon), Action::Make(MakeAsk::Extend { x: i32::MIN, z: i32::MAX }),
        Action::Make(MakeAsk::Survey { heading: f32::NAN, company: false }), Action::Make(MakeAsk::Survey { heading: f32::MAX, company: false }), Action::Make(MakeAsk::PayRent { base: u64::MAX, days: u32::MAX }),
        Action::Social(SocialAsk::ShowCompany), Action::Social(SocialAsk::SetStation(Some(u64::MAX))), Action::Ships(tl_core::calls::ShipAsk::PutAway { ship: ItemId(u128::MAX) }), Action::Social(SocialAsk::LeaveParty), Action::Social(SocialAsk::Kick(Who(0))), Action::Social(SocialAsk::Lead(Who(u64::MAX))),
        Action::Social(SocialAsk::Split(vec![(Who(0), u16::MAX); 64])), Action::Social(SocialAsk::Split(vec![(Who(0), 0); 500])), Action::Social(SocialAsk::Disband),
        Action::Test(TestAsk::Mend), Action::Test(TestAsk::Money { amount: i64::MAX }),
    ];
    for n in [i64::MIN, -1, 0, 1, i64::MAX] {
        out.extend([Action::Social(SocialAsk::PayIn(n)), Action::Social(SocialAsk::PayOut { to: Who(1), amount: n }), Action::Test(TestAsk::Money { amount: n })]);
        out.extend([Action::Deal(DealAsk::Buy { good: "tea_and_coffee".into(), crates: n as u32, at_most: n, aboard: true }), Action::AcceptJob { offer: n as u64 }, Action::AbandonJob { job: n as u64 }]);
        out.push(Action::Make(MakeAsk::Refine { process: String::new(), batches: n as u32 }));
    }
    for id in ids {
        out.extend([Action::PickUp { item: id }, Action::Interact { target: id, point: "seat_pilot".into() }, Action::Interact { target: id, point: "door_side".into() }, Action::Interact { target: id, point: "door_main_1".into() }]);
        out.extend([Action::Social(SocialAsk::Invite(Whom::Near(id))), Action::Social(SocialAsk::Block { who: Whom::Near(id), yes: true })]);
    }
    for to in [0, 1, 2, 5, 99, u16::MAX] {
        out.extend([Action::PlotBurn { to: Some(to) }, Action::PlotWick { to: Some(to) }, Action::HailTower { station: to }]);
    }
    for w in words() {
        out.extend([Action::Interact { target: EntityId(1), point: w.clone() }, Action::Say { channel: Channel::Nearby, text: w.clone() }, Action::Say { channel: Channel::Radio(u16::MAX), text: w.clone() }]);
        out.extend([Action::Deal(DealAsk::Buy { good: w.clone(), crates: 1, at_most: 1, aboard: false }), Action::Make(MakeAsk::Make { design: w.clone() }), Action::Make(MakeAsk::Claim { name: w.clone(), heading: 0.0, company: true })]);
        out.extend([Action::Social(SocialAsk::Befriend(Whom::Named(w.clone()))), Action::Social(SocialAsk::Found { name: w.clone(), tag: w })]);
    }
    for frame in [FrameId::System, FrameId::Body(u16::MAX), FrameId::Interior(EntityId(u64::MAX)), FrameId::Interior(EntityId(7))] {
        for (pos, rot) in [(DVec3::ZERO, DQuat::IDENTITY), (DVec3::splat(9.0e12), DQuat::IDENTITY), (bad3(rng), DQuat::IDENTITY), (DVec3::ZERO, DQuat::from_xyzw(0.0, 0.0, 0.0, 0.0)), (DVec3::ZERO, DQuat::from_xyzw(bad(rng), 0.0, 0.0, 1.0))] {
            out.push(Action::Place { pose: Pose { frame, pos, rot }, strap: true });
        }
    }
    for f in BAD {
        for (from, to) in [(0, 1), (0, 0), (usize::MAX, 0), (1, usize::MAX)] {
            out.push(Action::Combat(tl_combat::encode(&Ask::Order(tl_systems::Order::ShiftShield { from, to, amount: f }))));
        }
        out.push(Action::Combat(tl_combat::encode(&Ask::Order(tl_systems::Order::Trim(DVec3::splat(f))))));
    }
    for n in [0, 1, 99, usize::MAX] {
        for o in [tl_systems::Order::Sit(n), tl_systems::Order::Turret(Some(n)), tl_systems::Order::FocusShield(Some(n)), tl_systems::Order::Door { door: n, open: true }, tl_systems::Order::Vent { room: n, open: true }] {
            out.push(Action::Combat(tl_combat::encode(&Ask::Order(o))));
        }
    }
    for ask in [Ask::Target(Some(EntityId(u64::MAX))), Ask::Missile, Ask::FixHere, Ask::Repair, Ask::Tow] {
        let whole = tl_combat::encode(&ask);
        out.extend((0..=whole.len()).map(|n| Action::Combat(whole[..n].to_vec())));
    }
    for n in [0, 1, 2, 7, 30, 128, 129, 4000] {
        out.push(Action::Combat((0..n).map(|_| (rng.unit() * 256.0) as u8).collect()));
    }
    // In a new order each time.
    for i in (1..out.len()).rev() {
        out.swap(i, (rng.unit() * (i + 1) as f64) as usize);
    }
    out
}

fn wild_input(rng: &mut Rng, tick: u64) -> InputFrame {
    let mut p = PilotInput { translate: bad3(rng), rotate: bad3(rng), throttle: bad(rng), aim: bad3(rng), seen: 255, ..Default::default() };
    p.assists.speed_limit = bad(rng);
    let foot = FootInput { move_dir: bad3(rng), yaw: bad(rng), pitch: bad(rng), roll: bad(rng), jump: true, ..Default::default() };
    let control = if rng.unit() < 0.5 { Control::Pilot(p) } else { Control::Foot(foot) };
    InputFrame { tick: Tick(tick), control }
}

type Work = std::pin::Pin<Box<dyn Future<Output = Vec<String>>>>;
/// Each goes on until the time is up and returns what was wrong.
type Trick = fn(Crowd, Instant) -> Work;

fn tricks() -> Vec<(&'static str, Trick)> {
    vec![
        ("every silly request", |c, end| Box::pin(async move {
            let (key, mut rng) = (Key::new(), Rng(1));
            let mut all = nonsense(&mut rng).into_iter().peekable();
            // Forty may be asked at once, and then it is slower to ask than to come back.
            while Instant::now() < end {
                if all.peek().is_none() {
                    all = nonsense(&mut rng).into_iter().peekable();
                }
                let Some(mut r) = c.join(&key).await else { continue };
                let part: Vec<_> = all.by_ref().take(40).collect();
                let _ = r.tx.write_all(&asks(part, 1)).await;
                r.listen().await;
            }
            vec![]
        })),
        ("inputs that are no numbers, and from the wrong time", |c, end| Box::pin(async move {
            let (key, mut rng) = (Key::new(), Rng(2));
            while Instant::now() < end {
                let Some(r) = c.join(&key).await else { continue };
                for n in 0..200u64 {
                    let from = [0, r.tick + n / 8, u64::MAX - 8, 1 << 40][(n % 4) as usize];
                    let frames: Vec<_> = (0..8).map(|i| wild_input(&mut rng, from + i)).collect();
                    let _ = r.link.send_datagram(postcard::to_stdvec(&frames).unwrap().into());
                    sleep(Duration::from_millis(4)).await;
                }
            }
            vec![]
        })),
        ("bytes that mean nothing", |c, end| Box::pin(async move {
            let (key, mut rng, mut out) = (Key::new(), Rng(3), vec![]);
            let mut n = 0;
            while Instant::now() < end {
                let Some(mut r) = c.join(&key).await else { continue };
                let noise: Vec<u8> = (0..500).map(|_| (rng.unit() * 256.0) as u8).collect();
                match n % 5 {
                    0 => drop(r.link.send_datagram(noise.into())),
                    1 => drop(r.tx.write_all(&noise).await),
                    2 => drop(r.tx.write_all(&u32::MAX.to_le_bytes()).await),
                    3 => drop(r.tx.write_all(&[framed(&(1u32, 200u8)), vec![0; 4]].concat()).await),
                    // Half a request, and then nothing more.
                    _ => {
                        drop(r.tx.write_all(&asks([Action::ListJobs], 1)[..5]).await);
                        let _ = r.tx.finish();
                    }
                }
                if r.closed(3).await.is_none() {
                    out.push(format!("kept a client that sends rubbish of kind {}", n % 5));
                }
                n += 1;
            }
            out
        })),
        ("the wrong version, a bad name or no greeting", |c, end| Box::pin(async move {
            let (key, mut out) = (Key::new(), vec![]);
            let names = ["", "   ", "\0\0", &"x".repeat(33), &"x".repeat(7000)].map(String::from);
            while Instant::now() < end {
                if let Some(link) = c.link(&key).await {
                    let (mut tx, rx) = link.open_bi().await.unwrap();
                    let _ = tx.write_all(b"TLGT\x01\x00\x00\x00").await;
                    let said = Rude { link, tx, rx, tick: 0 }.closed(3).await;
                    if said != Some(1) {
                        out.push(format!("an old version hears {said:?}"));
                    }
                }
                for name in &names {
                    let Some(r) = c.knock(&key, name, 1, 1).await else { continue };
                    let said = r.closed(3).await;
                    if said != Some(6) {
                        out.push(format!("a name of {} letters hears {said:?}", name.len()));
                    }
                }
                let other = c.end.connect_with(config(&key, b"h3"), c.addr, "tamberlight").unwrap();
                if timeout(Duration::from_secs(3), other).await.is_ok_and(|r| r.is_ok()) {
                    out.push("let in something that speaks another language".into());
                }
            }
            out.dedup();
            out
        })),
        ("thousands of requests a second", |c, end| Box::pin(async move {
            let key = Key::new();
            let Some(mut r) = c.join(&key).await else { return vec!["could not get in".into()] };
            let mut seq = 1;
            while Instant::now() < end {
                let many = asks(std::iter::repeat_n(Action::ListJobs, 500), seq);
                seq += 500;
                // Slows down when the server stops reading, which is right.
                if !matches!(timeout(Duration::from_secs(1), r.tx.write_all(&many)).await, Ok(Ok(())) | Err(_)) {
                    break;
                }
                for _ in 0..50 {
                    let _ = r.link.send_datagram(postcard::to_stdvec(&vec![wild_input(&mut Rng(4), 5)]).unwrap().into());
                }
                tokio::task::yield_now().await;
            }
            vec![]
        })),
        ("the same request again and numbers out of order", |c, end| Box::pin(async move {
            let key = Key::new();
            while Instant::now() < end {
                for first in [1, 0, u32::MAX] {
                    let Some(mut r) = c.knock(&key, "Rude", 7, first).await else { continue };
                    for seq in [1, 1, 5, 3, u32::MAX, u32::MAX, 0, 2] {
                        let _ = r.tx.write_all(&asks([Action::ListJobs], seq)).await;
                    }
                    r.listen().await;
                }
            }
            vec![]
        })),
        ("in and out many times a second, and two on one key", |c, end| Box::pin(async move {
            let key = Key::new();
            let again = || async {
                while Instant::now() < end {
                    let r = c.join(&key).await;
                    sleep(Duration::from_millis(20)).await;
                    if let Some(r) = r {
                        r.link.close(0u32.into(), b"");
                    }
                }
            };
            tokio::join!(again(), again(), again(), again());
            vec![]
        })),
        ("someone who never listens", |c, end| Box::pin(async move {
            let key = Key::new();
            while Instant::now() < end {
                let Some(mut r) = c.join(&key).await else { continue };
                let _ = timeout(Duration::from_secs(2), r.tx.write_all(&asks(std::iter::repeat_n(Action::ListJobs, 4000), 1))).await;
                sleep((end - Instant::now().min(end)).min(Duration::from_secs(20))).await;
            }
            vec![]
        })),
        ("rubbish straight to the port", |c, end| Box::pin(async move {
            let (socket, mut rng) = (tokio::net::UdpSocket::bind("127.0.0.1:0").await.unwrap(), Rng(5));
            while Instant::now() < end {
                for _ in 0..200 {
                    let long = [0, 1, 20, 1200, 1472][(rng.unit() * 5.0) as usize];
                    let mut b: Vec<u8> = (0..long).map(|_| (rng.unit() * 256.0) as u8).collect();
                    // Half of them look like the start of a connection.
                    if long > 6 && rng.unit() < 0.5 {
                        b[..6].copy_from_slice(&[0xc3, 0, 0, 0, 1, 8]);
                    }
                    let _ = socket.send_to(&b, c.addr).await;
                }
                sleep(Duration::from_millis(5)).await;
            }
            vec![]
        })),
        ("more players than there is room for", |c, end| Box::pin(async move {
            let keys: Vec<_> = (0..20).map(|_| Key::new()).collect();
            let (mut held, mut full) = (vec![], 0);
            for k in &keys {
                if let Some(r) = c.knock(k, "Rude", 1, 1).await {
                    match r.closed(1).await {
                        Some(2) => full += 1,
                        None => held.push(r),
                        Some(_) => {}
                    }
                }
            }
            sleep(end - Instant::now().min(end)).await;
            if held.len() < 16 && full > 0 { vec![] } else { vec![format!("{} got in, and {full} heard that it is full", held.len())] }
        })),
        ("many who say nothing", |c, end| Box::pin(async move {
            let mut held = vec![];
            while Instant::now() < end {
                for _ in 0..10 {
                    if let Some(l) = c.link(&Key::new()).await {
                        held.push(l);
                    }
                }
                held.retain(|l| l.close_reason().is_none());
                sleep(Duration::from_millis(100)).await;
            }
            if held.len() > 60 { vec![format!("{} silent connections are open", held.len())] } else { vec![] }
        })),
    ]
}

/// Runs the tricks one after another, each for a while, and then all together.
fn siege(args: &[&str], secs: f64) -> Vec<String> {
    let folder = Folder::new();
    let mut program = Program::start(&folder.0, args).unwrap();
    let mut wrong = vec![];
    let honest = Honest::start(program.addr);
    std::thread::sleep(Duration::from_millis(500));
    honest.take();
    let before = program.memory();
    let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
    let crowd = {
        let _in = runtime.enter();
        Crowd { end: Endpoint::client(([127, 0, 0, 1], 0).into()).unwrap(), addr: program.addr, ins: Arc::default() }
    };
    // Then all together, but for the last two, which take every place there is.
    let mut rounds: Vec<Vec<(&str, Trick)>> = tricks().into_iter().map(|t| vec![t]).collect();
    let at = rounds.len() - 2;
    rounds.insert(at, tricks().into_iter().take(at).collect());
    for round in rounds {
        let name = if round.len() > 1 { "all together" } else { round[0].0 };
        let local = tokio::task::LocalSet::new();
        let found = runtime.block_on(local.run_until(async {
            let end = Instant::now() + Duration::from_secs_f64(secs);
            let all: Vec<_> = round.iter().map(|(n, f)| (*n, tokio::task::spawn_local(f(crowd.clone(), end)))).collect();
            let mut found = vec![];
            for (n, t) in all {
                // "Full" and the like are not worth telling when everybody is there at once.
                let one = t.await.unwrap();
                if round.len() == 1 {
                    found.extend(one.into_iter().map(|w| format!("{n}: {w}")));
                }
            }
            found
        }));
        wrong.extend(found);
        let (s, memory) = (honest.take(), program.memory());
        let ins = crowd.ins.swap(0, Ordering::Relaxed);
        println!("{name}: let in {ins} times; honest player waited {:.2} s for a snapshot, {:.2} s for an answer; {memory:.0} MB", s.gap, s.answer);
        // Otherwise the trick was never played.
        let needs = round.iter().any(|t| !["the wrong version", "rubbish straight", "the same request", "many who", "more players"].iter().any(|n| t.0.starts_with(n)));
        if needs && ins == 0 {
            wrong.push(format!("{name}: nobody got in to try it"));
        }
        if !program.alive() {
            wrong.push(format!("{name}: the server is dead"));
            break;
        }
        if s.gap > 1.0 || s.answer > 2.0 || s.joins > 1 || s.ended.is_some() {
            wrong.push(format!("{name}: an honest player was let down: {s:?}"));
        }
    }
    let after = program.memory();
    if after > before + 150.0 {
        wrong.push(format!("memory went from {before:.0} to {after:.0} MB"));
    }
    let said = program.said.lock().unwrap().clone();
    println!("{} lines on its error output: {}", said.lines().count(), said.chars().take(1500).collect::<String>());
    wrong.extend(said.lines().filter(|l| l.contains("panicked")).map(String::from));
    drop(honest);
    if !program.stop() {
        wrong.push("does not stop when asked".into());
    }
    drop(program);
    if let Err(e) = folder.audit() {
        wrong.push(e);
    }
    match Program::start(&folder.0, args) {
        Ok(p) => drop(Honest::start(p.addr)),
        Err(e) => wrong.push(format!("does not open its save again: {e}")),
    }
    wrong
}

/// Every preview there is something behind.
fn everything() -> Vec<&'static str> {
    let folder = Folder::new();
    let there = |p: &Preview| match Program::start(&folder.0, &["--preview", p.name()]) {
        Ok(_) => true,
        Err(e) => {
            assert!(e.contains("not in this version yet"), "{}: {e}", p.name());
            false
        }
    };
    Preview::ALL.iter().filter(|p| there(p)).flat_map(|p| ["--preview", p.name()]).chain(["--players", "16"]).collect()
}

#[test]
fn rude_clients_harm_nobody() {
    assert_eq!(siege(&everything(), 0.6), Vec::<String>::new());
}

#[test]
#[ignore = "about five minutes, for the nightly run"]
fn rude_clients_harm_nobody_for_long() {
    assert_eq!(siege(&everything(), 8.0), Vec::<String>::new());
    assert_eq!(siege(&["--players", "16"], 5.0), Vec::<String>::new());
}

/// People who only knock should not keep the others out.
#[test]
fn a_silent_crowd_keeps_nobody_out() {
    let folder = Folder::new();
    let program = Program::start(&folder.0, &[]).unwrap();
    let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
    runtime.block_on(async {
        let crowd = Crowd { end: Endpoint::client(([127, 0, 0, 1], 0).into()).unwrap(), addr: program.addr, ins: Arc::default() };
        let end = Instant::now() + Duration::from_secs(12);
        let local = tokio::task::LocalSet::new();
        let silent = tricks().into_iter().find(|t| t.0 == "many who say nothing").unwrap().1;
        local.spawn_local(silent(crowd.clone(), end));
        let addr = program.addr;
        let honest = std::thread::spawn(move || {
            std::thread::sleep(Duration::from_secs(1));
            std::panic::catch_unwind(|| drop(Honest::start(addr))).is_ok()
        });
        local.await;
        assert!(honest.join().unwrap(), "could not join within ten seconds");
    });
}

/// Every new key is a new player with a new ship, for ever. They may not slow the others down.
#[test]
#[ignore = "longer, for the nightly run"]
fn passing_strangers_do_not_fill_the_world() {
    let folder = Folder::new();
    let program = Program::start(&folder.0, &["--players", "64"]).unwrap();
    let honest = Honest::start(program.addr);
    let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
    let busy = |p: &Program| {
        let text = std::fs::read_to_string(format!("/proc/{}/stat", p.child.id())).unwrap_or_default();
        text.rsplit(')').next().map_or(0.0, |t| t.split_whitespace().skip(11).take(2).filter_map(|n| n.parse::<f64>().ok()).sum::<f64>()) / 100.0
    };
    let load = |p: &Program| {
        std::thread::sleep(Duration::from_secs(8));
        let was = busy(p);
        std::thread::sleep(Duration::from_secs(4));
        (busy(p) - was) / 4.0
    };
    let first = load(&program);
    let mut last = first;
    for n in 1..=3 {
        runtime.block_on(async {
            let crowd = Crowd { end: Endpoint::client(([127, 0, 0, 1], 0).into()).unwrap(), addr: program.addr, ins: Arc::default() };
            for _ in 0..100 {
                if let Some(r) = crowd.join(&Key::new()).await {
                    r.link.close(0u32.into(), b"");
                }
                sleep(Duration::from_millis(100)).await;
            }
            println!("{} strangers came", crowd.ins.load(Ordering::Relaxed));
        });
        last = load(&program);
        println!("after {} strangers: {:.0}% of one processor, {:.0} MB, save {} kB, honest {:?}", n * 100, last * 100.0, program.memory(), std::fs::metadata(folder.save()).unwrap().len() / 1024, honest.take());
    }
    assert!(last < first * 3.0 + 0.05, "the empty server went from {:.0}% to {:.0}% of one processor", first * 100.0, last * 100.0);
}

// Starting

/// What a server says that will not start.
fn refusal(save: &Path, args: &[&str]) -> String {
    match Program::start(save, args) {
        Ok(_) => "STARTED".into(),
        Err(e) => e,
    }
}
fn stopped(folder: &Folder, args: &[&str]) {
    let mut p = Program::start(&folder.0, args).unwrap();
    drop(Honest::start(p.addr));
    assert!(p.stop());
}

#[test]
fn a_server_that_cannot_start_says_why() {
    let mut told: Vec<(&str, String)> = vec![];
    let folder = Folder::new();
    for (what, args) in [("unknown flag", &["--nope"][..]), ("no value", &["--port"]), ("bad port", &["--port", "70000"]), ("bad address", &["--bind", "here"]), ("unknown preview", &["--preview", "nope"]), ("no such data", &["--data", "/nowhere/at/all"])] {
        told.push((what, refusal(&folder.0, args)));
    }
    let good = Folder::new();
    stopped(&good, &[]);
    let whole = std::fs::read(good.save()).unwrap();
    for (what, bytes) in [("half a save", whole[..whole.len() / 2].to_vec()), ("a save that is something else", b"this is a letter to my aunt".repeat(50)), ("a save cut to 100 bytes", whole[..100].to_vec())] {
        let f = Folder::new();
        std::fs::create_dir_all(&f.0).unwrap();
        std::fs::write(f.save(), &bytes).unwrap();
        told.push((what, refusal(&f.0, &[])));
        assert_eq!(std::fs::read(f.save()).unwrap(), bytes, "{what}: changed the file it could not read");
    }
    told.push(("a single-player world opened online", {
        let f = Folder::new();
        stopped(&f, &["--solo"]);
        refusal(&f.0, &[])
    }));
    told.push(("an online world opened for tests", refusal(&good.0, &["--test"])));
    told.push(("a folder that cannot be made", refusal(&good.save().join("under/a/file"), &[])));
    std::fs::write(good.0.join("server.key"), "oops").unwrap();
    told.push(("a damaged key", refusal(&good.0, &[])));
    let two = Folder::new();
    let first = Program::start(&two.0, &[]).unwrap();
    told.push(("two servers on one save", refusal(&two.0, &[])));
    told.push(("a port in use", refusal(&folder.0, &["--port", &first.addr.port().to_string()])));
    for (what, said) in &told {
        println!("{what}: {}", said.trim());
    }
    let wrong: Vec<_> = told.iter().filter(|(_, said)| said.trim().is_empty() || said == "STARTED" || said.contains("panicked")).collect();
    assert!(wrong.is_empty(), "{wrong:#?}");
}

/// Bytes changed in the middle of a save. It may not open, or not have lost anything anybody could
/// tell, but it may not crash.
#[test]
#[ignore = "longer, for the nightly run"]
fn a_rotten_save_does_not_crash_the_server() {
    let good = Folder::new();
    stopped(&good, &[]);
    let (whole, mut rng, mut wrong) = (std::fs::read(good.save()).unwrap(), Rng(9), vec![]);
    for n in 0..60 {
        let f = Folder::new();
        std::fs::create_dir_all(&f.0).unwrap();
        let mut bytes = whole.clone();
        let at = 100 + (rng.unit() * (bytes.len() - 200) as f64) as usize;
        bytes[at..at + 40].fill(if n % 2 == 0 { 0xff } else { 0 });
        std::fs::write(f.save(), bytes).unwrap();
        let said = match Program::start(&f.0, &[]) {
            Ok(mut p) => {
                std::thread::sleep(Duration::from_millis(300));
                let alive = p.alive();
                let said = p.said.lock().unwrap().clone();
                if alive { said } else { format!("died: {said}") }
            }
            Err(e) => e,
        };
        println!("{at}: {}", said.trim());
        if said.contains("panicked") || said.contains("died") {
            wrong.push(format!("{at}: {said}"));
        }
    }
    assert_eq!(wrong, Vec::<String>::new());
}

/// Stopped dead while players come and go and property changes hands.
#[test]
fn killed_at_any_moment_the_save_opens_again() {
    let (folder, mut rng) = (Folder::new(), Rng(11));
    for n in 0..if cfg!(debug_assertions) { 3 } else { 15 } {
        let program = Program::start(&folder.0, &["--players", "8"]).unwrap_or_else(|e| panic!("start {n}: {e}"));
        let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
        runtime.block_on(async {
            let crowd = Crowd { end: Endpoint::client(([127, 0, 0, 1], 0).into()).unwrap(), addr: program.addr, ins: Arc::default() };
            let work = async {
                loop {
                    drop(crowd.join(&Key::new()).await);
                }
            };
            let _ = timeout(Duration::from_secs_f64(0.05 + rng.unit() * 0.5), work).await;
        });
        drop(program);
        folder.audit().unwrap_or_else(|e| panic!("after kill {n}: {e}"));
    }
}

/// Couriers who start again as new players whenever they are paid, over lines that keep changing, with
/// rude clients beside them. With `KILL` the program is stopped dead that often, in seconds. Without,
/// it shows whether the program keeps growing.
///
///     KILL=97 MINUTES=60 cargo test --release -p tl-bots --test nonsense hours -- --ignored --nocapture
#[test]
#[ignore = "as long as you like, by hand"]
fn hours_on_the_real_program() {
    use tl_bots::{net_link::NetBot, pilot::Stage};
    use tl_net::badlink::{BadLink, Quality};
    let get = |k: &str, d: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
    let (minutes, kill) = (get("MINUTES", 2), get("KILL", 0));
    let (folder, args) = (Folder::new(), everything());
    let mut program = Program::start(&folder.0, &args).unwrap();
    let addr = program.addr;
    let bad = BadLink::start(addr, Quality::new(300, 30, 3.0)).unwrap();
    let over = Arc::new(AtomicBool::new(false));
    let (rude, stop, start) = (get("RUDE", 1) > 0, over.clone(), Instant::now());
    let crowd = std::thread::spawn(move || {
        let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap();
        let _in = runtime.enter();
        let crowd = Crowd { end: Endpoint::client(([127, 0, 0, 1], 0).into()).unwrap(), addr, ins: Arc::default() };
        // One stranger and three couriers: a fifth ship finds every hangar taken.
        while rude && !stop.load(Ordering::Relaxed) {
            let local = tokio::task::LocalSet::new();
            runtime.block_on(local.run_until(async {
                let end = Instant::now() + Duration::from_secs(minutes * 60).saturating_sub(start.elapsed());
                let all: Vec<_> = tricks().into_iter().take(1).map(|(_, f)| tokio::task::spawn_local(f(crowd.clone(), end))).collect();
                for t in all {
                    let _ = t.await;
                }
            }));
        }
    });
    let mut accounts = vec![];
    let mut courier = |n: usize| {
        let id = Identity::generate().unwrap();
        accounts.push(id.account());
        NetBot::new(ConnectOptions::new(bad.addr().to_string(), format!("Courier {n}"), id)).unwrap()
    };
    let mut bots: Vec<NetBot> = (0..3).map(&mut courier).collect();
    let mut last_moved = vec![(Instant::now(), None, DVec3::ZERO); bots.len()];
    let (mut last, mut kills, mut told, mut paid, mut wrong) = (Instant::now(), 0, 0, 0, vec![]);
    while start.elapsed().as_secs() < minutes * 60 {
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        for (n, b) in bots.iter_mut().enumerate() {
            b.frame(dt);
            let (key, at) = (Some((b.pilot.stage, b.pilot.job_stage)), b.pilot.position().map_or(DVec3::ZERO, |p| p.pos));
            if key != last_moved[n].1 || at.distance(last_moved[n].2) > 2.0 {
                last_moved[n] = (Instant::now(), key, at);
            }
            let stuck = last_moved[n].0.elapsed().as_secs() > 480;
            let done = b.pilot.stage == Stage::Paid;
            if done || stuck || b.link.ended.is_some() {
                paid += usize::from(done);
                wrong.extend(b.pilot.faults.iter().map(|f| format!("courier {n}: {f}")));
                if !done {
                    wrong.push(format!("courier {n} at {:.0} s: stuck {stuck}, {:?}, {:?} at {at:.1}, refused {:?}, ended {:?}", start.elapsed().as_secs_f64(), b.pilot.stage, b.pilot.job_stage, b.pilot.refusals, b.link.ended));
                    println!("FAULT {}", wrong.last().unwrap());
                }
                *b = courier(n);
                last_moved[n] = (Instant::now(), None, DVec3::ZERO);
            }
        }
        if kill > 0 && start.elapsed().as_secs() > kill * (kills + 1) || !program.alive() {
            kills += 1;
            if !program.alive() {
                wrong.push(format!("the server died: {}", program.said.lock().unwrap()));
                println!("FAULT {}", wrong.last().unwrap());
            }
            wrong.extend(program.said.lock().unwrap().lines().filter(|l| l.contains("panicked")).map(String::from));
            drop(program);
            if let Err(e) = folder.audit() {
                wrong.push(format!("after kill {kills}: {e}"));
                println!("FAULT {}", wrong.last().unwrap());
            }
            let port = addr.port().to_string();
            let args: Vec<&str> = args.iter().copied().chain(["--port", &port]).collect();
            program = Program::start(&folder.0, &args).unwrap();
        }
        if start.elapsed().as_secs() / 60 > told {
            told += 1;
            let line = [Quality::new(300, 30, 3.0), Quality::new(40, 5, 0.0), Quality::new(500, 150, 10.0), Quality::new(150, 40, 1.0)][told as usize % 4];
            bad.set(line);
            let size = std::fs::metadata(folder.save()).map_or(0, |m| m.len()) / 1024;
            println!("{told} min, {kills} kills, {paid} paid, {:.1} MB, save {size} kB: {:?}", program.memory(), bots.iter().map(|b| (b.pilot.stage, b.link.joins)).collect::<Vec<_>>());
        }
        std::thread::sleep(Duration::from_millis(8));
    }
    over.store(true, Ordering::Relaxed);
    crowd.join().unwrap();
    let said = program.said.lock().unwrap().clone();
    println!("it said {} lines: {}", said.lines().count(), said.chars().take(3000).collect::<String>());
    drop((bots, program));
    if let Err(e) = folder.audit() {
        wrong.push(format!("at the end: {e}"));
    }
    println!("{paid} deliveries paid, {} players, {kills} kills", accounts.len());
    assert_eq!(wrong, Vec::<String>::new());
}

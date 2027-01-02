use crate::{
    client::transport,
    congestion::GameWindowFactory,
    identity::{provider, CheckPlayer, Fingerprint, Identity, ALPN},
    input::{check_action, InputBuffer},
    voice::{Hearing, Over, Talking},
    wire::*,
    NetError, DEFAULT_PORT,
};
use quinn::{crypto::rustls::QuicServerConfig, Connection, Endpoint, Incoming, VarInt};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, HashMap, VecDeque},
    net::SocketAddr,
    sync::{
        atomic::{AtomicBool, AtomicU64, Ordering},
        mpsc as std_mpsc, Arc, Mutex, MutexGuard,
    },
    time::{Duration, Instant},
};
use tl_core::{
    msg::{Action, Channel, Control, Refusal, Snapshot, ToClient},
    AccountId, Tick, TxId,
};
use tokio::{sync::mpsc, time::timeout};

#[derive(Clone)]
pub struct ServerOptions {
    pub bind: SocketAddr,
    pub identity: Identity,
    /// Connections of every kind, including ones still introducing themselves. How many may
    /// play is for the game to say, with [`Server::refuse`].
    pub max_connections: usize,
}

impl ServerOptions {
    pub fn new(identity: Identity) -> Self {
        Self { bind: ([0, 0, 0, 0], DEFAULT_PORT).into(), identity, max_connections: 64 }
    }
}

/// Why a server closed a connection.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RefuseReason {
    WrongVersion,
    Full,
    NotAllowed,
    /// The same account connected from somewhere else.
    SignedInElsewhere,
    /// Coming back soon; the client keeps trying.
    Restarting,
    BadName,
    /// Sent something no honest client sends.
    BadData,
    /// Could not keep up, or never got its greeting through, as on a very bad line. The client keeps trying.
    TooSlow,
}

impl RefuseReason {
    const ALL: [Self; 8] =
        [Self::WrongVersion, Self::Full, Self::NotAllowed, Self::SignedInElsewhere, Self::Restarting, Self::BadName, Self::BadData, Self::TooSlow];
    pub(crate) fn code(self) -> VarInt {
        VarInt::from_u32(self as u32 + 1)
    }
    pub(crate) fn from_code(code: VarInt) -> Option<Self> {
        Self::ALL.into_iter().find(|r| r.code() == code)
    }
}

/// Names one connection, so an answer meant for an old one cannot reach a newer one.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct ConnId(u64);

/// Names one request, across reconnects.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub struct RequestId {
    session: u128,
    seq: u32,
}

#[derive(Clone, Debug, PartialEq)]
pub enum ServerEvent {
    /// Answer with [`Server::accept`] or [`Server::refuse`]. After accepting, send `Welcome`
    /// and everything the player can see.
    Join { account: AccountId, conn: ConnId, name: String },
    /// Always comes between two `Join`s of one account. `on_purpose` if they said goodbye rather
    /// than dropping out.
    Leave { account: AccountId, on_purpose: bool },
    /// Seen once per request however often it was sent; answer with [`Server::reply`].
    /// `tx` is the same if the client has to ask again after a server crash, so using it for
    /// the property change makes the whole thing happen once.
    Request { account: AccountId, id: RequestId, tx: TxId, action: Action },
}

/// The server's end of every connection. All calls return at once.
pub struct Server {
    runtime: tokio::runtime::Runtime,
    endpoint: Endpoint,
    shared: Arc<Shared>,
    events: Mutex<std_mpsc::Receiver<ServerEvent>>,
    fingerprint: Fingerprint,
}

struct Shared {
    /// Last tick simulated.
    now: AtomicU64,
    next_conn: AtomicU64,
    state: Mutex<State>,
}

struct State {
    peers: HashMap<AccountId, Peer>,
    sessions: HashMap<AccountId, Session>,
    hearing: HashMap<AccountId, Hearing>,
    speaking: HashMap<AccountId, Speech>,
    events: std_mpsc::Sender<ServerEvent>,
}

struct Peer {
    conn: ConnId,
    link: Connection,
    out: mpsc::Sender<FromServer>,
    accepted: bool,
    resumed: bool,
    inputs: InputBuffer,
}

struct Speech {
    since: Instant,
    last: Instant,
    over: Over,
    /// How often they may still go over to another channel, as of `changed`.
    changes: f64,
    changed: Instant,
    /// Came before anyone said who can hear it.
    held: Vec<(Over, u16, Vec<u8>)>,
}

impl Speech {
    fn new(over: Over) -> Self {
        let now = Instant::now();
        Self { since: now, last: now, over, changes: CHANGES, changed: now, held: Vec::new() }
    }

    /// Whether they may speak on this now. Each change has to be worked out, so there is a limit to them.
    fn goes_over(&mut self, over: Over) -> bool {
        self.last = Instant::now();
        if over == self.over {
            return true;
        }
        self.changes = (self.changes + self.changed.elapsed().as_secs_f64() * CHANGES_PER_SECOND).min(CHANGES);
        self.changed = self.last;
        let may = self.changes >= 1.0;
        if may {
            (self.over, self.changes) = (over, self.changes - 1.0);
        }
        may
    }
}

/// Someone silent for this long is no longer speaking.
const PAUSE: Duration = Duration::from_secs(2);

/// Outlives a connection, so a reply lost with it can be given again.
struct Session {
    id: u128,
    highest: u32,
    replies: BTreeMap<u32, Result<(), Refusal>>,
    seen: Instant,
}

const KEEP_SESSION: Duration = Duration::from_secs(3600);
/// Unread messages allowed before a client counts as unable to keep up.
const QUEUE: usize = 8192;
/// Requests a second, and how many may be saved up. Excess waits; none are lost.
const RATE: f64 = 20.0;
const BURST: f64 = 40.0;
const INPUT_PACKETS_PER_SECOND: u32 = 120;
/// Speech is 50 a second. The rest is for ones that were held up and come together.
const VOICE_PACKETS_PER_SECOND: u32 = 75;
/// Ours takes about 3,000. All of it is sent on to everyone who hears.
const VOICE_BYTES_PER_SECOND: usize = 10_000;
/// Changes of channel in the middle of speaking, and how many may be saved up.
const CHANGES_PER_SECOND: f64 = 2.0;
const CHANGES: f64 = 6.0;
const INTRODUCTION: Duration = Duration::from_secs(5);

impl Shared {
    fn state(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(|e| e.into_inner())
    }
}

impl Server {
    pub fn start(options: ServerOptions) -> Result<Self, NetError> {
        let setup = |e: &dyn std::fmt::Display| NetError::Setup(e.to_string());
        let provider = provider();
        let mut tls = rustls::ServerConfig::builder_with_provider(provider.clone())
            .with_protocol_versions(&[&rustls::version::TLS13])
            .map_err(|e| setup(&e))?
            .with_client_cert_verifier(Arc::new(CheckPlayer { provider }))
            .with_single_cert(options.identity.chain(), options.identity.private_key())
            .map_err(|e| setup(&e))?;
        tls.alpn_protocols = vec![ALPN.to_vec()];
        let mut config = quinn::ServerConfig::with_crypto(Arc::new(QuicServerConfig::try_from(tls).map_err(|e| setup(&e))?));
        let mut transport = transport();
        // One stream per player, opened by the client.
        transport.max_concurrent_bidi_streams(1u32.into());
        transport.congestion_controller_factory(Arc::new(GameWindowFactory));
        config.transport_config(Arc::new(transport));

        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(2).thread_name("tl-net").enable_all().build()?;
        let endpoint = {
            let _in = runtime.enter();
            let socket = std::net::UdpSocket::bind(options.bind)?;
            Endpoint::new(endpoint_config(&options.identity), Some(config), socket, Arc::new(quinn::TokioRuntime))?
        };
        let (tx, rx) = std_mpsc::channel();
        let shared = Arc::new(Shared {
            now: AtomicU64::new(0),
            next_conn: AtomicU64::new(1),
            state: Mutex::new(State { peers: HashMap::new(), sessions: HashMap::new(), hearing: HashMap::new(), speaking: HashMap::new(), events: tx }),
        });
        runtime.spawn(listen(endpoint.clone(), shared.clone(), options.max_connections));
        Ok(Self { runtime, endpoint, shared, events: Mutex::new(rx), fingerprint: options.identity.fingerprint() })
    }

    pub fn local_addr(&self) -> std::io::Result<SocketAddr> {
        self.endpoint.local_addr()
    }
    pub fn fingerprint(&self) -> Fingerprint {
        self.fingerprint
    }

    pub fn poll(&self) -> Option<ServerEvent> {
        self.events.lock().unwrap_or_else(|e| e.into_inner()).try_recv().ok()
    }

    /// Lets a player in. Ignored if that connection has gone already; its `Leave` is coming.
    pub fn accept(&self, account: AccountId, conn: ConnId, tick: Tick) {
        let mut state = self.shared.state();
        if let Some(p) = state.peers.get_mut(&account).filter(|p| p.conn == conn && !p.accepted) {
            p.accepted = true;
            let _ = p.out.try_send(FromServer::Accepted { tick, resumed: p.resumed });
            let session = &state.sessions[&account];
            let p = &state.peers[&account];
            for (seq, result) in &session.replies {
                let _ = p.out.try_send(FromServer::Msg(ToClient::Reply { seq: *seq, result: *result }));
            }
        }
    }

    /// Turns away a `Join`, or ends a connection already accepted. A `Leave` follows.
    pub fn refuse(&self, account: AccountId, reason: RefuseReason) {
        if let Some(p) = self.shared.state().peers.get(&account) {
            p.link.close(reason.code(), b"");
        }
    }

    /// Reliable and in order. For replies use [`Server::reply`].
    pub fn send(&self, account: AccountId, msg: ToClient) {
        debug_assert!(!matches!(msg, ToClient::Reply { .. }), "use Server::reply");
        self.queue(account, FromServer::Msg(msg));
    }

    fn queue(&self, account: AccountId, msg: FromServer) {
        if let Some(p) = self.shared.state().peers.get(&account).filter(|p| p.accepted) {
            if let Err(mpsc::error::TrySendError::Full(_)) = p.out.try_send(msg) {
                p.link.close(RefuseReason::TooSlow.code(), b"");
            }
        }
    }

    pub fn reply(&self, account: AccountId, id: RequestId, result: Result<(), Refusal>) {
        let mut state = self.shared.state();
        let Some(session) = state.sessions.get_mut(&account).filter(|s| s.id == id.session) else { return };
        session.replies.insert(id.seq, result);
        // Not accepted yet: `accept` sends every remembered reply.
        if let Some(p) = state.peers.get(&account).filter(|p| p.accepted) {
            if let Err(mpsc::error::TrySendError::Full(_)) = p.out.try_send(FromServer::Msg(ToClient::Reply { seq: id.seq, result })) {
                // It comes again on `accept`, so they do not wait for it for ever.
                p.link.close(RefuseReason::TooSlow.code(), b"");
            }
        }
    }

    /// The input for this tick. Call once per player per tick.
    pub fn take_input(&self, account: AccountId, tick: Tick) -> Control {
        self.shared.state().peers.get_mut(&account).map_or(Control::None, |p| p.inputs.take(tick))
    }

    /// Say which tick has just been simulated; inputs for it and earlier are now too late.
    pub fn finished(&self, tick: Tick) {
        self.shared.now.store(tick.0, Ordering::Relaxed);
    }

    /// Unreliable. `own` is the exact simulated state of whatever this player controls, in any
    /// form the client's prediction understands. `acked_input` is filled in here.
    pub fn snapshot(&self, account: AccountId, snap: &mut Snapshot, own: Option<&[u8]>) {
        let packed: Vec<_> = snap.entities.iter().map(PackedEntity::new).collect();
        self.snapshot_packed(account, snap, &packed.iter().collect::<Vec<_>>(), own);
    }

    /// The same with things packed beforehand, once for everyone. `snap.entities` is not looked at.
    pub fn snapshot_packed(&self, account: AccountId, snap: &mut Snapshot, entities: &[&PackedEntity], own: Option<&[u8]>) {
        let (link, margin, out) = {
            let state = self.shared.state();
            let Some(p) = state.peers.get(&account).filter(|p| p.accepted) else { return };
            snap.acked_input = p.inputs.acked();
            (p.link.clone(), p.inputs.margin(snap.tick), p.out.clone())
        };
        let Some(room) = link.max_datagram_size() else { return };
        let (packets, by_stream) = pack(snap, entities, own, margin, room);
        for p in packets {
            let _ = link.send_datagram(p.into());
        }
        if let (true, Some(own)) = (by_stream, own) {
            let _ = out.try_send(FromServer::Own { tick: snap.tick, acked_input: snap.acked_input, state: own.to_vec() });
        }
    }

    /// Who is speaking, who began first coming first, and whether that includes someone not in the last
    /// [`Server::set_hearing`], or not on that channel.
    pub fn speaking(&self) -> (Vec<Talking>, bool) {
        let mut state = self.shared.state();
        let state = &mut *state;
        state.speaking.retain(|_, s| s.last.elapsed() < PAUSE);
        let new = state.speaking.iter().any(|(a, s)| state.hearing.get(a).is_none_or(|h| h.over != s.over));
        let mut all: Vec<_> = state.speaking.iter().map(|(who, s)| (s.since, Talking { who: *who, over: s.over })).collect();
        all.sort_by_key(|(since, t)| (*since, t.who));
        (all.into_iter().map(|(_, t)| t).collect(), new)
    }

    /// Who can hear whom from now on. Speech is passed on as it arrives, without waiting for a tick,
    /// for as long as it goes out on what was asked about here. Only the first of it waits for this call.
    pub fn set_hearing(&self, hearing: HashMap<AccountId, Hearing>) {
        let mut state = self.shared.state();
        state.hearing = hearing;
        let held: Vec<_> = state.speaking.iter_mut().flat_map(|(a, s)| std::mem::take(&mut s.held).into_iter().map(|h| (*a, h))).collect();
        for (from, (over, seq, frame)) in held {
            to_hearers(&state, from, over, seq, &frame);
        }
    }

    pub fn ping(&self, account: AccountId) -> Option<Duration> {
        self.shared.state().peers.get(&account).map(|p| p.link.rtt())
    }

    /// Tells everyone the server is restarting, so their clients wait and come back.
    pub fn shutdown(self) {
        self.endpoint.close(RefuseReason::Restarting.code(), b"");
        self.runtime.block_on(async {
            let _ = timeout(Duration::from_secs(1), self.endpoint.wait_idle()).await;
        });
    }
}

/// After a crash, the new server gets packets for connections it knows nothing about. With a key
/// that outlives it, it can prove to those clients that they should start again at once, rather
/// than leaving them to time out.
fn endpoint_config(identity: &Identity) -> quinn::EndpointConfig {
    let key = ring::hmac::Key::new(ring::hmac::HMAC_SHA256, &identity.secret("reset"));
    let mut config = quinn::EndpointConfig::new(Arc::new(key));
    config.cid_generator(|| Box::new(RandomIds));
    config
}

/// The usual generator marks its ids with a key made at each start, and ignores ids without its
/// mark. That would silence the reset above.
struct RandomIds;

impl quinn::ConnectionIdGenerator for RandomIds {
    fn generate_cid(&mut self) -> quinn::ConnectionId {
        quinn::ConnectionId::new(&rand::random::<[u8; 8]>())
    }
    fn cid_len(&self) -> usize {
        8
    }
    fn cid_lifetime(&self) -> Option<Duration> {
        None
    }
}

async fn listen(endpoint: Endpoint, shared: Arc<Shared>, most: usize) {
    // Connections that have not said who they are, oldest first.
    let mut strangers: VecDeque<(Arc<AtomicBool>, tokio::task::AbortHandle)> = VecDeque::new();
    while let Some(incoming) = endpoint.accept().await {
        strangers.retain(|(known, task)| !known.load(Ordering::Relaxed) && !task.is_finished());
        let open = endpoint.open_connections();
        // Full, but someone who says nothing makes way: a real player takes a moment to say hello.
        // What was cut off still counts as open for a little while.
        if open >= most && open < most * 4 && incoming.remote_address_validated() {
            if let Some((known, silent)) = strangers.pop_front() {
                // Whoever says hello at this very moment stays.
                if !known.swap(true, Ordering::AcqRel) {
                    silent.abort();
                }
                strangers.push_back(greet(incoming, &shared));
                continue;
            }
        }
        if open >= most && (incoming.remote_address_validated() || strangers.is_empty()) {
            incoming.refuse();
        } else if open >= most / 2 && !incoming.remote_address_validated() {
            // Busy: make strangers prove their address before spending effort on them.
            let _ = incoming.retry();
        } else {
            strangers.push_back(greet(incoming, &shared));
        }
    }
}

fn greet(incoming: Incoming, shared: &Arc<Shared>) -> (Arc<AtomicBool>, tokio::task::AbortHandle) {
    let known = Arc::new(AtomicBool::new(false));
    let task = tokio::spawn(introduce(incoming, shared.clone(), known.clone()));
    (known, task.abort_handle())
}

async fn introduce(incoming: Incoming, shared: Arc<Shared>, known: Arc<AtomicBool>) {
    let Ok(Ok(link)) = timeout(INTRODUCTION, async { incoming.await }).await else { return };
    let account = link
        .peer_identity()
        .and_then(|i| i.downcast::<Vec<rustls::pki_types::CertificateDer<'static>>>().ok())
        .and_then(|chain| chain.first().map(|c| Fingerprint::of(c).account()));
    let Some(account) = account else { return };
    let hello = timeout(INTRODUCTION, async {
        let (tx, mut rx) = link.accept_bi().await.map_err(|_| RefuseReason::BadData)?;
        let mut greeting = [0; 8];
        rx.read_exact(&mut greeting).await.map_err(|_| RefuseReason::BadData)?;
        match greeting_version(&greeting) {
            Some(v) if v == version() => {}
            Some(_) => return Err(RefuseReason::WrongVersion),
            None => return Err(RefuseReason::BadData),
        }
        let hello: Hello = read_framed(&mut rx, MAX_FROM_CLIENT).await.ok_or(RefuseReason::BadData)?;
        let name = clean_name(&hello.name).ok_or(RefuseReason::BadName)?;
        Ok((tx, rx, hello, name))
    })
    .await
    .unwrap_or(Err(RefuseReason::TooSlow));
    if known.swap(true, Ordering::AcqRel) {
        return;
    }
    match hello {
        Ok((tx, rx, hello, name)) => serve(link, account, tx, rx, hello, name, shared).await,
        Err(reason) => link.close(reason.code(), b""),
    }
}

async fn serve(
    link: Connection,
    account: AccountId,
    mut tx: quinn::SendStream,
    mut rx: quinn::RecvStream,
    hello: Hello,
    name: String,
    shared: Arc<Shared>,
) {
    let conn = ConnId(shared.next_conn.fetch_add(1, Ordering::Relaxed));
    let (out, mut queue) = mpsc::channel(QUEUE);
    {
        let mut state = shared.state();
        let state = &mut *state;
        if let Some(old) = state.peers.remove(&account) {
            old.link.close(RefuseReason::SignedInElsewhere.code(), b"");
            let _ = state.events.send(ServerEvent::Leave { account, on_purpose: false });
        }
        let now = Instant::now();
        state.sessions.retain(|a, s| *a == account || now - s.seen < KEEP_SESSION);
        let resumed = state.sessions.get(&account).is_some_and(|s| s.id == hello.session);
        if !resumed {
            let fresh = Session { id: hello.session, highest: hello.first_seq.saturating_sub(1), replies: BTreeMap::new(), seen: now };
            state.sessions.insert(account, fresh);
        }
        let session = state.sessions.get_mut(&account).unwrap();
        session.replies.retain(|seq, _| *seq >= hello.first_seq);
        session.seen = now;
        state.peers.insert(account, Peer { conn, link: link.clone(), out, accepted: false, resumed, inputs: InputBuffer::default() });
        let _ = state.events.send(ServerEvent::Join { account, conn, name });
    }

    let writer = async {
        while let Some(msg) = queue.recv().await {
            // Send whatever else is ready in the same packet.
            let mut bytes = framed(&msg);
            while let Some(more) = (bytes.len() < 32_768).then(|| queue.try_recv().ok()).flatten() {
                bytes.extend(framed(&more));
            }
            if tx.write_all(&bytes).await.is_err() {
                return None;
            }
        }
        None
    };
    let requests = async {
        let (mut saved, mut last) = (BURST, Instant::now());
        loop {
            let Some(req) = read_framed::<ClientFrame>(&mut rx, MAX_FROM_CLIENT).await else {
                return Some(RefuseReason::BadData);
            };
            saved = (saved + last.elapsed().as_secs_f64() * RATE).min(BURST) - 1.0;
            last = Instant::now();
            if saved < 0.0 {
                tokio::time::sleep(Duration::from_secs_f64(-saved / RATE)).await;
            }
            take_request(&shared, account, conn, hello.session, req);
        }
    };
    let inputs = async {
        let (mut second, mut count, mut spoken, mut weight) = (Instant::now(), 0, 0, 0);
        while let Ok(bytes) = link.read_datagram().await {
            if second.elapsed() > Duration::from_secs(1) {
                (second, count, spoken, weight) = (Instant::now(), 0, 0, 0);
            }
            if let Some(voice) = read_voice_up(&bytes) {
                let Some((over, seq, frame)) = voice else { return Some(RefuseReason::BadData) };
                spoken += 1;
                weight += frame.len();
                if spoken <= VOICE_PACKETS_PER_SECOND && weight <= VOICE_BYTES_PER_SECOND {
                    pass_on(&shared, account, conn, over, seq, frame);
                }
                continue;
            }
            count += 1;
            if count > INPUT_PACKETS_PER_SECOND {
                continue;
            }
            let Some(frames) = decode::<Inputs>(&bytes).filter(|f| f.len() <= INPUTS_PER_PACKET) else {
                return Some(RefuseReason::BadData);
            };
            let now = Tick(shared.now.load(Ordering::Relaxed));
            if let Some(p) = shared.state().peers.get_mut(&account).filter(|p| p.conn == conn) {
                p.inputs.push(now, frames);
            }
        }
        None
    };
    let reason = tokio::select! {
        r = writer => r,
        r = requests => r,
        r = inputs => r,
        _ = link.closed() => None,
    };
    // Does nothing if the connection is closed already.
    let on_purpose = matches!(link.close_reason(), Some(quinn::ConnectionError::ApplicationClosed(c)) if c.error_code == 0u32.into());
    link.close(reason.unwrap_or(RefuseReason::TooSlow).code(), b"");

    let mut state = shared.state();
    if state.peers.get(&account).is_some_and(|p| p.conn == conn) {
        state.peers.remove(&account);
        let _ = state.events.send(ServerEvent::Leave { account, on_purpose });
    }
    if let Some(s) = state.sessions.get_mut(&account).filter(|s| s.id == hello.session) {
        s.seen = Instant::now();
    }
}

fn pass_on(shared: &Shared, account: AccountId, conn: ConnId, over: Over, seq: u16, frame: &[u8]) {
    let mut state = shared.state();
    let state = &mut *state;
    if !state.peers.get(&account).is_some_and(|p| p.conn == conn && p.accepted) {
        return;
    }
    let speech = state.speaking.entry(account).or_insert_with(|| Speech::new(over));
    if !speech.goes_over(over) {
        return;
    }
    if state.hearing.get(&account).is_some_and(|h| h.over == over) {
        to_hearers(state, account, over, seq, frame);
    } else if speech.held.len() < 10 {
        speech.held.push((over, seq, frame.to_vec()));
    }
}

fn to_hearers(state: &State, from: AccountId, over: Over, seq: u16, frame: &[u8]) {
    let Some(hearing) = state.hearing.get(&from).filter(|h| h.over == over) else { return };
    // The same bytes for everyone it reaches in the same way.
    let by = |on| voice_down(hearing.from, on, seq, frame);
    let (near, radio) = (by(Channel::Nearby), by(over.radio.unwrap_or(Channel::Nearby)));
    for (p, on) in hearing.to.iter().filter_map(|(a, on)| Some((state.peers.get(a)?, *on))).filter(|(p, _)| p.accepted) {
        let _ = p.link.send_datagram(if on == Channel::Nearby { near.clone() } else { radio.clone() }.into());
    }
}

fn take_request(shared: &Shared, account: AccountId, conn: ConnId, session_id: u128, req: ClientFrame) {
    let mut state = shared.state();
    let state = &mut *state;
    if state.peers.get(&account).is_none_or(|p| p.conn != conn) {
        return;
    }
    let Some(session) = state.sessions.get_mut(&account) else { return };
    if req.seq <= session.highest {
        // Asked before. Its reply was remembered and sent on `accept`, or is still to come.
        return;
    }
    session.highest = req.seq;
    // The client only waits for 64 at a time, so older replies must have arrived.
    while session.replies.len() > 256 {
        session.replies.pop_first();
    }
    let id = RequestId { session: session_id, seq: req.seq };
    let event = if check_action(&req.action) {
        ServerEvent::Request { account, id, tx: tx_id(account, id), action: req.action }
    } else {
        session.replies.insert(req.seq, Err(Refusal::Invalid));
        if let Some(p) = state.peers.get(&account).filter(|p| p.accepted) {
            let _ = p.out.try_send(FromServer::Msg(ToClient::Reply { seq: req.seq, result: Err(Refusal::Invalid) }));
        }
        return;
    };
    let _ = state.events.send(event);
}

fn tx_id(account: AccountId, id: RequestId) -> TxId {
    let mut h = Sha256::new();
    h.update(b"request");
    h.update(account.0.to_be_bytes());
    h.update(id.session.to_be_bytes());
    h.update(id.seq.to_be_bytes());
    TxId(u128::from_be_bytes(h.finalize()[..16].try_into().unwrap()))
}

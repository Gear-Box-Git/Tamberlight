use crate::{
    congestion::GameWindowFactory,
    identity::{provider, CheckServer, Fingerprint, Identity, Trust, ALPN, SERVER_NAME},
    server::RefuseReason,
    voice::{Heard, Over, Spoken},
    wire::*,
    NetError,
};
use quinn::{crypto::rustls::QuicClientConfig, Connection, ConnectionError, Endpoint, TransportConfig};
use std::{
    collections::VecDeque,
    net::SocketAddr,
    sync::{Arc, Mutex, MutexGuard},
    thread::JoinHandle,
    time::{Duration, Instant},
};
use tl_core::{
    msg::{Action, InputFrame, Request, Snapshot, ToClient},
    AccountId, Tick,
};
use tokio::{
    sync::{mpsc, watch, Notify},
    time::timeout,
};

#[derive(Clone)]
pub struct ConnectOptions {
    /// `host:port`.
    pub address: String,
    pub name: String,
    pub identity: Identity,
    pub trust: Trust,
    /// Give up a first connection after this long.
    pub first_try: Duration,
    /// Once connected, keep trying to get back for this long.
    pub keep_trying: Duration,
}

impl ConnectOptions {
    pub fn new(address: impl Into<String>, name: impl Into<String>, identity: Identity) -> Self {
        Self {
            address: address.into(),
            name: name.into(),
            identity,
            trust: Trust::FirstVisit,
            first_try: Duration::from_secs(10),
            keep_trying: Duration::from_secs(120),
        }
    }
}

#[derive(Clone, Debug, PartialEq)]
pub enum ClientEvent {
    /// In, or back in. Forget every entity: `Welcome` and a full set of `Spawn`s follow.
    /// Start a new [`crate::InputClock`] from `tick` and `rtt`.
    Connected { account: AccountId, server: Fingerprint, tick: Tick, rtt: Duration, resumed: bool },
    Message(ToClient),
    /// Several can share a tick, each with some of the entities. One that is missing has not
    /// gone away: `Despawn` says that. Ids not spawned yet, or gone, can appear: ignore them.
    Snapshot {
        snap: Snapshot,
        /// Exact state for [`crate::Predictor::correct`], as the server's simulation packed it.
        own: Option<Vec<u8>>,
        /// For [`crate::InputClock::feedback`].
        margin: i32,
    },
    /// The connection dropped and is being retried. Requests made meanwhile are kept.
    Lost,
    /// It is over. Nothing follows.
    Ended(EndReason),
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum EndReason {
    /// We called `close`.
    Left,
    Unreachable,
    /// The server's identity is not the one we trust. Someone may be pretending to be it.
    WrongServer,
    Refused(RefuseReason),
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct LinkStats {
    pub rtt: Duration,
    pub sent_packets: u64,
    pub lost_packets: u64,
}

/// One player's connection. It runs on its own thread; every call here returns at once.
/// Dropping it leaves the server politely.
pub struct Client {
    shared: Arc<Shared>,
    messages: mpsc::UnboundedReceiver<ClientEvent>,
    snapshots: mpsc::Receiver<ClientEvent>,
    voices: mpsc::Receiver<Heard>,
    stop: watch::Sender<bool>,
    thread: Option<JoinHandle<()>>,
    inputs: VecDeque<InputFrame>,
    /// When the last of them went out.
    sent: Option<Instant>,
}

#[derive(Default)]
struct Shared {
    link: Mutex<Option<Connection>>,
    outbox: Mutex<Outbox>,
    asked: Notify,
}

#[derive(Default)]
struct Outbox {
    last_seq: u32,
    /// Asked for and not answered. Sent again after a reconnect.
    pending: VecDeque<Request>,
}

fn lock<T>(m: &Mutex<T>) -> MutexGuard<'_, T> {
    m.lock().unwrap_or_else(|e| e.into_inner())
}

/// More unanswered requests than this and new ones are refused at once.
const MAX_PENDING: usize = 64;

/// Without any input for this long, the client shows that it is still there.
const KNOCK: Duration = Duration::from_millis(100);

/// Shared by both ends. A silent connection counts as lost after six seconds.
pub(crate) fn transport() -> TransportConfig {
    let mut t = TransportConfig::default();
    t.max_idle_timeout(Some(Duration::from_secs(6).try_into().unwrap()))
        .keep_alive_interval(Some(Duration::from_secs(1)))
        .max_concurrent_bidi_streams(0u32.into())
        .max_concurrent_uni_streams(0u32.into())
        .datagram_receive_buffer_size(Some(256 * 1024))
        // Small, so a stalled link drops old snapshots instead of queueing them.
        .datagram_send_buffer_size(64 * 1024);
    t
}

impl Client {
    /// Returns at once; watch [`Client::poll`] for `Connected` or `Ended`.
    pub fn connect(options: ConnectOptions) -> Result<Self, NetError> {
        let provider = provider();
        let mut tls = rustls::ClientConfig::builder_with_provider(provider.clone())
            .with_protocol_versions(&[&rustls::version::TLS13])
            .map_err(|e| NetError::Setup(e.to_string()))?
            .dangerous()
            .with_custom_certificate_verifier(Arc::new(CheckServer { trust: options.trust.clone(), provider }))
            .with_client_auth_cert(options.identity.chain(), options.identity.private_key())
            .map_err(|e| NetError::Identity(e.to_string()))?;
        tls.alpn_protocols = vec![ALPN.to_vec()];
        let crypto = QuicClientConfig::try_from(tls).map_err(|e| NetError::Setup(e.to_string()))?;
        let mut config = quinn::ClientConfig::new(Arc::new(crypto));
        let mut transport = transport();
        transport.congestion_controller_factory(Arc::new(GameWindowFactory));
        config.transport_config(Arc::new(transport));

        let runtime = tokio::runtime::Builder::new_current_thread().enable_all().build()?;
        let shared = Arc::new(Shared::default());
        let (msg_tx, messages) = mpsc::unbounded_channel();
        // If the game stops polling, say while loading, new snapshots are dropped here.
        let (snap_tx, snapshots) = mpsc::channel(256);
        let (voice_tx, voices) = mpsc::channel(256);
        let (stop, stopped) = watch::channel(false);
        let worker = Worker { options, config, session: rand::random(), shared: shared.clone(), messages: msg_tx, snapshots: snap_tx, voices: voice_tx, stopped };
        let thread = std::thread::Builder::new().name("tl-net".into()).spawn(move || runtime.block_on(worker.run()))?;
        Ok(Self { shared, messages, snapshots, voices, stop, thread: Some(thread), inputs: VecDeque::new(), sent: None })
    }

    /// Next thing that happened, or `None` if nothing is waiting. Call until `None`.
    pub fn poll(&mut self) -> Option<ClientEvent> {
        self.knock();
        self.messages.try_recv().or_else(|_| self.snapshots.try_recv()).ok()
    }

    /// Call once for every tick [`crate::InputClock::advance`] returns.
    pub fn send_input(&mut self, input: InputFrame) {
        if self.inputs.back().is_some_and(|last| last.tick >= input.tick) {
            self.inputs.clear(); // a new clock after a reconnect
        }
        if self.inputs.len() == INPUTS_PER_PACKET {
            self.inputs.pop_front();
        }
        self.inputs.push_back(input);
        self.sent = Some(Instant::now());
        if let Some(link) = &*lock(&self.shared.link) {
            let _ = link.send_datagram(encode(&Vec::from_iter(self.inputs.iter().cloned())).into());
        }
    }

    /// While [`crate::InputClock`] waits for a silent server, no inputs go out. A server that was started again
    /// says that it knows nothing of us only when it hears from us, so something has to.
    fn knock(&mut self) {
        if self.sent.is_some_and(|t| t.elapsed() > KNOCK) {
            self.sent = Some(Instant::now());
            if let Some(link) = &*lock(&self.shared.link) {
                let _ = link.send_datagram(encode(&Vec::<InputFrame>::new()).into());
            }
        }
    }

    /// Sends a frame of speech from [`crate::voice::Microphone`] to whoever is near.
    pub fn say_aloud(&self, spoken: &Spoken) {
        self.say_over(spoken, Over::NEAR);
    }

    /// The same by radio. The server decides who that reaches, if anyone.
    pub fn say_over(&self, spoken: &Spoken, over: Over) {
        if let Some(link) = &*lock(&self.shared.link) {
            let _ = link.send_datagram(voice_up(over, spoken.seq, &spoken.frame).into());
        }
    }

    /// Next frame of speech from someone else, for [`crate::voice::Voices::hear`]. Call until `None`.
    pub fn poll_voice(&mut self) -> Option<Heard> {
        self.voices.try_recv().ok()
    }

    /// Asks the server to do something. The answer is a `Reply` with the returned number, and
    /// it comes exactly once, even across a dropped connection. `None` if 64 are unanswered.
    pub fn request(&self, action: Action) -> Option<u32> {
        let mut out = lock(&self.shared.outbox);
        if out.pending.len() >= MAX_PENDING {
            return None;
        }
        out.last_seq += 1;
        let seq = out.last_seq;
        out.pending.push_back(Request { seq, action });
        self.shared.asked.notify_one();
        Some(seq)
    }

    /// `None` while not connected.
    pub fn stats(&self) -> Option<LinkStats> {
        let link = lock(&self.shared.link);
        let path = link.as_ref()?.stats().path;
        Some(LinkStats { rtt: path.rtt, sent_packets: path.sent_packets, lost_packets: path.lost_packets })
    }

    /// Leaves, waiting up to half a second for the server to hear it.
    pub fn close(self) {}
}

impl Drop for Client {
    fn drop(&mut self) {
        let _ = self.stop.send(true);
        if let Some(t) = self.thread.take() {
            let _ = t.join();
        }
    }
}

struct Worker {
    options: ConnectOptions,
    config: quinn::ClientConfig,
    session: u128,
    shared: Arc<Shared>,
    messages: mpsc::UnboundedSender<ClientEvent>,
    snapshots: mpsc::Sender<ClientEvent>,
    voices: mpsc::Sender<Heard>,
    stopped: watch::Receiver<bool>,
}

impl Worker {
    async fn run(self) {
        let mut stopped = self.stopped.clone();
        let mut endpoints = Vec::new();
        let reason = tokio::select! {
            r = self.keep_connected(&mut endpoints) => r,
            _ = stopped.wait_for(|s| *s) => EndReason::Left,
        };
        *lock(&self.shared.link) = None;
        let _ = self.messages.send(ClientEvent::Ended(reason));
        for e in endpoints {
            e.close(0u32.into(), b"");
            let _ = timeout(Duration::from_millis(500), e.wait_idle()).await;
        }
    }

    async fn keep_connected(&self, endpoints: &mut Vec<Endpoint>) -> EndReason {
        let mut give_up = Instant::now() + self.options.first_try;
        let mut wait = Duration::from_millis(250);
        loop {
            let (was_in, ended) = self.one_connection(endpoints).await;
            *lock(&self.shared.link) = None;
            if was_in {
                let _ = self.messages.send(ClientEvent::Lost);
                give_up = Instant::now() + self.options.keep_trying;
                wait = Duration::from_millis(250);
            }
            match ended {
                Some(EndReason::Refused(RefuseReason::Restarting | RefuseReason::TooSlow)) | None => {}
                Some(final_answer) => return final_answer,
            }
            if Instant::now() + wait > give_up {
                return EndReason::Unreachable;
            }
            tokio::time::sleep(wait).await;
            wait = (wait * 2).min(Duration::from_secs(4));
        }
    }

    /// Whether the server let us in, and why it ended if that is final.
    async fn one_connection(&self, endpoints: &mut Vec<Endpoint>) -> (bool, Option<EndReason>) {
        // Look the name up every time: the address may have changed.
        let Some(addr) = tokio::net::lookup_host(&self.options.address).await.ok().and_then(|mut a| a.next()) else {
            return (false, None);
        };
        if endpoints.first().is_none_or(|e| e.local_addr().map_or(true, |l| l.is_ipv4() != addr.is_ipv4())) {
            let any: SocketAddr = if addr.is_ipv4() { "0.0.0.0:0" } else { "[::]:0" }.parse().unwrap();
            let Ok(e) = Endpoint::client(any) else { return (false, None) };
            endpoints.insert(0, e);
        }
        let Ok(connecting) = endpoints[0].connect_with(self.config.clone(), addr, SERVER_NAME) else { return (false, None) };
        // A handshake waits longer and longer between its own retries, so after an outage a fresh
        // one gets through sooner.
        let link = match timeout(Duration::from_secs(3), connecting).await {
            Ok(Ok(link)) => link,
            Ok(Err(e)) => return (false, why(&e)),
            Err(_) => return (false, None),
        };
        let was_in = self.play(&link).await.is_some();
        // The stream can fail a moment before the reason arrives.
        let ended = match timeout(Duration::from_millis(200), link.closed()).await {
            Ok(e) => why(&e),
            Err(_) => None,
        };
        link.close(0u32.into(), b"");
        (was_in, ended)
    }

    /// `Some` once the server has accepted us.
    async fn play(&self, link: &Connection) -> Option<()> {
        let (mut tx, mut rx) = link.open_bi().await.ok()?;
        let first_seq = {
            let out = lock(&self.shared.outbox);
            out.pending.front().map_or(out.last_seq + 1, |r| r.seq)
        };
        let mut hello = greeting().to_vec();
        hello.extend(framed(&Hello { name: self.options.name.clone(), session: self.session, first_seq }));
        tx.write_all(&hello).await.ok()?;
        let FromServer::Accepted { tick, resumed } = read_framed(&mut rx, MAX_FROM_SERVER).await? else { return None };

        let server = link.peer_identity()?.downcast::<Vec<rustls::pki_types::CertificateDer<'static>>>().ok()?;
        let server = Fingerprint::of(server.first()?);
        *lock(&self.shared.link) = Some(link.clone());
        let account = self.options.identity.account();
        let _ = self.messages.send(ClientEvent::Connected { account, server, tick, rtt: link.rtt(), resumed });

        let requests = async {
            let mut sent = 0;
            loop {
                let next: Vec<u8> = {
                    let out = lock(&self.shared.outbox);
                    let new = out.pending.iter().filter(|r| r.seq > sent);
                    let bytes = new.flat_map(framed).collect();
                    sent = out.last_seq;
                    bytes
                };
                if tx.write_all(&next).await.is_err() {
                    return;
                }
                self.shared.asked.notified().await;
            }
        };
        let messages = async {
            while let Some(msg) = read_framed::<FromServer>(&mut rx, MAX_FROM_SERVER).await {
                let event = match msg {
                    FromServer::Accepted { .. } => return,
                    FromServer::Own { tick, acked_input, state } => {
                        let snap = Snapshot { tick, acked_input, entities: vec![], own_ship: None, own_person: None };
                        // The margin travels in the datagrams of the same tick.
                        let _ = self.snapshots.try_send(ClientEvent::Snapshot { snap, own: Some(state), margin: 2 });
                        continue;
                    }
                    FromServer::Msg(ToClient::Reply { seq, result }) => {
                        let mut out = lock(&self.shared.outbox);
                        let Some(at) = out.pending.iter().position(|r| r.seq == seq) else { continue };
                        out.pending.remove(at);
                        ClientEvent::Message(ToClient::Reply { seq, result })
                    }
                    FromServer::Msg(msg) => ClientEvent::Message(msg),
                };
                if self.messages.send(event).is_err() {
                    return;
                }
            }
        };
        let snapshots = async {
            while let Ok(bytes) = link.read_datagram().await {
                if let Some(heard) = read_voice_down(&bytes) {
                    let _ = self.voices.try_send(heard);
                } else if let Some(p) = decode::<SnapPacket>(&bytes) {
                    let (snap, own, margin) = p.unpack();
                    let _ = self.snapshots.try_send(ClientEvent::Snapshot { snap, own, margin });
                }
            }
        };
        tokio::select! {
            _ = requests => {}
            _ = messages => {}
            _ = snapshots => {}
        }
        Some(())
    }
}

/// The final reason, or `None` if it is worth trying again.
fn why(e: &ConnectionError) -> Option<EndReason> {
    match e {
        ConnectionError::ApplicationClosed(c) => RefuseReason::from_code(c.error_code).map(EndReason::Refused),
        // The only reason our own side ends a handshake is a certificate we do not trust.
        ConnectionError::TransportError(t) if (0x100..0x200).contains(&u64::from(t.code)) => Some(EndReason::WrongServer),
        _ => None,
    }
}

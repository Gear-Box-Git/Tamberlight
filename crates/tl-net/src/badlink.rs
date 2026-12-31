//! A bad internet connection on demand: a UDP relay between clients and a server that delays,
//! drops, repeats and reorders. Point the client at [`BadLink::addr`].

use std::{
    cmp::Reverse,
    collections::{BinaryHeap, HashMap},
    io,
    net::SocketAddr,
    sync::{
        atomic::{AtomicU64, Ordering},
        Arc, Mutex,
    },
    time::{Duration, Instant},
};
use tokio::{net::UdpSocket, sync::mpsc};

/// Applied separately in each direction, so the added round trip is twice `delay`.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Quality {
    pub delay: Duration,
    /// Up to this much more, at random per packet, which also reorders them.
    pub jitter: Duration,
    /// Chances from 0 to 1.
    pub loss: f64,
    pub repeat: f64,
    /// Nothing gets through at all.
    pub cut: bool,
}

impl Quality {
    /// `ping` is the round trip in milliseconds, `loss` in percent.
    pub fn new(ping: u64, jitter: u64, loss: f64) -> Self {
        Self { delay: Duration::from_millis(ping / 2), jitter: Duration::from_millis(jitter), loss: loss / 100.0, repeat: 0.01, cut: false }
    }
}

pub struct BadLink {
    addr: SocketAddr,
    quality: Arc<Mutex<Quality>>,
    passed: Arc<AtomicU64>,
    dropped: Arc<AtomicU64>,
    _runtime: tokio::runtime::Runtime,
}

impl BadLink {
    pub fn start(server: SocketAddr, quality: Quality) -> io::Result<Self> {
        let runtime = tokio::runtime::Builder::new_multi_thread().worker_threads(1).thread_name("badlink").enable_all().build()?;
        let local: SocketAddr = if server.is_ipv4() { "127.0.0.1:0" } else { "[::1]:0" }.parse().unwrap();
        let front = Arc::new(runtime.block_on(UdpSocket::bind(local))?);
        let link = Self {
            addr: front.local_addr()?,
            quality: Arc::new(Mutex::new(quality)),
            passed: Default::default(),
            dropped: Default::default(),
            _runtime: runtime,
        };
        let pipe = Pipe { quality: link.quality.clone(), passed: link.passed.clone(), dropped: link.dropped.clone() };
        link._runtime.spawn(relay(front, local, server, pipe));
        Ok(link)
    }
    pub fn addr(&self) -> SocketAddr {
        self.addr
    }
    pub fn set(&self, quality: Quality) {
        *self.quality.lock().unwrap() = quality;
    }
    /// Packets passed and dropped so far.
    pub fn counts(&self) -> (u64, u64) {
        (self.passed.load(Ordering::Relaxed), self.dropped.load(Ordering::Relaxed))
    }
}

#[derive(Clone)]
struct Pipe {
    quality: Arc<Mutex<Quality>>,
    passed: Arc<AtomicU64>,
    dropped: Arc<AtomicU64>,
}

type Late = mpsc::UnboundedSender<(Instant, Vec<u8>)>;

impl Pipe {
    fn send(&self, to: &Late, packet: &[u8]) {
        let q = *self.quality.lock().unwrap();
        if q.cut || rand::random::<f64>() < q.loss {
            self.dropped.fetch_add(1, Ordering::Relaxed);
            return;
        }
        self.passed.fetch_add(1, Ordering::Relaxed);
        let copies = if rand::random::<f64>() < q.repeat { 2 } else { 1 };
        for _ in 0..copies {
            let _ = to.send((Instant::now() + q.delay + q.jitter.mul_f64(rand::random()), packet.to_vec()));
        }
    }
}

/// Sends each packet when its time comes.
fn courier(socket: Arc<UdpSocket>, to: SocketAddr) -> Late {
    let (tx, mut rx) = mpsc::unbounded_channel::<(Instant, Vec<u8>)>();
    tokio::spawn(async move {
        let mut queue = BinaryHeap::new();
        loop {
            let due = queue.peek().map(|Reverse((at, _)): &Reverse<(Instant, Vec<u8>)>| *at);
            tokio::select! {
                new = rx.recv() => match new {
                    Some(p) => queue.push(Reverse(p)),
                    None => return,
                },
                _ = tokio::time::sleep_until(due.unwrap_or_else(Instant::now).into()), if due.is_some() => {
                    let Reverse((_, packet)) = queue.pop().unwrap();
                    let _ = socket.send_to(&packet, to).await;
                }
            }
        }
    });
    tx
}

async fn relay(front: Arc<UdpSocket>, local: SocketAddr, server: SocketAddr, pipe: Pipe) {
    let mut clients: HashMap<SocketAddr, Late> = HashMap::new();
    let mut buf = vec![0; 65536];
    loop {
        // Windows reports a closed peer as a receive error; carry on.
        let Ok((n, from)) = front.recv_from(&mut buf).await else { continue };
        if let std::collections::hash_map::Entry::Vacant(slot) = clients.entry(from) {
            let Ok(back) = UdpSocket::bind(local).await else { continue };
            let back = Arc::new(back);
            slot.insert(courier(back.clone(), server));
            let to_client = courier(front.clone(), from);
            let pipe = pipe.clone();
            tokio::spawn(async move {
                let mut buf = vec![0; 65536];
                loop {
                    if let Ok((n, _)) = back.recv_from(&mut buf).await {
                        pipe.send(&to_client, &buf[..n]);
                    }
                }
            });
        }
        pipe.send(&clients[&from], &buf[..n]);
    }
}

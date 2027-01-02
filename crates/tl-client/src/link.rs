//! Where the client gets its world from: a server elsewhere, or one it starts itself.

use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc::{channel, Receiver, TryRecvError};
use std::time::{Duration, Instant};
use tl_core::msg::{Action, InputFrame, Snapshot, ToClient};
use tl_core::Tick;
use tl_net::voice::{Heard, Over, Spoken};
use tl_net::{Client, ClientEvent, ConnectOptions, EndReason, Fingerprint, Identity, KnownServers, RefuseReason, Trust, DEFAULT_PORT};

pub enum Incoming {
    /// In, or back in after a drop. Everything known so far is out of date.
    Connected { tick: Tick, rtt: f64 },
    Message(ToClient),
    Snapshot { snap: Snapshot, own: Option<Vec<u8>>, margin: i32 },
    /// The connection dropped and is being retried.
    Lost,
    /// The link is finished. The text is for the player.
    Closed(String),
}

pub trait Link {
    /// Call until it returns `None`.
    fn poll(&mut self) -> Option<Incoming>;
    fn send_input(&mut self, input: InputFrame);
    /// The number the reply will carry, or `None` if too many are waiting.
    fn request(&mut self, action: Action) -> Option<u32>;
    fn say_aloud(&mut self, spoken: &Spoken, over: Over);
    /// Speech from someone else. Call until it returns `None`.
    fn poll_voice(&mut self) -> Option<Heard>;
    /// Round trip in seconds.
    fn ping(&self) -> f64 {
        0.0
    }
    /// The port others can join at, when this computer runs a world open to them.
    fn open_port(&self) -> Option<u16> {
        None
    }
}

/// A real server.
pub struct Net {
    client: Client,
    address: String,
    known: KnownServers,
}

impl Net {
    /// `folder` keeps the player's identity and the servers they have been to.
    pub fn connect(address: &str, name: &str, folder: &Path, trust: Option<Trust>) -> Result<Self, String> {
        let address = with_port(address);
        let say = |e: tl_net::NetError| e.to_string();
        let identity = Identity::load_or_create(&folder.join("identity.txt")).map_err(say)?;
        let known = KnownServers::load(&folder.join("servers.txt")).map_err(|e| e.to_string())?;
        let mut options = ConnectOptions::new(address.clone(), name, identity);
        options.trust = trust.unwrap_or_else(|| known.trust(&address));
        Ok(Self { client: Client::connect(options).map_err(say)?, address, known })
    }
}

fn with_port(address: &str) -> String {
    let a = address.trim();
    let has_port = a.rsplit_once(':').is_some_and(|(host, port)| port.parse::<u16>().is_ok() && (!host.contains(':') || host.ends_with(']')));
    if has_port {
        a.into()
    } else if a.contains(':') && !a.starts_with('[') {
        format!("[{a}]:{DEFAULT_PORT}")
    } else {
        format!("{a}:{DEFAULT_PORT}")
    }
}

fn words(reason: EndReason) -> String {
    match reason {
        EndReason::Left => String::new(),
        EndReason::Unreachable => format!("The server did not answer. Check the address, and that the server is running. Its firewall and router must let UDP port {DEFAULT_PORT} through, or the port it uses instead."),
        EndReason::WrongServer => "This address now belongs to a different server than last time. It may be an impostor.".into(),
        EndReason::Refused(RefuseReason::WrongVersion) => "That server runs a different version of Tamberlight. You both need the same download.".into(),
        EndReason::Refused(RefuseReason::Full) => "The server is full.".into(),
        EndReason::Refused(RefuseReason::BadName) => "The server did not accept that name.".into(),
        EndReason::Refused(RefuseReason::SignedInElsewhere) => "You joined from another place.".into(),
        EndReason::Refused(r) => format!("The server refused the connection ({r:?})."),
    }
}

impl Link for Net {
    fn poll(&mut self) -> Option<Incoming> {
        Some(match self.client.poll()? {
            ClientEvent::Connected { server, tick, rtt, .. } => {
                if let Err(e) = self.known.remember(&self.address, server) {
                    eprintln!("could not save the server list: {e}");
                }
                Incoming::Connected { tick, rtt: rtt.as_secs_f64() }
            }
            ClientEvent::Message(m) => Incoming::Message(m),
            ClientEvent::Snapshot { snap, own, margin } => Incoming::Snapshot { snap, own, margin },
            ClientEvent::Lost => Incoming::Lost,
            ClientEvent::Ended(r) => Incoming::Closed(words(r)),
        })
    }
    fn send_input(&mut self, input: InputFrame) {
        self.client.send_input(input);
    }
    fn request(&mut self, action: Action) -> Option<u32> {
        self.client.request(action)
    }
    fn say_aloud(&mut self, spoken: &Spoken, over: Over) {
        self.client.say_over(spoken, over);
    }
    fn poll_voice(&mut self) -> Option<Heard> {
        self.client.poll_voice()
    }
    fn ping(&self) -> f64 {
        self.client.stats().map_or(0.0, |s| s.rtt.as_secs_f64())
    }
}

#[derive(Clone, Default)]
pub struct HostedOptions {
    /// The single-player world, which never opens as an online one.
    pub solo: bool,
    /// The world for trying things, which only opens as that.
    pub test: bool,
    /// Other computers can join, at the usual port.
    pub open: bool,
    /// Names of unfinished features to switch on.
    pub previews: Vec<String>,
    /// New players start in the pilot's seat.
    pub seated: bool,
    /// They wake in the flat beside a Tern of their own, as in the test world, with no job to choose.
    pub at_home: bool,
}

/// A server program run by this game, for playing alone or letting friends join.
pub struct Hosted {
    /// Closing its standard input tells it to save and stop.
    child: Child,
    said: Receiver<String>,
    net: Option<Net>,
    name: String,
    folder: PathBuf,
    open: bool,
    port: Option<u16>,
}

impl Hosted {
    /// `folder` keeps the world and who the player is in it.
    pub fn start(program: &Path, data: &Path, folder: &Path, name: &str, options: HostedOptions) -> Result<Self, String> {
        let program = program.join(format!("tamberlight-server{}", std::env::consts::EXE_SUFFIX));
        let mut command = Command::new(&program);
        let open = options.open && !options.solo && !options.test;
        let (port, bind) = if open { (DEFAULT_PORT, "0.0.0.0") } else { (0, "127.0.0.1") };
        command.args(["--port", &port.to_string(), "--bind", bind, "--with-parent", "--save"]).arg(folder.join("world")).arg("--data").arg(data);
        command.args(["--start", if options.seated { "seat" } else if options.at_home || options.test { "flat" } else { "hall" }]);
        if options.solo {
            command.arg("--solo");
        }
        if options.test {
            command.arg("--test");
        }
        for name in &options.previews {
            command.args(["--preview", name]);
        }
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            const CREATE_NO_WINDOW: u32 = 0x0800_0000;
            command.creation_flags(CREATE_NO_WINDOW);
        }
        let mut child = command
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .map_err(|e| format!("The world server would not start ({}: {e}).", program.display()))?;
        let out = child.stdout.take().ok_or("The world server gave no output.")?;
        let (tell, said) = channel();
        std::thread::spawn(move || {
            for line in BufReader::new(out).lines().map_while(Result::ok) {
                if tell.send(line).is_err() {
                    break;
                }
            }
        });
        Ok(Self { child, said, net: None, name: name.into(), folder: folder.into(), open, port: None })
    }

    /// Joins once the server says where it is listening.
    fn wait(&mut self) -> Option<Incoming> {
        let line = match self.said.try_recv() {
            Ok(line) => line,
            Err(TryRecvError::Empty) => return None,
            Err(TryRecvError::Disconnected) if self.open => {
                return Some(Incoming::Closed(format!("The world server stopped before it was ready. Another server on this computer may be using port {DEFAULT_PORT}.")))
            }
            Err(TryRecvError::Disconnected) => return Some(Incoming::Closed("The world server stopped before it was ready.".into())),
        };
        let (port, identity) = listening(&line)?;
        self.port = Some(port);
        match Net::connect(&format!("127.0.0.1:{port}"), &self.name, &self.folder, Some(Trust::Only(identity))) {
            Ok(net) => {
                self.net = Some(net);
                None
            }
            Err(why) => Some(Incoming::Closed(why)),
        }
    }
}

fn listening(line: &str) -> Option<(u16, Fingerprint)> {
    let mut words = line.strip_prefix("LISTENING ")?.split(' ');
    let port = words.next()?.strip_prefix("port=")?.parse().ok()?;
    Some((port, Fingerprint::parse(words.next()?.strip_prefix("identity=")?)?))
}

impl Link for Hosted {
    fn poll(&mut self) -> Option<Incoming> {
        match &mut self.net {
            Some(net) => net.poll(),
            None => self.wait(),
        }
    }
    fn send_input(&mut self, input: InputFrame) {
        if let Some(net) = &mut self.net {
            net.send_input(input);
        }
    }
    fn request(&mut self, action: Action) -> Option<u32> {
        self.net.as_mut()?.request(action)
    }
    fn say_aloud(&mut self, spoken: &Spoken, over: Over) {
        if let Some(net) = &mut self.net {
            net.say_aloud(spoken, over);
        }
    }
    fn poll_voice(&mut self) -> Option<Heard> {
        self.net.as_mut()?.poll_voice()
    }
    fn ping(&self) -> f64 {
        self.net.as_ref().map_or(0.0, |n| n.ping())
    }
    fn open_port(&self) -> Option<u16> {
        self.port.filter(|_| self.open)
    }
}

impl Drop for Hosted {
    fn drop(&mut self) {
        // Leave first, so the server saves this player where they are.
        self.net = None;
        drop(self.child.stdin.take());
        // A slow disk may take a while over what was done last.
        let give_up = Instant::now() + Duration::from_secs(30);
        while Instant::now() < give_up {
            if !matches!(self.child.try_wait(), Ok(None)) {
                return;
            }
            std::thread::sleep(Duration::from_millis(10));
        }
        // Its save is safe against being killed.
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[cfg(test)]
mod tests {
    use super::{listening, with_port};

    #[test]
    fn reads_what_the_server_says() {
        let id = "ab".repeat(32);
        let (port, who) = listening(&format!("LISTENING port=4100 identity={id}")).unwrap();
        assert_eq!((port, who.to_string()), (4100, id));
        assert!(listening("STOPPED").is_none());
    }

    #[test]
    fn addresses_get_the_usual_port() {
        assert_eq!(with_port("example.org"), "example.org:28250");
        assert_eq!(with_port(" 10.0.0.2:99 "), "10.0.0.2:99");
        assert_eq!(with_port("::1"), "[::1]:28250");
        assert_eq!(with_port("[::1]:7"), "[::1]:7");
        assert_eq!(with_port("[::1]"), "[::1]:28250");
    }
}

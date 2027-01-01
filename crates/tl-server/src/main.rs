use std::{
    collections::BTreeSet,
    net::{IpAddr, Ipv4Addr},
    path::PathBuf,
    process::ExitCode,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
};
use tl_server::{
    game::{Start, HISTORY_DAYS},
    host::{Host, HostOptions},
    preview::Preview,
    save::Kind,
};

const HELP: &str = "\
Tamberlight server

  --save FOLDER   where the world is kept (default: tamberlight-world)
  --port N        UDP port (default 28250; 0 picks a free one)
  --bind ADDRESS  network address to listen on (default 0.0.0.0, meaning all)
  --players N     most players at once (default 4)
  --shards N      copies of the star system to run, each for that many players (default 1).
                  Copies made earlier are always run, because people's ships are in them
<<<<<<< HEAD
  --start WHERE   where new players begin: hall (default), Corrin's arrivals hall, where they choose a
                  first job and get the small ship that goes with it. To try things out they can
                  have a Tern at once: flat, seat, the pilot's, or vantry:EAST,SOUTH, metres from the
                  middle of that town
=======
  --history-days N  days that every trade is kept in detail (default 30). Older ones become daily
                  totals for each player, which keeps the save small. 0 keeps everything
  --start WHERE   where new players begin: flat (default), seat, the pilot's, or vantry:EAST,SOUTH,
                  metres from the middle of that town, to try things there
>>>>>>> origin/main
  --preview NAME  switch on an unfinished feature; may be given more than once
  --data FOLDER   the game's data folder (default: beside this program)
  --solo          a single-player world: one player, on this computer only. Such a save and an
                  online one can never be opened as the other
  --test          a world for trying things: one player, or as many as --players says, on this
                  computer only, who can go anywhere and have anything. Everything unfinished is on. Its save is never opened otherwise
  --with-parent   stop when standard input closes, for a game that started this server
";

struct Args {
    host: HostOptions,
    with_parent: bool,
}

fn parse(mut args: impl Iterator<Item = String>) -> Result<Option<Args>, String> {
    let (mut port, mut bind) = (tl_net::DEFAULT_PORT, IpAddr::V4(Ipv4Addr::UNSPECIFIED));
<<<<<<< HEAD
    let (mut folder, mut data, mut players, mut with_parent) = (PathBuf::from("tamberlight-world"), None, 4, false);
    let (mut start, mut previews) = (Start::Hall, BTreeSet::new());
=======
    let (mut folder, mut data, mut players, mut with_parent) = (PathBuf::from("tamberlight-world"), None, None, false);
    let (mut start, mut previews) = (Start::default(), BTreeSet::new());
>>>>>>> origin/main
    let mut kind = Kind::default();
    let mut shards = 1;
    let mut history_days = Some(HISTORY_DAYS);
    while let Some(flag) = args.next() {
        let mut value = || args.next().ok_or(format!("{flag} needs a value"));
        let number = |v: String| v.parse::<u16>().map_err(|_| format!("{v} is not a number from 0 to 65535"));
        match flag.as_str() {
            "--save" => folder = value()?.into(),
            "--port" => port = number(value()?)?,
            "--bind" => bind = value()?.parse().map_err(|_| "--bind needs an IP address".to_string())?,
            "--players" => players = Some(usize::from(number(value()?)?).max(1)),
            "--shards" => shards = usize::from(number(value()?)?).max(1),
            "--history-days" => history_days = Some(u32::from(number(value()?)?)).filter(|n| *n > 0),
            "--start" => {
                start = match value()?.as_str() {
                    "hall" => Start::Hall,
                    "flat" => Start::Flat,
                    "seat" => Start::Seat,
                    other => {
                        let at = other.strip_prefix("vantry:").and_then(|at| at.split_once(','));
                        let at = at.and_then(|(x, z)| Some(Start::Vantry(x.parse().ok()?, z.parse().ok()?)));
                        at.ok_or(format!("--start is hall, flat, seat or vantry:EAST,SOUTH, not {other}"))?
                    }
                }
            }
            "--preview" => {
                previews.insert(Preview::from_name(&value()?)?);
            }
            "--data" => data = Some(PathBuf::from(value()?)),
            "--solo" => kind = Kind::Solo,
            "--test" => kind = Kind::Test,
            "--with-parent" => with_parent = true,
            "--help" | "-h" => return Ok(None),
            _ => return Err(format!("unknown option {flag}; try --help")),
        }
    }
    if kind != Kind::Online {
        // Whatever else was asked for, nobody on another computer gets in.
        (bind, shards) = (IpAddr::V4(Ipv4Addr::LOCALHOST), 1);
    }
    let players = match kind {
        Kind::Online => players.unwrap_or(4),
        Kind::Test => players.unwrap_or(1),
        Kind::Solo => 1,
    };
    let data = data.unwrap_or_else(|| {
        let beside = std::env::current_exe().ok().and_then(|p| Some(p.parent()?.join("data")));
        beside.filter(|p| p.is_dir()).unwrap_or_else(|| "data".into())
    });
    Ok(Some(Args { host: HostOptions { bind: (bind, port).into(), folder, data, players, shards, start, previews, kind, history_days }, with_parent }))
}

/// The address this computer has on its network. Nothing is sent to find it.
fn own_address() -> Option<IpAddr> {
    let probe = std::net::UdpSocket::bind("0.0.0.0:0").ok()?;
    probe.connect("192.0.2.1:9").ok()?;
    probe.local_addr().ok().map(|a| a.ip()).filter(|a| !a.is_loopback() && !a.is_unspecified())
}

/// For the person who started this.
fn welcome(own: Option<IpAddr>, port: u16) -> String {
    let typed = |ip: &str| if port == tl_net::DEFAULT_PORT { ip.to_string() } else { format!("{ip}:{port}") };
    let near = own.map_or(String::new(), |ip| format!("  on your home network:  {}\n", typed(&ip.to_string())));
    format!(
        "\nThe server is ready. In the game choose Multiplayer, type the address and press Join.\n\
         \x20 on this computer:      {}\n{near}\
         \x20 over the internet:     your public address, once your router sends UDP port {port} here\n\
         Press Ctrl+C to stop. The world is saved first.\n",
        typed("127.0.0.1")
    )
}

fn run(args: Args) -> Result<(), String> {
    let stop = Arc::new(AtomicBool::new(false));
    let on_signal = stop.clone();
    ctrlc::set_handler(move || on_signal.store(true, Ordering::Relaxed)).map_err(|e| e.to_string())?;
    let mut host = Host::start(args.host)?;
    if args.with_parent {
        let on_close = stop.clone();
        std::thread::spawn(move || {
            let _ = std::io::copy(&mut std::io::stdin(), &mut std::io::sink());
            on_close.store(true, Ordering::Relaxed);
        });
    }
    let port = host.net().local_addr().map_err(|e| e.to_string())?.port();
    host.tell = !args.with_parent;
    // The game reads this line to know the server is ready. Keep its form.
    println!("LISTENING port={port} identity={}", host.net().fingerprint());
    if !args.with_parent {
        println!("{}", welcome(own_address(), port));
    }
    host.run(|| stop.load(Ordering::Relaxed));
    println!("STOPPED");
    Ok(())
}

fn main() -> ExitCode {
    let result = match parse(std::env::args().skip(1)) {
        Ok(Some(args)) => run(args),
        Ok(None) => {
            print!("{HELP}");
            Ok(())
        }
        Err(e) => Err(e),
    };
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn nobody_joins_a_solo_or_test_world_from_another_computer() {
        let asked = |words: &str| {
            let h = super::parse(words.split(' ').map(String::from)).unwrap().unwrap().host;
            (h.bind.ip().is_loopback(), h.players)
        };
        assert_eq!(asked("--solo --players 3 --bind 0.0.0.0"), (true, 1));
        assert_eq!(asked("--test --bind 0.0.0.0"), (true, 1));
        assert_eq!(asked("--test --players 2 --bind 0.0.0.0"), (true, 2));
        assert_eq!(asked("--port 1"), (false, 4));
    }

    use super::*;

    #[test]
    fn the_welcome_says_what_to_type() {
        let near = welcome(Some("192.168.1.20".parse().unwrap()), tl_net::DEFAULT_PORT);
        assert!(near.contains("home network:  192.168.1.20\n"), "{near}");
        let other = welcome(Some("192.168.1.20".parse().unwrap()), 7000);
        assert!(other.contains("127.0.0.1:7000") && other.contains("192.168.1.20:7000") && other.contains("UDP port 7000"), "{other}");
        assert!(!welcome(None, 7000).contains("home network"));
    }
}

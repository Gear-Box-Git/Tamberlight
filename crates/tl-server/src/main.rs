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
    game::Start,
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
  --start WHERE   where new players begin: flat (default), seat, the pilot's, or vantry:EAST,SOUTH,
                  metres from the middle of that town, to try things there
  --preview NAME  switch on an unfinished feature; may be given more than once
  --data FOLDER   the game's data folder (default: beside this program)
  --solo          a single-player world: one player, on this computer only. Such a save and an
                  online one can never be opened as the other
  --test          a world for trying things: one player, on this computer only, who can go anywhere
                  and have anything. Everything unfinished is on. Its save is never opened otherwise
  --with-parent   stop when standard input closes, for a game that started this server
";

struct Args {
    host: HostOptions,
    with_parent: bool,
}

fn parse(mut args: impl Iterator<Item = String>) -> Result<Option<Args>, String> {
    let (mut port, mut bind) = (tl_net::DEFAULT_PORT, IpAddr::V4(Ipv4Addr::UNSPECIFIED));
    let (mut folder, mut data, mut players, mut with_parent) = (PathBuf::from("tamberlight-world"), None, 4, false);
    let (mut start, mut previews) = (Start::default(), BTreeSet::new());
    let mut kind = Kind::default();
    let mut shards = 1;
    while let Some(flag) = args.next() {
        let mut value = || args.next().ok_or(format!("{flag} needs a value"));
        let number = |v: String| v.parse::<u16>().map_err(|_| format!("{v} is not a number from 0 to 65535"));
        match flag.as_str() {
            "--save" => folder = value()?.into(),
            "--port" => port = number(value()?)?,
            "--bind" => bind = value()?.parse().map_err(|_| "--bind needs an IP address".to_string())?,
            "--players" => players = usize::from(number(value()?)?).max(1),
            "--shards" => shards = usize::from(number(value()?)?).max(1),
            "--start" => {
                start = match value()?.as_str() {
                    "flat" => Start::Flat,
                    "seat" => Start::Seat,
                    other => {
                        let at = other.strip_prefix("vantry:").and_then(|at| at.split_once(','));
                        let at = at.and_then(|(x, z)| Some(Start::Vantry(x.parse().ok()?, z.parse().ok()?)));
                        at.ok_or(format!("--start is flat, seat or vantry:EAST,SOUTH, not {other}"))?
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
        // Whatever else was asked for, nobody else gets in.
        (bind, players, shards) = (IpAddr::V4(Ipv4Addr::LOCALHOST), 1, 1);
    }
    let data = data.unwrap_or_else(|| {
        let beside = std::env::current_exe().ok().and_then(|p| Some(p.parent()?.join("data")));
        beside.filter(|p| p.is_dir()).unwrap_or_else(|| "data".into())
    });
    Ok(Some(Args { host: HostOptions { bind: (bind, port).into(), folder, data, players, shards, start, previews, kind }, with_parent }))
}

fn run(args: Args) -> Result<(), String> {
    let stop = Arc::new(AtomicBool::new(false));
    let on_signal = stop.clone();
    ctrlc::set_handler(move || on_signal.store(true, Ordering::Relaxed)).map_err(|e| e.to_string())?;
    let host = Host::start(args.host)?;
    if args.with_parent {
        let on_close = stop.clone();
        std::thread::spawn(move || {
            let _ = std::io::copy(&mut std::io::stdin(), &mut std::io::sink());
            on_close.store(true, Ordering::Relaxed);
        });
    }
    let port = host.net().local_addr().map_err(|e| e.to_string())?.port();
    // The game reads this line to know the server is ready. Keep its form.
    println!("LISTENING port={port} identity={}", host.net().fingerprint());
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

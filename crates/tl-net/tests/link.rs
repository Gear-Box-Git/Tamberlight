//! Real clients and a real server over real sockets.

use std::time::{Duration, Instant};
use tl_core::{
    msg::*,
    AccountId, EntityId, FrameId, Pose, Tick, Velocity,
};
use tl_net::{
    badlink::{BadLink, Quality},
    *,
};

fn server_with(identity: Identity, bind: &str) -> Server {
    Server::start(ServerOptions { bind: bind.parse().unwrap(), ..ServerOptions::new(identity) }).unwrap()
}

fn server() -> Server {
    server_with(Identity::generate().unwrap(), "127.0.0.1:0")
}

fn options(server: std::net::SocketAddr) -> ConnectOptions {
    ConnectOptions::new(server.to_string(), "Ada", Identity::generate().unwrap())
}

fn until<T>(what: &str, mut f: impl FnMut() -> Option<T>) -> T {
    let start = Instant::now();
    loop {
        if let Some(v) = f() {
            return v;
        }
        assert!(start.elapsed() < Duration::from_secs(20), "timed out: {what}");
        std::thread::sleep(Duration::from_millis(2));
    }
}

fn next(client: &mut Client, what: &str) -> ClientEvent {
    until(what, || client.poll())
}

fn join(server: &Server) -> AccountId {
    until("join", || match server.poll() {
        Some(ServerEvent::Join { account, conn, .. }) => {
            server.accept(account, conn, Tick(100));
            Some(account)
        }
        _ => None,
    })
}

fn ended(client: &mut Client) -> EndReason {
    until("end", || match client.poll() {
        Some(ClientEvent::Ended(r)) => Some(r),
        _ => None,
    })
}

#[test]
fn hello_messages_inputs_and_goodbye() {
    let server = server();
    let opts = options(server.local_addr().unwrap());
    let account = opts.identity.account();
    let mut client = Client::connect(opts).unwrap();
    assert_eq!(join(&server), account);
    match next(&mut client, "connected") {
        ClientEvent::Connected { account: a, server: s, tick, resumed, .. } => {
            assert_eq!((a, s, tick, resumed), (account, server.fingerprint(), Tick(100), false));
        }
        e => panic!("{e:?}"),
    }
    server.send(account, ToClient::Welcome { you: EntityId(7), tick: Tick(100), previews: vec!["outposts".into()] });
    assert_eq!(next(&mut client, "welcome"), ClientEvent::Message(ToClient::Welcome { you: EntityId(7), tick: Tick(100), previews: vec!["outposts".into()] }));

    server.finished(Tick(100));
    let control = Control::Foot(FootInput { run: true, ..Default::default() });
    client.send_input(InputFrame { tick: Tick(103), control: control.clone() });
    until("input", || {
        let mut snap = Snapshot { tick: Tick(100), acked_input: Tick(0), entities: vec![], own_ship: None, own_person: None };
        server.snapshot(account, &mut snap, Some(&[1, 2, 3]));
        match next(&mut client, "snapshot") {
            ClientEvent::Snapshot { own, margin, .. } => {
                assert_eq!(own, Some(vec![1, 2, 3]));
                (margin == 3).then_some(())
            }
            e => panic!("{e:?}"),
        }
    });
    assert_eq!(server.take_input(account, Tick(103)), control);

    client.close();
    until("leave", || matches!(server.poll(), Some(ServerEvent::Leave { account: a, on_purpose: true }) if a == account).then_some(()));
}

#[test]
fn impostor_servers_and_refusals_are_final() {
    let server = server();
    let addr = server.local_addr().unwrap();
    let wrong = Identity::generate().unwrap().fingerprint();
    let mut client = Client::connect(ConnectOptions { trust: Trust::Only(wrong), ..options(addr) }).unwrap();
    assert_eq!(ended(&mut client), EndReason::WrongServer);

    let right = server.fingerprint();
    let mut client = Client::connect(ConnectOptions { trust: Trust::Only(right), ..options(addr) }).unwrap();
    let account = until("join", || match server.poll() {
        Some(ServerEvent::Join { account, .. }) => Some(account),
        _ => None,
    });
    server.refuse(account, RefuseReason::Full);
    assert_eq!(ended(&mut client), EndReason::Refused(RefuseReason::Full));

    let mut client = Client::connect(ConnectOptions { name: " \n ".into(), ..options(addr) }).unwrap();
    assert_eq!(ended(&mut client), EndReason::Refused(RefuseReason::BadName));

    let nobody = std::net::UdpSocket::bind("127.0.0.1:0").unwrap();
    let mut client = Client::connect(ConnectOptions { first_try: Duration::from_millis(300), ..options(nobody.local_addr().unwrap()) }).unwrap();
    assert_eq!(ended(&mut client), EndReason::Unreachable);
}

#[test]
fn a_second_sign_in_replaces_the_first() {
    let server = server();
    let opts = options(server.local_addr().unwrap());
    let mut first = Client::connect(opts.clone()).unwrap();
    let account = join(&server);
    let _second = Client::connect(opts).unwrap();
    until("leave comes before join", || match server.poll() {
        Some(ServerEvent::Leave { account: a, .. }) if a == account => Some(()),
        Some(e) => panic!("{e:?}"),
        None => None,
    });
    assert_eq!(join(&server), account);
    assert_eq!(ended(&mut first), EndReason::Refused(RefuseReason::SignedInElsewhere));
}

/// Asks for 200 things over a link that is cut again and again, with the server restarting
/// half way. Every one must be answered once, in order, and none may reach the game twice
/// between restarts. Across the restart a repeat must carry the same transaction id.
#[test]
fn every_request_is_answered_once_whatever_the_link_does() {
    let identity = Identity::generate().unwrap();
    let mut server = server_with(identity.clone(), "127.0.0.1:0");
    let addr = server.local_addr().unwrap();
    let rough = Quality::new(40, 20, 10.0);
    let link = BadLink::start(addr, rough).unwrap();
    let mut client = Client::connect(options(link.addr())).unwrap();

    // The cuts start once the player is in: giving up on a first visit is a different promise.
    let mut start = Instant::now();
    let mut seen = std::collections::HashMap::new();
    let mut this_run = std::collections::HashSet::new();
    let (mut asked, mut answers, mut lost, mut joined, mut restarted) = (0u32, vec![], 0, 0, false);
    while answers.len() < 200 {
        assert!(start.elapsed() < Duration::from_secs(60), "{} answers, {lost} drops", answers.len());
        let ms = start.elapsed().as_millis();
        link.set(Quality { cut: joined > 0 && (1000..8000).contains(&(ms % 8500)) && ms < 17_000, ..rough });
        if asked < 200 && client.request(Action::AcceptJob { offer: asked as u64 }).is_some() {
            asked += 1;
        }
        if answers.len() > 60 && !restarted {
            restarted = true;
            server.shutdown();
            this_run.clear();
            server = server_with(identity.clone(), &addr.to_string());
        }
        while let Some(e) = server.poll() {
            match e {
                ServerEvent::Join { account, conn, .. } => server.accept(account, conn, Tick(1)),
                ServerEvent::Request { account, id, tx, action: Action::AcceptJob { offer } } => {
                    assert!(this_run.insert(offer), "request {offer} came twice");
                    assert_eq!(*seen.entry(offer).or_insert(tx), tx);
                    server.reply(account, id, Ok(()));
                }
                ServerEvent::Leave { .. } => {}
                e => panic!("{e:?}"),
            }
        }
        while let Some(e) = client.poll() {
            match e {
                ClientEvent::Message(ToClient::Reply { seq, result }) => {
                    assert_eq!(result, Ok(()));
                    answers.push(seq);
                }
                ClientEvent::Connected { .. } => {
                    if joined == 0 {
                        start = Instant::now();
                    }
                    joined += 1;
                }
                ClientEvent::Lost => lost += 1,
                ClientEvent::Ended(r) => panic!("{r:?} at {ms} ms after {joined} joins, {lost} drops, {} answers", answers.len()),
                _ => {}
            }
        }
        std::thread::sleep(Duration::from_millis(5));
    }
    assert_eq!(answers, (1..=200).collect::<Vec<_>>());
    assert!(lost >= 2, "the link was meant to drop, lost {lost}");
    let ids: std::collections::HashSet<_> = seen.values().collect();
    assert_eq!(ids.len(), 200);
}

/// Flies a point mass by prediction at 200 ms ping and 5% loss. What the player sees must
/// match the server, with almost no input arriving too late.
#[test]
fn prediction_holds_on_a_bad_connection() {
    let server = server();
    let link = BadLink::start(server.local_addr().unwrap(), Quality::new(200, 20, 5.0)).unwrap();
    let mut client = Client::connect(options(link.addr())).unwrap();
    type S = (glam::DVec3, glam::DVec3);
    fn step(s: &mut S, c: &Control) {
        if let Control::Foot(f) = c {
            s.1 += f.move_dir * tl_core::TICK_DT * 5.0;
        }
        s.0 += s.1 * tl_core::TICK_DT;
    }
    let steer = |t: Tick| Control::Foot(FootInput { move_dir: glam::DVec3::new((t.0 as f64 / 20.0).sin(), 0.0, 1.0) * 0.7, ..Default::default() });
    let pack = |s: &S| [s.0.to_array(), s.1.to_array()].concat().iter().flat_map(|v| v.to_le_bytes()).collect::<Vec<u8>>();
    let unpack = |b: &[u8]| -> S {
        let v: Vec<f64> = b.chunks(8).map(|c| f64::from_le_bytes(c.try_into().unwrap())).collect();
        (glam::DVec3::from_slice(&v), glam::DVec3::from_slice(&v[3..]))
    };

    let (mut tick, mut truth, mut account) = (Tick(1000), S::default(), None);
    let mut clock = None;
    let mut view = ViewClock::default();
    let mut remote = RemoteView::default();
    let mut me = Predictor::new(S::default());
    let (mut replays, mut checked, mut missed, mut worst_view) = (0, 0, 0, 0.0f64);
    let mut history = std::collections::HashMap::new();
    let start = Instant::now();
    let mut last = start;
    while start.elapsed() < Duration::from_secs(15) {
        while let Some(e) = server.poll() {
            if let ServerEvent::Join { account: a, conn, .. } = e {
                server.accept(a, conn, tick);
                account = Some(a);
            }
        }
        while tick.0 < 1000 + (start.elapsed().as_secs_f64() * 30.0) as u64 {
            tick.0 += 1;
            let Some(a) = account else { continue };
            step(&mut truth, &server.take_input(a, tick));
            history.insert(tick.0, truth.0);
            server.finished(tick);
            if tick.0.is_multiple_of(2) {
                let entity = EntityState {
                    id: EntityId(1),
                    pose: Pose { frame: FrameId::System, pos: truth.0, rot: glam::DQuat::IDENTITY },
                    vel: Velocity { linear: truth.1, angular: glam::DVec3::ZERO },
                    ship: None,
                    person: None,
                };
                let mut snap = Snapshot { tick, acked_input: Tick(0), entities: vec![entity], own_ship: None, own_person: None };
                server.snapshot(a, &mut snap, Some(&pack(&truth)));
            }
        }
        let settled = start.elapsed() > Duration::from_secs(5);
        while let Some(e) = client.poll() {
            match e {
                ClientEvent::Connected { tick, rtt, .. } => clock = Some(InputClock::new(tick, rtt.as_secs_f64())),
                ClientEvent::Snapshot { snap, own, margin } => {
                    clock.as_mut().unwrap().feedback(snap.tick, margin);
                    view.received(snap.tick);
                    remote.push(&snap);
                    let close = |a: &S, b: &S| (a.0 - b.0).length() < 1e-6;
                    let fix = me.correct(snap.tick, unpack(&own.unwrap()), close, step);
                    if settled {
                        checked += 1;
                        replays += (fix != Correction::None) as u32;
                        missed += (snap.acked_input < snap.tick) as u32;
                    }
                }
                _ => {}
            }
        }
        let dt = last.elapsed().as_secs_f64();
        last = Instant::now();
        if let Some(clock) = &mut clock {
            for t in clock.advance(dt) {
                let control = steer(t);
                client.send_input(InputFrame { tick: t, control: control.clone() });
                me.predict(t, control, step);
            }
        }
        if let (true, Some(at)) = (settled, view.advance(dt)) {
            let drawn = remote.sample(EntityId(1), at).unwrap().state.pose.pos;
            let (a, b) = (history[&(at as u64)], history[&(at as u64 + 1)]);
            worst_view = worst_view.max((drawn - a.lerp(b, at.fract())).length());
        }
        std::thread::sleep(Duration::from_millis(8));
    }
    println!("{checked} snapshots, {replays} corrections, {missed} late inputs, worst drawing error {worst_view:.4} m");
    assert!(checked > 100);
    assert!(replays * 20 <= checked, "{replays} corrections in {checked}");
    assert!(missed * 20 <= checked, "{missed} late in {checked}");
    assert!(worst_view < 0.1, "{worst_view}");
}

#[test]
fn speech_goes_only_to_those_who_may_hear_it() {
    let server = server();
    let addr = server.local_addr().unwrap();
    let mut clients: Vec<_> = (0..3).map(|_| Client::connect(options(addr)).unwrap()).collect();
    let mut accounts = Vec::new();
    clients.iter().for_each(|_| _ = join(&server));
    for c in &mut clients {
        let connected = until("in", || match c.poll() {
            Some(ClientEvent::Connected { account, .. }) => Some(account),
            _ => None,
        });
        accounts.push(connected);
    }
    let mut mic = voice::Microphone::new(48_000.0).unwrap();
    mic.threshold = 0.0;
    let mut say = |c: &Client| mic.push(&[0.1; voice::FRAME]).iter().for_each(|s| c.say_aloud(s));
    assert_eq!(server.speaking(), (vec![], false));
    say(&clients[0]);
    // The first of it waits until the game has said who hears it.
    until("someone new speaking", || (server.speaking() == (vec![voice::Talking { who: accounts[0], over: voice::Over::NEAR }], true)).then_some(()));
    assert!(clients[1].poll_voice().is_none());
    let near = voice::Over::NEAR;
    server.set_hearing([(accounts[0], voice::Hearing { from: EntityId(40), over: near, to: vec![(accounts[1], Channel::Nearby)] })].into());
    assert!(!server.speaking().1);
    for _ in 0..2 {
        assert_eq!(until("speech", || clients[1].poll_voice()).from, EntityId(40));
        say(&clients[0]);
    }
    until("the last of it", || clients[1].poll_voice());
    say(&clients[1]);
    std::thread::sleep(Duration::from_millis(100));
    assert!(clients.iter_mut().all(|c| c.poll_voice().is_none()));
    // On another channel nobody hears it until the game has said who does, and then only they.
    let party = voice::Over::only(Channel::Party);
    let mut by_radio = |c: &Client| mic.push(&[0.1; voice::FRAME]).iter().for_each(|s| c.say_over(s, party));
    by_radio(&clients[0]);
    until("a change of channel", || (server.speaking().0.contains(&voice::Talking { who: accounts[0], over: party }) && server.speaking().1).then_some(()));
    std::thread::sleep(Duration::from_millis(50));
    assert!(clients.iter_mut().all(|c| c.poll_voice().is_none()));
    server.set_hearing([(accounts[0], voice::Hearing { from: EntityId(40), over: party, to: vec![(accounts[2], Channel::Party)] })].into());
    let heard = until("the radio", || clients[2].poll_voice());
    assert_eq!((heard.from, heard.on), (EntityId(40), Channel::Party));
    assert!(clients[1].poll_voice().is_none());
    server.set_hearing([(accounts[0], voice::Hearing { from: EntityId(40), over: near, to: vec![(accounts[1], Channel::Nearby)] })].into());
    let mut say = |c: &Client| mic.push(&[0.1; voice::FRAME]).iter().for_each(|s| c.say_aloud(s));
    // Far too much at once is thinned out, and nobody is thrown off for it.
    for _ in 0..300 {
        say(&clients[0]);
    }
    std::thread::sleep(Duration::from_millis(300));
    let got = std::iter::from_fn(|| clients[1].poll_voice()).count();
    assert!((1..=150).contains(&got), "{got} frames of 300 got through");
    assert!(server.poll().is_none());
}

/// Passes packets on, but until `deaf` is over loses what the client says after shaking hands.
fn deaf_line(server: std::net::SocketAddr, deaf: Duration) -> std::net::SocketAddr {
    let (near, far) = [(); 2].map(|_| std::net::UdpSocket::bind("127.0.0.1:0").unwrap()).into();
    far.connect(server).unwrap();
    let addr = near.local_addr().unwrap();
    let client = std::sync::Arc::new(std::sync::Mutex::new(addr));
    let (near2, far2, client2) = (near.try_clone().unwrap(), far.try_clone().unwrap(), client.clone());
    std::thread::spawn(move || {
        let (start, mut b) = (Instant::now(), [0; 2048]);
        while let Ok((n, from)) = near.recv_from(&mut b) {
            *client.lock().unwrap() = from;
            // The packets of a handshake start with this bit, and no others.
            if b[0] & 0x80 != 0 || start.elapsed() > deaf {
                let _ = far.send(&b[..n]);
            }
        }
    });
    std::thread::spawn(move || {
        let mut b = [0; 2048];
        while let Ok(n) = far2.recv(&mut b) {
            let to = *client2.lock().unwrap();
            let _ = near2.send_to(&b[..n], to);
        }
    });
    addr
}

#[test]
fn a_greeting_that_does_not_get_through_is_tried_again() {
    let server = server();
    let line = deaf_line(server.local_addr().unwrap(), Duration::from_secs(6));
    let mut client = Client::connect(ConnectOptions { first_try: Duration::from_secs(18), ..options(line) }).unwrap();
    join(&server);
    assert!(matches!(next(&mut client, "connected"), ClientEvent::Connected { .. }));
}

#[test]
fn whoever_cannot_keep_up_comes_back_and_still_gets_the_answer() {
    let server = server();
    let mut client = Client::connect(options(server.local_addr().unwrap())).unwrap();
    let account = join(&server);
    assert!(matches!(next(&mut client, "connected"), ClientEvent::Connected { .. }));
    let seq = client.request(Action::LeaveSeat).unwrap();
    let id = until("request", || match server.poll() {
        Some(ServerEvent::Request { id, .. }) => Some(id),
        _ => None,
    });
    // More at once than may wait to be sent.
    let many = ToClient::Welcome { you: EntityId(7), tick: Tick(100), previews: vec!["x".repeat(500); 4] };
    (0..30_000).for_each(|_| server.send(account, many.clone()));
    server.reply(account, id, Ok(()));
    let (mut lost, mut answers) = (0, 0);
    until("the answer after coming back", || {
        if let Some(ServerEvent::Join { account, conn, .. }) = server.poll() {
            server.accept(account, conn, Tick(100));
        }
        // All that is there: thousands arrive before the link is cut, and `until` naps after every look.
        while let Some(event) = client.poll() {
            match event {
                ClientEvent::Lost => lost += 1,
                ClientEvent::Message(ToClient::Reply { seq: s, .. }) if s == seq => answers += 1,
                ClientEvent::Ended(why) => panic!("{why:?}"),
                _ => {}
            }
        }
        (lost > 0 && answers == 1).then_some(())
    });
}

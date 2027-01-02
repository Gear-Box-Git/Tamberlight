//! Every story in the running game, from the first word to every ending, without a network.
//! People and ships are put where they have to be; everything else is what a player does.

use glam::{DQuat, DVec3};
use std::{
    collections::HashMap,
    path::{Path, PathBuf},
    sync::LazyLock,
};
use tl_core::{msg::*, social::*, story::*, test::TestAsk, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_residents::{
    stage::{Act, Spot, Task},
    story::{Verb, PLAYER},
    Library, Story,
};
use tl_server::{
    game::{Game, Start, PILOT},
    preview::Preview,
};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

/// `STORY_DATA` tries out another `data` folder.
fn data() -> PathBuf {
    if let Ok(other) = std::env::var("STORY_DATA") {
        return other.into();
    }
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
static CONTENT: LazyLock<Content> = LazyLock::new(|| {
    tl_world::set_outposts(true);
    Content::load(&data()).unwrap()
});
static LIBRARY: LazyLock<Library> = LazyLock::new(|| Library::load(&data()).unwrap());

struct Play {
    g: Game<MemoryStorage>,
    disk: MemoryStorage,
    who: AccountId,
    /// As the client keeps it.
    following: Option<String>,
    cards: Vec<StoryCard>,
    news: Vec<StoryNews>,
    refused: Vec<String>,
}

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    open_with(disk, &[Preview::Outposts, Preview::Social, Preview::Stories])
}
fn open_with(disk: &MemoryStorage, on: &[Preview]) -> Game<MemoryStorage> {
    let content = CONTENT.clone();
    let mut g = Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000_000).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    g.social = Some(tl_social::Rules::load(&data()).unwrap());
    for p in on {
        g.turn_on(*p).unwrap_or_else(|e| panic!("{e}"));
    }
    g
}

impl Play {
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let mut p = Self { g: open(&disk), disk, who: ANN, following: None, cards: vec![], news: vec![], refused: vec![] };
        p.g.join(ANN, "Ann").unwrap();
        p.run(1);
        p
    }
    /// Killed and started again.
    fn again(&mut self) {
        self.g = open(&self.disk);
        self.g.join(self.who, "Ann").unwrap();
        (self.following, self.cards) = (None, vec![]);
        self.run(1);
    }
    fn listen(&mut self) {
        for (to, m) in self.g.take_out() {
            if to != self.who {
                continue;
            }
            match m {
                ToClient::Event(GameEvent::Story(StoryNews::Journal { following, stories, .. })) => (self.following, self.cards) = (following, stories),
                ToClient::Event(GameEvent::Story(news)) => self.news.push(news),
                _ => {}
            }
        }
    }
    fn run(&mut self, ticks: u32) {
        self.input(ticks, FootInput::default());
    }
    fn input(&mut self, ticks: u32, foot: FootInput) {
        let who = self.who;
        for _ in 0..ticks {
            self.g.step(|w, _| if w == who { Control::Foot(foot) } else { Control::None });
            self.listen();
        }
    }
    fn ask(&mut self, ask: StoryAsk) -> Result<(), Refusal> {
        let r = self.g.request(self.who, TxId(rand::random()), Action::Story(ask.clone()));
        self.listen();
        if let Err(e) = r {
            self.refused.push(format!("{ask:?}: {e:?}"));
        }
        r
    }
    fn card(&self) -> StoryCard {
        let id = self.following.as_ref().expect("a story in hand");
        self.cards.iter().find(|c| c.story == *id).unwrap().clone()
    }
    fn me(&self) -> Pose {
        self.g.where_is(self.who).unwrap()
    }
    fn at(&self, spot: &Spot) -> Pose {
        spot.pose(&self.g.world, &self.me(), self.g.tick()).expect("a place in this world")
    }
    /// Stands `off` metres from a spot, facing it.
    fn stand(&mut self, spot: &Spot, turn: f64, off: f64) {
        let at = self.at(spot);
        let way = DQuat::from_rotation_y(turn);
        // On the floor there, wherever the thing itself hangs.
        let from = Pose { pos: at.pos + at.rot * way * DVec3::Z * off + DVec3::Y * 0.3, ..at };
        self.g.move_person(self.who, Pose { rot: at.rot * way, ..from });
        // Long enough to land where little pulls.
        self.run(45);
    }
    fn board(&mut self) {
        let item = self.g.jobs().player(self.who).unwrap().first_ship;
        let (ship, _) = self.g.ship(item).unwrap();
        self.g.move_person(self.who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.0, 0.0), rot: DQuat::IDENTITY });
    }
    fn fly(&mut self, at: Pose, ticks: u32) {
        let item = self.g.jobs().player(self.who).unwrap().first_ship;
        let (ship, _) = self.g.ship(item).unwrap();
        if self.me().frame != FrameId::Interior(ship) {
            let seat = tl_sim::cabin::cabin("tern").unwrap().seat(PILOT).unwrap().pos;
            self.g.move_person(self.who, Pose { frame: FrameId::Interior(ship), pos: seat, rot: DQuat::IDENTITY });
            self.g.request(self.who, TxId(rand::random()), Action::Interact { target: ship, point: PILOT.into() }).expect("a free pilot's seat");
        }
        for _ in 0..ticks {
            let s = self.g.ship_mut(item).unwrap();
            (s.pose, s.vel) = (at, Default::default());
            self.g.step(|_, _| Control::None);
            self.listen();
        }
    }

    /// Does one task. Whether it is reached at all is checked by the caller.
    fn task(&mut self, t: &Task) {
        let was = self.card();
        let going = |p: &Self| p.following.is_some() && (p.card().beat.clone(), p.card().step, p.card().asking) == (was.beat.clone(), was.step, was.asking);
        let ticks = (t.seconds * 30.0) as u32 + 8;
        let turns = || (0..8).map(|i| f64::from(i) * std::f64::consts::FRAC_PI_4);
        match &t.act {
            Act::Fly => self.fly(self.at(&t.spot), ticks),
            Act::Go => {
                self.g.move_person(self.who, self.at(&t.spot));
                self.run(ticks);
            }
            Act::Aboard => {
                self.board();
                self.run(ticks);
            }
            Act::Look => {
                for turn in turns() {
                    self.stand(&t.spot, turn, (t.radius * 0.6).min(1.2));
                    let _ = self.ask(StoryAsk::Look);
                    if !going(self) {
                        self.run(150); // no more than twelve requests a minute
                        return;
                    }
                }
            }
            Act::Tool(head) => {
                for turn in turns() {
                    let off = 1.2;
                    self.stand(&t.spot, turn, off);
                    let (at, me) = (self.at(&t.spot), self.me());
                    let pitch = ((at.pos.y - me.pos.y - 1.6) / off).atan();
                    self.input(1, FootInput::default());
                    self.input(ticks, FootInput { pitch, tool: Some(*head), trigger: true, ..Default::default() });
                    self.input(1, FootInput::default());
                    if !going(self) {
                        return;
                    }
                }
            }
            Act::Bring { good, crates, from } => {
                for n in 0..*crates {
                    self.stand(from, 0.0, 1.5);
                    self.run(45);
                    let found = |p: &Self| p.g.crates().crates().find(|(_, c)| c.good == *good && c.held.is_none() && p.g.jobs().ledger().holder(c.item).unwrap().owner == p.who).map(|(id, c)| (id, c.pose));
                    let (id, pose) = found(self).unwrap_or_else(|| panic!("{}: no crate {n} to carry", t.text));
                    for turn in turns() {
                        let beside = Pose { pos: pose.pos + DQuat::from_rotation_y(turn) * DVec3::Z * 0.9 + DVec3::Y * 0.2, ..pose };
                        self.g.move_person(self.who, beside);
                        self.run(5);
                        if self.g.request(self.who, TxId(rand::random()), Action::PickUp { item: id }).is_ok() {
                            break;
                        }
                    }
                    assert!(self.g.crates().get(id).unwrap().held.is_some(), "{}: crate {n} cannot be picked up", t.text);
                    let mut down = false;
                    for (turn, off) in [0.9, 1.5, 0.4].into_iter().flat_map(|off| turns().map(move |t| (t, off))) {
                        self.stand(&t.spot, turn, off);
                        let me = self.me();
                        let pose = Pose { pos: me.pos + me.rot * DVec3::NEG_Z * 0.8, ..me };
                        down = self.g.request(self.who, TxId(rand::random()), Action::Place { pose, strap: false }).is_ok();
                        if down {
                            break;
                        }
                    }
                    assert!(down, "{}: nowhere to put crate {n} down", t.text);
                    self.run(35);
                }
            }
        }
    }
}

fn stand_of(p: &Play, who: &str) -> Spot {
    let tales = p.g.tales().unwrap();
    let on = p.following.is_some().then(|| p.card()).and_then(|c| tales.stages.of(&c.story, &c.beat).map(|s| (s, c.step)));
    tales.stages.cast(on).into_iter().find(|(w, ..)| *w == who).unwrap_or_else(|| panic!("{who} is nowhere")).1.clone()
}

fn talk(p: &mut Play, who: &str) {
    let spot = stand_of(p, who);
    for i in 0..8 {
        p.stand(&spot, f64::from(i) * std::f64::consts::FRAC_PI_4, 1.4);
        if p.ask(StoryAsk::Talk { who: who.into() }).is_ok() {
            return;
        }
    }
    panic!("nobody can talk to {who}: {:?}, at {:?}", p.refused, p.me());
}

/// Plays one way through. `kill` stops the server at every chapter.
fn play(story: &Story, choices: &[String], kill: bool) -> Play {
    let mut p = Play::new();
    p.g.give(TxId(5), &tl_ledger::Entry::credits(tl_ledger::Holder::wallet(tl_ledger::MINT), tl_ledger::Holder::wallet(ANN), 20_000));
    let first = story.beat(&story.start).unwrap().goal.1.clone();
    talk(&mut p, &first);
    assert!(p.news.iter().any(|n| matches!(n, StoryNews::Talk { offer: Some(o), .. } if *o == story.id)), "{first} does not offer {}: {:?}", story.id, p.news);
    p.ask(StoryAsk::Follow { story: story.id.clone() }).unwrap();
    let mut choices = choices.iter();
    let mut turns = 0;
    while p.following.is_some() {
        turns += 1;
        assert!(turns < 400, "stuck at {:?}", p.card());
        if kill {
            p.again();
        }
        let card = p.card();
        if card.asking {
            let option = choices.next().expect("a choice the writer made").clone();
            p.ask(StoryAsk::Choose { option }).unwrap_or_else(|e| panic!("{card:?}: {e:?}"));
            p.run(150);
            continue;
        }
        let stage = p.g.tales().unwrap().stages.of(&card.story, &card.beat).unwrap().clone();
        match stage.tasks.get(card.step as usize) {
            Some(t) => {
                // A race cannot stop half way.
                let left = if stage.clock.is_some() { &stage.tasks[card.step as usize..] } else { std::slice::from_ref(t) };
                for t in left {
                    p.task(t);
                }
                let now = p.following.as_ref().map(|_| p.card());
                assert_ne!(now.as_ref(), Some(&card), "{}/{}: `{}` does nothing. Refused: {:?}", card.story, card.beat, t.text, p.refused);
            }
            None => {
                let goal = story.beat(&card.beat).unwrap().goal.clone();
                assert_eq!(goal.0, Verb::Talk);
                talk(&mut p, &goal.1);
                p.run(1);
                let now = p.following.as_ref().map(|_| p.card());
                assert_ne!(now, Some(card));
            }
        }
    }
    p
}

/// Set `STORY` to one story's id to play only that.
#[test]
fn every_ending_of_every_story_can_be_played() {
    let only = std::env::var("STORY").unwrap_or_default();
    let staged: Vec<_> = Play::new().g.stories().into_iter().map(|s| s.0).filter(|s| s.contains(&only)).collect();
    std::thread::scope(|all| {
        for id in &staged {
            all.spawn(move || {
                let story = &LIBRARY.stories[id];
                let mut ends = std::collections::BTreeSet::new();
                for (n, route) in story.routes(&mut Vec::new()).into_iter().enumerate() {
                    // One full run for each ending, and one more with the server killed at every step.
                    if !ends.insert(route.ending.clone()) && n > 0 {
                        continue;
                    }
                    let mut p = play(story, &route.choices, n == 0);
                    let card = p.cards.iter().find(|c| c.story == *id).unwrap();
                    assert_eq!(card.ended.as_ref(), Some(&route.ending), "{id} by {:?}", route.choices);
                    assert!(p.news.iter().any(|n| matches!(n, StoryNews::Ended { ending, .. } if *ending == route.ending)) || n == 0);
                    let start = 20_000 + CONTENT.new_player.credits;
                    let paid = if story.no_pay_if.iter().any(|f| route.facts.contains(f)) { 0 } else { story.pay };
                    let chosen = |b: &tl_residents::story::Beat| if let tl_residents::story::Next::Choice(_, all) = &b.next { all.iter().find(|o| route.choices.contains(&o.id)).and_then(|o| o.money.clone()) } else { None };
                    let moved: i64 = route.beats.iter().filter_map(|b| chosen(story.beat(b).unwrap())).map(|m| if m.from == PLAYER { -m.credits } else if m.to == PLAYER { m.credits } else { 0 }).sum();
                    assert_eq!(p.g.jobs().ledger().credits(ANN), start + paid + moved, "{id} by {:?}", route.choices);
                    // Told again, it is over: nobody offers it and nothing of it is left lying about.
                    p.run(60);
                    assert_eq!(p.g.crates().crates().filter(|(_, c)| c.good.starts_with("story_")).count(), 0);
                    assert_eq!(p.ask(StoryAsk::Follow { story: id.clone() }), Err(Refusal::NotAllowed));
                }
                assert_eq!(ends.len(), story.endings.len(), "{id}");
            });
        }
    });
}

#[test]
fn any_chapter_can_be_started_and_pays_only_once() {
    let mut p = Play::new();
    for (id, _, chapters, _) in p.g.stories() {
        for c in &chapters {
            let pose = p.g.play_story(ANN, &id, c).unwrap();
            p.g.move_person(ANN, pose);
            p.run(2);
            assert_eq!((p.card().story.as_str(), &p.card().beat), (id.as_str(), c));
        }
    }
    assert!(p.g.play_story(ANN, "second_place", "nowhere").is_err());
    let before = p.g.jobs().ledger().credits(ANN);
    for n in 0..2 {
        p.g.play_story(ANN, "second_place", "line").unwrap();
        p.run(5);
        let t = p.g.tales().unwrap().stages.of("second_place", "line").unwrap().tasks[0].clone();
        p.task(&t);
        p.ask(StoryAsk::Choose { option: "win".into() }).unwrap();
        assert_eq!(p.following, None);
        assert_eq!(p.g.jobs().ledger().credits(ANN), before + LIBRARY.stories["second_place"].pay, "time {n}");
    }
}

#[test]
fn a_race_lost_is_flown_again_from_the_first_gate() {
    let mut p = Play::new();
    p.g.play_story(ANN, "second_place", "canyon").unwrap();
    p.run(5);
    let stage = p.g.tales().unwrap().stages.of("second_place", "canyon").unwrap().clone();
    p.task(&stage.tasks[0]);
    p.task(&stage.tasks[1]);
    assert_eq!(p.card().step, 2);
    p.task(&stage.tasks[5]);
    assert_eq!(p.card().step, 2, "gates count in order");
    p.fly(p.at(&stage.tasks[0].spot), stage.clock.unwrap() * 30 + 10);
    assert!(p.news.iter().any(|n| matches!(n, StoryNews::Again { .. })));
    assert_eq!(p.card().step, 1, "and gate 1 is where the ship still is");
}

#[test]
fn far_away_and_impossible_requests_are_refused() {
    let mut p = Play::new();
    assert_eq!(p.ask(StoryAsk::Talk { who: "vex".into() }), Err(Refusal::TooFar));
    assert_eq!(p.ask(StoryAsk::Follow { story: "second_place".into() }), Err(Refusal::TooFar));
    assert_eq!(p.ask(StoryAsk::Follow { story: "nothing".into() }), Err(Refusal::Invalid));
    assert_eq!(p.ask(StoryAsk::Choose { option: "win".into() }), Err(Refusal::Invalid));
    assert_eq!(p.ask(StoryAsk::Look), Err(Refusal::Invalid));
    p.g.play_story(ANN, "second_place", "warn").unwrap();
    assert_eq!(p.ask(StoryAsk::Choose { option: "offer".into() }), Err(Refusal::Invalid), "not asked yet");
}

/// The marshal has a part in this chapter of Find the Marrow. Her own story would take its place.
#[test]
fn whoever_is_in_the_chapter_does_not_offer_another_story() {
    let mut p = Play::new();
    p.g.play_story(ANN, "marrow", "hearing").unwrap();
    p.run(5);
    for who in ["ilse", "nadia"] {
        p.news.clear();
        talk(&mut p, who);
        assert!(p.news.iter().any(|n| matches!(n, StoryNews::Talk { offer: None, .. })), "{who}: {:?}", p.news);
    }
}

/// Bob joins, and Ann's party.
fn party(p: &mut Play) {
    p.g.join(BOB, "Bob").unwrap();
    p.run(1);
    let you = p.g.people();
    assert_eq!(you, 2);
    let invite = Action::Social(SocialAsk::Invite(Whom::Named("Bob".into())));
    p.g.request(ANN, TxId(rand::random()), invite).unwrap();
    let party = p.g.take_out().into_iter().find_map(|(to, m)| match m {
        ToClient::Event(GameEvent::Social(SocialNews::Circle(c))) if to == BOB => c.invites.first().map(|i| i.id),
        _ => None,
    });
    let party = party.or_else(|| {
        (0..40).find_map(|_| {
            p.g.step(|_, _| Control::None);
            p.g.take_out().into_iter().find_map(|(to, m)| match m {
                ToClient::Event(GameEvent::Social(SocialNews::Circle(c))) if to == BOB => c.invites.first().map(|i| i.id),
                _ => None,
            })
        })
    });
    let yes = Action::Social(SocialAsk::AnswerParty { party: party.expect("an invitation"), yes: true });
    p.g.request(BOB, TxId(rand::random()), yes).unwrap();
}

#[test]
fn friends_who_are_there_get_on_too_and_choose_for_themselves() {
    let mut p = Play::new();
    party(&mut p);
    let t = p.g.tales().unwrap().stages.of("second_place", "tune").unwrap().tasks[0].clone();
    // Both in Ann's hangar: Bob's own ship stands in another.
    let pose = p.g.play_story(ANN, "second_place", "tune").unwrap();
    p.g.play_story(BOB, "second_place", "tune").unwrap();
    p.g.move_person(ANN, pose);
    p.g.move_person(BOB, pose);
    p.run(5);
    p.task(&t);
    assert_eq!(p.card().step, 1);
    p.again_as(BOB);
    assert_eq!(p.card().step, 1, "Bob stood beside her");
}

/// What Ann and Bob do at the refinery: crates against the clock, then something by hand.
fn at_the_refinery(p: &mut Play) -> tl_residents::stage::Stage {
    let pose = p.g.play_story(ANN, "slow_lorry", "refinery").unwrap();
    p.g.move_person(ANN, pose);
    p.run(2);
    p.g.tales().unwrap().stages.of("slow_lorry", "refinery").unwrap().clone()
}

#[test]
fn a_lost_connection_does_not_undo_a_race() {
    let mut p = Play::new();
    let stage = at_the_refinery(&mut p);
    p.task(&stage.tasks[0]);
    assert_eq!(p.card().step, 1);
    p.again_as(ANN);
    p.run(10);
    assert_eq!(p.card().step, 1, "the clock runs on");
    let found = p.card().notes;
    assert_eq!(found.len(), 1);
    // A server that was started again has lost the clock, and says so.
    p.news.clear();
    p.again();
    p.run(10);
    assert_eq!(p.card().step, 0);
    assert!(p.news.iter().any(|n| matches!(n, StoryNews::Again { .. })));
    p.task(&stage.tasks[0]);
    assert_eq!((p.card().step, p.card().notes), (1, found), "found once, however often it is tried");
}

#[test]
fn friends_carry_together_and_each_has_crates_of_their_own() {
    let mut p = Play::new();
    party(&mut p);
    let stage = at_the_refinery(&mut p);
    p.g.play_story(BOB, "slow_lorry", "refinery").unwrap();
    p.task(&stage.tasks[0]);
    p.g.play_story(BOB, "slow_lorry", "refinery").unwrap();
    p.again_as(BOB);
    p.task(&stage.tasks[0]);
    let (carry, sign) = (&stage.tasks[1], &stage.tasks[2]);
    let Act::Bring { from, crates, .. } = &carry.act else { panic!("{carry:?}") };
    let store = p.at(from);
    for who in [ANN, BOB] {
        p.g.move_person(who, store);
    }
    p.run(400);
    p.news.clear();
    p.again_as(BOB);
    p.run(20);
    let yours = p.news.iter().find_map(|n| if let StoryNews::Crates { yours } = n { Some(yours.clone()) } else { None }).expect("told which are his");
    let all: Vec<_> = p.g.crates().crates().map(|(id, c)| (id, p.g.jobs().ledger().holder(c.item).unwrap().owner)).collect();
    assert_eq!(all.len(), 2 * *crates as usize);
    assert!(yours.len() == *crates as usize && all.iter().all(|(id, owner)| yours.contains(id) == (*owner == BOB)));
    // Bob signs nothing yet, but every crate he brings counts for Ann beside him.
    p.g.move_person(ANN, p.at(&carry.spot));
    p.task(carry);
    assert_eq!(p.card().step, 2);
    p.g.move_person(ANN, p.at(&sign.spot));
    p.task(sign);
    p.again_as(ANN);
    assert_ne!(p.card().beat, "refinery", "{:?}", p.card());
}

/// Ann with one plate on its stand, and the rest to fetch.
fn half_way(on: &[Preview]) -> (Play, Task) {
    let disk = MemoryStorage::new();
    let mut p = Play { g: open_with(&disk, on), disk, who: ANN, following: None, cards: vec![], news: vec![], refused: vec![] };
    p.g.join(ANN, "Ann").unwrap();
    p.run(1);
    let task = at_the_plates(&mut p);
    bring_one(&mut p, &task);
    assert_eq!(p.card().brought, 1);
    (p, task)
}
fn bring_one(p: &mut Play, task: &Task) {
    pick_one_up(p);
    p.stand(&task.spot, 0.0, 0.3);
    let at = p.at(&task.spot);
    let feet = p.me();
    for off in [DVec3::ZERO, DVec3::X * 0.8, DVec3::NEG_X * 0.8, DVec3::Z * 0.8, DVec3::NEG_Z * 0.8] {
        let pose = Pose { pos: at.pos + at.rot * off + DVec3::Y * 0.3, rot: feet.rot, ..at };
        if p.g.request(p.who, TxId(rand::random()), Action::Place { pose, strap: false }).is_ok() {
            break;
        }
    }
    p.run(60);
}

#[test]
fn a_story_goes_on_in_another_copy_of_the_world() {
    let mut p = Play::new();
    let t = at_the_plates(&mut p);
    // One plate is already there, so that there is something to lose.
    let id = pick_one_up(&mut p);
    assert_eq!(p.g.may_leave(&[ANN]), Err(Refusal::Busy), "not with a crate in her hands");
    p.stand(&t.spot, 0.0, 1.0);
    let me = p.me();
    p.g.request(ANN, TxId(rand::random()), Action::Place { pose: Pose { pos: me.pos + me.rot * DVec3::NEG_Z * 0.8, ..me }, strap: false }).unwrap();
    p.run(60);
    assert!(story_crates(&p).iter().all(|c| c.0 != id), "it was brought");
    let (before, lying) = (p.card(), story_crates(&p).len());

    let parcel = p.g.pack(&[ANN], TxId(7), "b").unwrap();
    assert_eq!(story_crates(&p).len(), 0, "nothing of hers stays behind");
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.unpack(&parcel).unwrap();
    (p.g, p.disk) = (g, disk);
    // Killed right after, too: it is all on the disk.
    p.again();
    assert_eq!(p.card(), before);
    assert!(story_crates(&p).len() <= lying);
    p.task(&t);
    assert!(p.card() != before, "and she gets on with it");
}

#[test]
fn a_save_from_the_middle_of_a_story_opens_without_stories_and_goes_on_with_them() {
    let on = [Preview::Outposts, Preview::Stories];
    let (mut p, _) = half_way(&on);
    let was = p.card();
    p.g.save();
    p.g = open_with(&p.disk, &[Preview::Outposts]);
    p.g.join(ANN, "Ann").unwrap();
    p.run(60);
    p.g.save();
    p.g = open_with(&p.disk, &on);
    p.cards.clear();
    p.g.join(ANN, "Ann").unwrap();
    p.run(1);
    assert_eq!(p.card(), was);
}

impl Play {
    fn again_as(&mut self, who: AccountId) {
        self.who = who;
        self.g.join(who, "Bob").unwrap();
        self.listen();
    }
}

// Things players do that no writer asked for.

/// The crates of Ann's story that lie about or are in her hands.
fn story_crates(p: &Play) -> Vec<(EntityId, Pose, bool)> {
    p.g.crates().crates().filter(|(_, c)| c.good.starts_with("story_")).map(|(id, c)| (id, c.pose, c.held.is_some())).collect()
}

fn pick_one_up(p: &mut Play) -> EntityId {
    let (id, pose, _) = story_crates(p).into_iter().find(|c| !c.2).expect("a crate to pick up");
    for i in 0..8 {
        let turn = DQuat::from_rotation_y(f64::from(i) * std::f64::consts::FRAC_PI_4);
        p.g.move_person(p.who, Pose { pos: pose.pos + turn * DVec3::Z * 0.9 + DVec3::Y * 0.2, ..pose });
        p.run(5);
        if p.g.request(p.who, TxId(rand::random()), Action::PickUp { item: id }).is_ok() {
            return id;
        }
    }
    panic!("crate {id:?} cannot be picked up");
}

/// At the breakers with four plates to carry, and the story ready for them.
fn at_the_plates(p: &mut Play) -> Task {
    let all = &p.g.tales().unwrap().stages.beats["slow_lorry"];
    let (beat, step) = all.iter().find_map(|(beat, s)| Some((beat.clone(), s.tasks.iter().position(|t| matches!(t.act, Act::Bring { .. }))?))).unwrap();
    let pose = p.g.play_story(ANN, "slow_lorry", &beat).unwrap();
    p.g.move_person(ANN, pose);
    p.run(5);
    let tasks = p.g.tales().unwrap().stages.of("slow_lorry", &beat).unwrap().tasks.clone();
    for t in &tasks[..step] {
        p.task(t);
    }
    let Act::Bring { from, .. } = &tasks[step].act else { unreachable!() };
    p.stand(from, 0.0, 1.5);
    p.run(400);
    assert_eq!(p.card().step as usize, step);
    tasks[step].clone()
}

fn wanted(t: &Task) -> usize {
    if let Act::Bring { crates, .. } = t.act { crates as usize } else { panic!("{t:?}") }
}

#[test]
fn a_crate_left_on_another_world_is_put_out_again() {
    let mut p = Play::new();
    let t = at_the_plates(&mut p);
    let Act::Bring { from, .. } = &t.act else { unreachable!() };
    assert_eq!(story_crates(&p).len(), wanted(&t));
    let id = pick_one_up(&mut p);
    // Off to Vantry with it, and put down there.
    let there = Spot { near: tl_residents::stage::Near::Place("vantry".into()), at: (26.6, 0.0, 6.6), yaw: 0.0 };
    p.stand(&there, 0.0, 1.0);
    let me = p.me();
    p.g.request(ANN, TxId(rand::random()), Action::Place { pose: Pose { pos: me.pos + me.rot * DVec3::NEG_Z * 0.8, ..me }, strap: false }).unwrap();
    p.run(60);
    assert_eq!(story_crates(&p).len(), wanted(&t), "nothing is taken from somebody who is not back yet");
    p.stand(from, 0.0, 1.5);
    p.run(1200);
    let all = story_crates(&p);
    assert_eq!(all.len(), wanted(&t));
    assert!(all.iter().all(|c| c.0 != id && c.1.frame == p.me().frame), "{all:?}");
    p.task(&t);
}

#[test]
fn a_crate_left_in_a_ship_far_away_is_put_out_again_but_not_one_in_the_ship_beside() {
    let mut p = Play::new();
    let t = at_the_plates(&mut p);
    let Act::Bring { from, .. } = &t.act else { unreachable!() };
    let item = p.g.jobs().player(ANN).unwrap().first_ship;
    let (ship, _) = p.g.ship(item).unwrap();
    let store = p.at(from);
    let near = Pose { pos: store.pos + DVec3::Y * 60.0, ..store };
    let park = |p: &mut Play, at: Pose, ticks: u32| {
        for _ in 0..ticks {
            let s = p.g.ship_mut(item).unwrap();
            (s.pose, s.vel) = (at, Default::default());
            p.run(1);
        }
    };
    let id = pick_one_up(&mut p);
    let hold = Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, -2.0, -4.0), rot: DQuat::IDENTITY };
    park(&mut p, near, 1);
    p.g.move_person(ANN, hold);
    park(&mut p, near, 30);
    let me = p.me();
    p.g.request(ANN, TxId(rand::random()), Action::Place { pose: Pose { pos: me.pos + DVec3::NEG_Z * 0.8, ..me }, strap: false }).unwrap();
    p.stand(from, 0.0, 1.5);
    park(&mut p, near, 1200);
    assert!(story_crates(&p).iter().any(|c| c.0 == id), "it waits in her hold");
    assert_eq!(story_crates(&p).len(), wanted(&t));
    park(&mut p, Pose { pos: store.pos + DVec3::Y * 5000.0, ..store }, 1200);
    let all = story_crates(&p);
    assert!(all.len() == wanted(&t) && all.iter().all(|c| c.0 != id), "{all:?}");
}

#[test]
fn leaving_with_a_crate_in_hand_loses_neither_the_crate_nor_the_story() {
    let mut p = Play::new();
    let t = at_the_plates(&mut p);
    pick_one_up(&mut p);
    let was = p.card();
    p.g.quit(ANN);
    p.run(30);
    p.g.join(ANN, "Ann").unwrap();
    p.run(60);
    assert_eq!(p.card(), was);
    if !story_crates(&p).iter().any(|c| c.2) {
        pick_one_up(&mut p);
    }
    // The server is killed with one in her hands.
    p.again();
    p.run(60);
    assert_eq!((p.card(), story_crates(&p).len()), (was, wanted(&t)));
    p.task(&t);
    assert_ne!(p.card().step, 0);
}

#[test]
fn another_story_in_the_middle_of_a_job_leaves_nothing_behind() {
    let mut p = Play::new();
    let t = at_the_plates(&mut p);
    let was = p.card();
    pick_one_up(&mut p);
    // Dropped half way for another story, and taken up again.
    let pose = p.g.play_story(ANN, "second_place", "warn").unwrap();
    p.run(60);
    assert_eq!(story_crates(&p).iter().filter(|c| !c.2).count(), 0, "those on the floor are cleared away");
    p.g.move_person(ANN, pose);
    p.run(30);
    p.ask(StoryAsk::Follow { story: "slow_lorry".into() }).unwrap();
    assert_eq!(p.card(), was);
    let Act::Bring { from, .. } = &t.act else { unreachable!() };
    p.stand(from, 0.0, 1.5);
    p.run(400);
    assert_eq!(story_crates(&p).len(), wanted(&t));
}

#[test]
fn nobody_does_a_step_or_talks_while_they_are_down() {
    let mut p = Play::new();
    p.g.turn_on(Preview::Fight).unwrap();
    p.g.quit(ANN);
    p.run(400);
    p.g.join(ANN, "Ann").unwrap();
    p.run(30);
    let look = |p: &Play| p.g.tales().unwrap().stages.beats["second_place"].iter().find_map(|(b, s)| Some((b.clone(), s.tasks.iter().position(|t| t.act == Act::Look)?))).unwrap();
    let (beat, step) = look(&p);
    p.g.play_story(ANN, "second_place", &beat).unwrap();
    p.run(1);
    let tasks = p.g.tales().unwrap().stages.of("second_place", &beat).unwrap().tasks.clone();
    for t in &tasks[..step] {
        p.task(t);
    }
    p.stand(&tasks[step].spot, 0.0, 0.8);
    p.g.with_fight(|f, h| f.harm_for_test(h, ANN, None, tl_core::person::Limb::Head, 400.0)).unwrap();
    assert!(!p.g.fighting().unwrap().may_act(ANN, p.g.tick()));
    assert_eq!(p.ask(StoryAsk::Look), Err(Refusal::NotAllowed));
    assert_eq!(p.card().step as usize, step);
}

/// "Take me to the next step" of the test menu: from there everything can be done without another step.
/// Set `STORY` for only one story.
#[test]
fn the_test_menu_leads_through_every_chapter() {
    let mut wrong = Vec::new();
    let mut p = Play::new();
    p.g.allow_tests();
    let mut go = |p: &mut Play, what: &str| {
        let r = p.g.request(ANN, TxId(rand::random()), Action::Test(TestAsk::Go { to: "story".into(), ship: false }));
        p.run(45);
        if let Err(e) = r {
            wrong.push(format!("{what}: {e:?}"));
        }
        r.is_ok()
    };
    let mut missed = Vec::new();
    let only = std::env::var("STORY").unwrap_or_default();
    let beats: Vec<_> = p.g.tales().unwrap().stages.beats.iter().filter(|(s, _)| s.contains(&only)).flat_map(|(s, b)| b.keys().map(move |b| (s.clone(), b.clone()))).collect();
    assert!(beats.len() > 5);
    for (story, beat) in beats {
        p.g.request(ANN, TxId(rand::random()), Action::Test(TestAsk::Story { story: story.clone(), chapter: beat.clone() })).unwrap();
        p.run(2);
        let tasks = p.g.tales().unwrap().stages.of(&story, &beat).unwrap().tasks.clone();
        for (i, t) in tasks.iter().enumerate() {
            let name = format!("{story}/{beat} {i} {}", t.text);
            let was = p.card();
            let on = |p: &Play| p.following.is_none() || p.card().beat != was.beat || p.card().step != was.step || p.card().asking;
            match &t.act {
                Act::Bring { crates, .. } => {
                    for _ in 0..*crates {
                        if !go(&mut p, &name) {
                            break;
                        }
                        p.run(60);
                        let me = p.me();
                        let near = story_crates(&p).into_iter().filter(|c| !c.2).min_by(|a, b| a.1.pos.distance(me.pos).total_cmp(&b.1.pos.distance(me.pos)));
                        let Some((id, ..)) = near else { break };
                        let up = p.g.request(ANN, TxId(rand::random()), Action::PickUp { item: id });
                        go(&mut p, &format!("{name}, set down"));
                        let me = p.me();
                        let down = [0.8, 1.1, 0.6].into_iter().any(|off| [0.0, 0.7, -0.7, 1.4, -1.4].into_iter().any(|turn| {
                            let pos = me.pos + me.rot * DQuat::from_rotation_y(turn) * DVec3::NEG_Z * off;
                            p.g.request(ANN, TxId(rand::random()), Action::Place { pose: Pose { pos, ..me }, strap: false }).is_ok()
                        }));
                        if up.is_err() || !down {
                            missed.push(format!("{name}: picked up {up:?}, set down {down}"));
                        }
                        p.run(60);
                    }
                }
                Act::Fly => {
                    go(&mut p, &name);
                    // Straight on, as the ship points.
                    let item = p.g.jobs().player(ANN).unwrap().first_ship;
                    for _ in 0..(t.seconds * 30.0) as u32 + 400 {
                        if on(&p) {
                            break;
                        }
                        let s = p.g.ship_mut(item).unwrap();
                        s.vel.linear = if t.seconds > 0.0 { DVec3::ZERO } else { s.pose.forward() * 30.0 };
                        p.g.step(|_, _| Control::None);
                        p.listen();
                    }
                }
                Act::Tool(head) => {
                    go(&mut p, &name);
                    let (at, me) = (p.at(&t.spot), p.me());
                    let to = me.rot.inverse() * (at.pos - me.pos);
                    let (yaw, pitch) = ((-to.x).atan2(-to.z), (to.y - 1.6).atan2(to.x.hypot(to.z)));
                    p.input((t.seconds * 30.0) as u32 + 10, FootInput { yaw, pitch, tool: Some(*head), trigger: true, ..Default::default() });
                    p.input(1, FootInput::default());
                }
                Act::Look => {
                    go(&mut p, &name);
                    let _ = p.ask(StoryAsk::Look);
                    p.run(150);
                }
                Act::Go | Act::Aboard => {
                    go(&mut p, &name);
                    p.run((t.seconds * 30.0) as u32 + 10);
                }
            }
            if !on(&p) {
                missed.push(format!("{name}: not done from there"));
                break;
            }
        }
    }
    wrong.extend(missed);
    assert!(wrong.is_empty(), "{}", wrong.join("\n"));
}

#[test]
fn a_board_at_eye_height_is_read_from_in_front_of_it() {
    let mut p = Play::new();
    p.g.play_story(ANN, "dace_orrin", "ask").unwrap();
    p.run(1);
    let t = p.g.tales().unwrap().stages.of("dace_orrin", "ask").unwrap().tasks[0].clone();
    assert!(t.act == Act::Look && t.spot.at.1 > 9.0, "{t:?}");
    let at = p.at(&t.spot);
    let floor = |off: f64| Pose { pos: at.pos + at.rot * DVec3::new(0.0, -1.3, off), ..at };
    p.g.move_person(ANN, floor(1.6));
    p.run(1);
    p.ask(StoryAsk::Look).unwrap();
    assert_eq!(p.card().step, 1);
}

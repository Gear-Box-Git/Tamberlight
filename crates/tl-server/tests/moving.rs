//! Players going from one server to another with every feature on: all that is saved about them, their
//! things and their jobs goes along, and what they cannot take or may not run from keeps them.

use std::{collections::{BTreeMap, HashMap}, path::{Path, PathBuf}, sync::LazyLock};
use glam::{DQuat, DVec3};
use tl_core::{fight::FightAction, msg::*, ship::PilotInput, story::StoryAsk, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Holder, Ledger, MemoryStorage, Place, RecordChange, MINT};
use tl_match::Why;
use tl_server::{game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(0x1111_2222_3333_4444_5555);
const BOB: AccountId = AccountId(0x9999_8888_7777_6666_5555);
const GUN: ItemId = ItemId(0xabcd_0000_0000_0000_0001);
/// Everything a server saves that is about no one player, or is made anew for each move.
const NOT_THEIRS: [&str; 10] = ["world", "market", "law", "law_papers", "making", "residents", "seam", "parcel", "party", "company"];
type G = Game<MemoryStorage>;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
static CONTENT: LazyLock<Content> = LazyLock::new(|| {
    tl_world::set_outposts(true);
    Content::load(&data()).unwrap()
});

fn open(disk: &MemoryStorage) -> G {
    let mut g = Game::open(disk.clone(), CONTENT.clone(), HashMap::from([("tern".to_string(), ShipSpec::tern()), ("linnet".to_string(), tl_sim::cabin::ship_spec("linnet").unwrap().clone())]), 1_000_000).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    g.social = Some(tl_social::Rules::load(&data()).unwrap());
    g.market = Some(tl_market::MarketSpec::standard());
    for p in Preview::ALL {
        g.turn_on(p).unwrap_or_else(|e| panic!("{}: {e}", p.name()));
    }
    g
}
fn wait(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::Pilot(PilotInput { gear_down: true, ..Default::default() }));
    }
}
fn tx() -> TxId {
    TxId(rand::random())
}
fn put(disk: &MemoryStorage, entries: Vec<Entry>, records: Vec<RecordChange>) {
    Ledger::open(disk.clone()).unwrap().commit(Batch { tx: tx(), entries, records }).unwrap();
}
fn hex(n: u128) -> String {
    format!("{n:032x}")
}
/// Every saved row that names one of these, but for friends and companies, which stay.
fn rows(disk: &MemoryStorage, names: &[String]) -> BTreeMap<(String, String), Vec<u8>> {
    let theirs = |k: &str| names.iter().any(|n| k.split('|').any(|part| part.trim_start_matches('0') == n.trim_start_matches('0')));
    let all = disk.clone().all_records().into_iter().filter(|((kind, _), _)| kind != "social_person" && !NOT_THEIRS.contains(&kind.as_str()));
    all.filter(|((_, k), _)| theirs(k)).collect()
}

#[test]
fn all_that_is_saved_about_someone_goes_with_them() {
    let (from, to) = (MemoryStorage::new(), MemoryStorage::new());
    // What takes long to come by is put in the save by hand.
    let worn = Holder::new(ANN, Place::Store("gear".into()));
    let made = tl_market::craft::Made { item: "gun.ostrell_p9".into(), quality: 900, creator: ANN, ready: 0 };
    let bulk = Holder::new(ANN, Place::Site("corrin.freight".into()));
    let mut entries = Entry::item(Holder::wallet(MINT), worn, GUN).to_vec();
    entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 50_000));
    entries.extend(Entry::transfer(Holder::wallet(MINT), bulk.clone(), tl_ledger::Asset::Bulk("steel".into()), 400));
    put(&from, entries, vec![
        RecordChange::put("craft_made", hex(GUN.0), serde_json::to_vec(&made).unwrap()),
        RecordChange::put("field_notes", hex(ANN.0), br#"{"species":{}}"#.to_vec()),
        RecordChange::put("story", hex(ANN.0), br#"{"notes":{"second_place":["A note."]}}"#.to_vec()),
        RecordChange::put("trader", hex(ANN.0), br#"{"name":"Ann","book":{}}"#.to_vec()),
        RecordChange::put("gear", hex(GUN.0), br#"{"Part":"muzzle_hider"}"#.to_vec()),
        RecordChange::put("making_name", hex(ANN.0), br#""Ann""#.to_vec()),
        RecordChange::put("craft_person", hex(ANN.0), br#"{"plans":{"part.muzzle_hider":60},"studied":[]}"#.to_vec()),
        RecordChange::put("craft_heap", format!("{}|{}|steel", hex(ANN.0), bulk.place), serde_json::to_vec(&(&bulk, "steel", serde_json::json!({"kg": 400, "worth": 320_000}))).unwrap()),
    ]);
    let (mut a, mut b) = (open(&from), open(&to));
    a.join(ANN, "Ann").unwrap();
    a.join(BOB, "Bob").unwrap();
    b.join(AccountId(77), "Cat").unwrap();
    wait(&mut a, 60);
    wait(&mut b, 60);
    let offers: Vec<_> = a.jobs().offers(ANN).iter().map(|o| o.id).collect();
    assert!(offers.into_iter().any(|offer| a.request(ANN, tx(), Action::AcceptJob { offer }).is_ok()), "no job to take");
    // Beside each of the computer's people, until one of them takes marshals on.
    a.request(ANN, tx(), Action::LeaveSeat).unwrap();
    let people: Vec<_> = a.fighting().unwrap().people().into_iter().map(|p| p.3).collect();
    let joined = people.into_iter().any(|at| {
        a.move_person(ANN, at);
        wait(&mut a, 1);
        a.request(ANN, tx(), Action::Fight(FightAction::JoinMarshals)).is_ok()
    });
    assert!(joined, "nobody took her on");
    let _ = a.request(ANN, tx(), Action::Story(StoryAsk::Follow { story: "second_place".into() }));
    let job = a.jobs().jobs_of(ANN).next().unwrap().id;
    let ship = a.jobs().player(ANN).unwrap().first_ship;
    wait(&mut a, 30);
    a.save();
    put(&from, Vec::new(), vec![RecordChange::put("job_clock", job.to_string(), b"999000".to_vec())]);

    let names = [hex(ANN.0), hex(GUN.0), hex(ship.0), job.to_string()];
    let before = rows(&from, &names);
    let kinds: Vec<_> = before.keys().map(|k| k.0.as_str()).collect();
    for kind in ["player", "person", "fighter", "ship_state", "ship_systems", "ship_wick", "craft_made", "craft_person", "craft_heap", "making_name", "field_notes", "story", "trader", "gear", "job", "job_clock", "item"] {
        assert!(kinds.contains(&kind), "{kind} is not among {kinds:?}");
    }
    let rank = a.fighting().unwrap().record_of(ANN).rank;
    assert!(rank.is_some());
    let money = a.jobs().ledger().credits(ANN);

    let parcel = a.pack(&[ANN], tx(), "b").unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    wait(&mut a, 60);
    a.save();
    assert_eq!(rows(&from, &names).keys().collect::<Vec<_>>(), Vec::<&(String, String)>::new(), "left behind, or written again");
    for restarted in [false, true] {
        if restarted {
            b.save();
            b = open(&to);
        }
        b.join(ANN, "Ann").unwrap();
        wait(&mut b, 60);
        b.save();
        let after = rows(&to, &names);
        let missing: Vec<_> = before.keys().filter(|k| !after.contains_key(k)).collect();
        assert!(missing.is_empty(), "lost on the way: {missing:?}");
        for kind in ["craft_made", "craft_person", "craft_heap", "making_name", "field_notes", "job_clock"] {
            let of = |all: &BTreeMap<(String, String), Vec<u8>>| all.iter().filter(|(k, _)| k.0 == kind).map(|(_, v)| v.clone()).collect::<Vec<_>>();
            assert_eq!(of(&before), of(&after), "{kind}");
        }
        assert_eq!(b.fighting().unwrap().record_of(ANN).rank, rank);
        assert_eq!(b.jobs().ledger().credits(ANN), money);
        assert_eq!(b.making().unwrap().crafts().knows(ANN, "part.muzzle_hider"), 60);
        assert_eq!(b.making().unwrap().crafts().quality(b.jobs().ledger(), &bulk, "steel"), 800);
        assert!(b.making().unwrap().crafts().made(GUN).is_some());
    }
    assert!(a.jobs().player(BOB).is_some() && a.has(BOB));
}

#[test]
fn the_law_and_a_fight_hold_people_where_they_are() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    g.join(BOB, "Bob").unwrap();
    wait(&mut g, 60);
    assert_eq!((g.held(ANN), g.may_leave(&[ANN])), (None, Ok(())));
    g.with_fight(|f, h| f.harm_for_test(h, ANN, Some(BOB), tl_core::person::Limb::Chest, 0.05));
    assert_eq!(g.held(ANN), Some(Why::Fighting));
    assert_eq!(g.may_leave(&[ANN]), Err(Refusal::Busy));
    wait(&mut g, 61 * 30);
    assert_eq!(g.held(ANN), None, "a minute later it is over");
}

/// The ships of a kind that someone was told of, and not told are gone.
fn told_of(g: &mut G, known: &mut Vec<EntityId>, who: AccountId, model: &str) {
    for (_, m) in g.take_out().into_iter().filter(|(a, _)| *a == who) {
        match m {
            ToClient::Spawn { id, kind: EntityKind::Ship { model: m, .. }, .. } if m == model => known.push(id),
            ToClient::Despawn { id } => known.retain(|i| *i != id),
            _ => {}
        }
    }
}

/// A ship on loan is nobody's property, so it is put away when whoever borrowed it goes.
#[test]
fn a_borrowed_ship_is_put_away_when_its_borrower_moves() {
    let (mut a, mut b) = (open(&MemoryStorage::new()), open(&MemoryStorage::new()));
    let borrow = |g: &mut G| g.request(ANN, tx(), Action::Say { channel: Channel::Nearby, text: "/ship linnet".into() }).unwrap();
    let (mut terns, mut linnets, mut there) = (vec![], vec![], vec![]);
    a.join(ANN, "Ann").unwrap();
    wait(&mut a, 60);
    told_of(&mut a, &mut terns, ANN, "tern");
    a.join(BOB, "Bob").unwrap();
    borrow(&mut a);
    wait(&mut a, 60);
    told_of(&mut a, &mut linnets, ANN, "linnet");
    assert!(a.ship_pose(linnets[0]).is_some());
    a.move_person(ANN, Pose { frame: FrameId::Interior(linnets[0]), pos: DVec3::new(0.0, -0.9, 0.5), rot: DQuat::IDENTITY });
    assert_eq!(a.may_leave(&[ANN]), Err(Refusal::Busy), "she is in it");
    a.move_person(ANN, Pose { frame: FrameId::Interior(terns[0]), pos: DVec3::new(0.0, -0.9, 0.5), rot: DQuat::IDENTITY });
    wait(&mut a, 30);
    let parcel = a.pack(&[ANN], tx(), "b").unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    b.join(ANN, "Ann").unwrap();
    wait(&mut a, 60);
    wait(&mut b, 60);
    told_of(&mut b, &mut there, ANN, "linnet");
    assert_eq!(a.ship_pose(linnets[0]), None, "left behind");
    assert!(there.is_empty(), "came along");
    borrow(&mut b);
    wait(&mut b, 60);
    told_of(&mut b, &mut there, ANN, "linnet");
    assert_eq!(there.len(), 1, "she cannot borrow another there");
}

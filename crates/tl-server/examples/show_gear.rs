//! Puts things the one player of a stopped server's save has made into their locker, for
//! `client/bases/tests/gear_live.gd` and for trying things out. Never point it at a save that matters.
//!
//! cargo run -p tl-server --example show_gear -- <save folder>

use std::path::Path;
use tl_core::{ItemId, TxId};
use tl_jobs::{locker, Content, ItemKind, Jobs};
use tl_ledger::{Batch, Entry, Holder, Ledger, RecordChange, MINT};
use tl_market::craft::Made;
use tl_store::SqliteStore;

fn main() {
    let folder = std::env::args().nth(1).expect("a save folder");
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ledger = Ledger::open(SqliteStore::open(Path::new(&folder).join("world.tlsave")).unwrap()).unwrap();
    let mut j = Jobs::open(ledger, Content::load(&data).unwrap()).unwrap();
    let ship = |i: &ItemId| matches!(j.item(*i).map(|x| &x.kind), Some(ItemKind::Ship { .. }));
    let who = j.ledger().items().find(|(i, _)| ship(i)).map(|(_, h)| h.owner).expect("someone has played on this save");
    // Workshops learn a name at the first request there.
    let name = RecordChange::put("making_name", format!("{:032x}", who.0), serde_json::to_vec("Pilot").unwrap());
    j.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: vec![], records: vec![name] }).unwrap();
    for (design, quality) in [("gun.ostrell_p9", 940), ("armour.dray.medium.chest", 720), ("suit.dray.pressure", 300), ("part.muzzle_hider", 500)] {
        let item = ItemId(rand::random());
        let made = Made { item: design.into(), quality, creator: who, ready: 0 };
        let records = vec![RecordChange::put("craft_made", format!("{:032x}", item.0), serde_json::to_vec(&made).unwrap())];
        j.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Entry::item(Holder::wallet(MINT), locker(who), item).to_vec(), records }).unwrap();
        println!("{design}");
    }
}

//! What the suit locker and workbench screens show. The sums are `tl_gear::locker`, the same ones
//! the server uses to make the change, so these screens need no answer from it to preview one.

use crate::variant::{from_variant, to_dict};
use godot::prelude::*;
use serde_json::{json, Value};
use std::sync::LazyLock;
use tl_gear::{
    armour::{Piece, PieceSlot, WearError, Worn},
    catalogue::{Ammo, Catalogue, GunSpec},
    gun::Gun,
    locker::{change_into, change_out_of, compare_suits, part_in},
    made::Made,
    room,
    stats::{compare, Bar, FitError},
};

static CAT: LazyLock<Catalogue> = LazyLock::new(Catalogue::builtin);

/// What a stylist and a clinic ask for changing a look, by the name of their counter.
fn look_prices() -> Value {
    tl_core::look::Work::ALL.iter().map(|w| (w.point().to_owned(), json!(w.price()))).collect::<serde_json::Map<_, _>>().into()
}

fn clothes() -> Value {
    let all: tl_core::clothes::Catalogue = ron::from_str(include_str!("../../../data/clothes/clothes.ron")).expect("data/clothes/clothes.ron");
    json!(all)
}

/// Numbers for gear screens. Everything here is a plain question with a plain answer.
#[derive(GodotClass)]
#[class(base = RefCounted, init)]
pub struct GearBook {}

#[godot_api]
impl GearBook {
    /// The four numbers of a piece in this condition, with its name. `{}` for no such piece.
    #[func]
    fn piece(id: GString, sides: Variant) -> VarDictionary {
        to_dict(&piece(&id.to_string(), &from_variant(&sides)))
    }

    /// Changing clothes, before and after. `worn` lists `{id, sides}`. `put_on` is one more of those,
    /// or null. `take_off` is a slot such as `chest`, or empty. `carried_kg` is everything but armour.
    #[func]
    fn suit(worn: Variant, put_on: Variant, take_off: GString, carried_kg: f64) -> VarDictionary {
        to_dict(&suit(&from_variant(&worn), &from_variant(&put_on), &take_off.to_string(), carried_kg))
    }

    /// Working on a gun, before and after. `quality` is 500 for one from a shop. `fit` is a part to fit, or
    /// empty. `take_off` is a slot, or empty.
    #[func]
    fn bench(gun: GString, parts: PackedStringArray, seed: i64, quality: i64, fit: GString, take_off: GString) -> VarDictionary {
        let parts = parts.as_slice().iter().map(|p| p.to_string()).collect();
        to_dict(&bench(&gun.to_string(), parts, seed as u64, quality, &fit.to_string(), &take_off.to_string()))
    }

    /// The same for changing all the parts at once, from `had` to `parts`.
    #[func]
    fn build(gun: GString, had: PackedStringArray, parts: PackedStringArray, seed: i64, quality: i64) -> VarDictionary {
        let list = |of: PackedStringArray| of.as_slice().iter().map(|p| p.to_string()).collect();
        to_dict(&build(&gun.to_string(), list(had), list(parts), seed as u64, quality))
    }

    /// Credits for a visit to a stylist or a clinic, by the name of the counter.
    #[func]
    fn look_prices() -> VarDictionary {
        to_dict(&look_prices())
    }

    /// Everyday clothes, as `data/clothes/clothes.ron` has them: `{shops, free, items}`. A colour is `[name, "#rrggbb"]`.
    #[func]
    fn clothes() -> VarDictionary {
        to_dict(&clothes())
    }

    /// Name, slot, line, price and weight of a part. `{}` for no such part.
    #[func]
    fn part(id: GString) -> VarDictionary {
        let Some(p) = CAT.part(&id.to_string()) else { return VarDictionary::new() };
        to_dict(&json!({ "id": p.id, "name": p.name, "slot": word(&p.slot), "line": p.line, "price": p.price, "weight_g": p.weight_g }))
    }

    /// What anything carried is: kind, name, maker, weight and the litres it takes in a backpack. `{}` if nobody makes it.
    #[func]
    fn about(id: GString) -> VarDictionary {
        to_dict(&about(&id.to_string()))
    }

    /// The litres and grams of one loose round of this size, and of an empty magazine for this many.
    #[func]
    fn rounds(ammo: GString, capacity: i64) -> VarDictionary {
        to_dict(&rounds(&ammo.to_string(), capacity.clamp(0, 10_000) as u32))
    }

    /// Every part this gun can take, in the order of the catalogue.
    #[func]
    fn parts_for(gun: GString) -> PackedStringArray {
        let Some(g) = CAT.gun(&gun.to_string()) else { return PackedStringArray::new() };
        CAT.parts.iter().filter(|p| tl_gear::stats::can_fit(g, p).is_ok()).map(|p| GString::from(&p.id)).collect()
    }
}

fn about(id: &str) -> Value {
    let card = |kind: &str, name: &str, maker: &str, grams: f64, litres: f64, line: &str| json!({ "kind": kind, "name": name, "maker": maker, "weight_kg": grams / 1000.0, "litres": litres, "line": line });
    if let Some(g) = CAT.gun(id) {
        return card("gun", &g.name, g.maker.name(), g.weight_g, room::gun(g), "");
    }
    if let Some(p) = CAT.part(id) {
        return card("part", &p.name, "", room::part_g(p), room::PART, &p.line);
    }
    if let Some(b) = CAT.blades.iter().find(|b| b.id == id) {
        return card("blade", &b.name, b.maker.name(), room::BLADE_G, room::BLADE, if b.pries { "Forces jammed doors and crates" } else { "" });
    }
    if let Some(t) = CAT.thrown.iter().find(|t| t.id == id) {
        return card("thrown", &t.name, t.maker.name(), t.weight_g, room::thrown(t.weight_g), "");
    }
    match (id, Piece::from_id(id)) {
        ("dressing", _) => card("dressing", "Dressing", "", room::DRESSING_G, room::DRESSING, "Closes one wound"),
        ("supplies", _) => card("supplies", "Medical supplies", "", room::SUPPLIES_G, room::SUPPLIES, "Lets one person wake in a ship's sick bay"),
        (_, Some(p)) => CAT.armour.numbers(&p).map_or(json!({}), |n| card("piece", CAT.armour.name(&p).unwrap_or_default(), p.maker.name(), n.weight_g, room::piece(&p), "")),
        _ => json!({}),
    }
}

fn rounds(ammo: &str, capacity: u32) -> Value {
    let Ok(a) = serde_json::from_value::<Ammo>(ammo.into()) else { return json!({}) };
    json!({ "round_l": room::round(a), "round_g": a.round_g(), "magazine_l": room::magazine(a, capacity), "magazine_g": room::MAGAZINE_G, "kinds": a.has_round_types() })
}

fn word(of: &impl std::fmt::Debug) -> String {
    format!("{of:?}").to_lowercase()
}

/// `{id, sides}` as the server lists a worn piece. A piece without `sides` is new.
fn read(v: &Value) -> Option<Piece> {
    let mut p = Piece::from_id(v["id"].as_str()?)?;
    for (side, left) in p.sides.iter_mut().zip(v["sides"].as_array().into_iter().flatten()) {
        *side = left.as_f64()?.clamp(0.0, 1.0);
    }
    Some(p)
}

fn piece(id: &str, sides: &Value) -> Value {
    let Some(p) = read(&json!({ "id": id, "sides": sides })) else { return json!({}) };
    let (Some(n), Some(name)) = (CAT.armour.numbers(&p), CAT.armour.name(&p)) else { return json!({}) };
    json!({
        "name": name, "maker": p.maker.name(), "slot": word(&p.slot), "weight_kg": n.weight_g / 1000.0, "gun": n.gun, "rock": n.rock,
        "hot": n.hot, "cold": n.cold, "turn": n.turn,
    })
}

fn lines(bars: &[Bar]) -> Value {
    bars.iter().map(|b| json!({ "name": b.name, "before": b.before, "after": b.after, "better": b.better })).collect()
}

fn suit(worn: &Value, put_on: &Value, take_off: &str, carried_kg: f64) -> Value {
    let data = &CAT.armour;
    let pieces: Vec<_> = worn.as_array().into_iter().flatten().filter_map(read).collect();
    // A powered suit is charged by the locker the screen belongs to.
    let was = Worn { pieces, cell: data.powered.cell };
    let mut now = was.clone();
    let mut why = "";
    let off = if let Some(p) = read(put_on) {
        change_into(&mut now, data, p).unwrap_or_else(|e| {
            why = match e {
                WearError::UnknownPiece => "Nobody makes that.",
                WearError::NeedsPressureSuit => "Put a pressure suit on first. Plates mount on it.",
                WearError::ChestTooLight => "This pack needs a heavier chest plate to hang from.",
            };
            Vec::new()
        })
    } else if let Some(slot) = PieceSlot::ALL.into_iter().find(|s| word(s) == take_off) {
        change_out_of(&mut now, slot)
    } else {
        Vec::new()
    };
    let (before, after) = (was.totals(data, carried_kg), now.totals(data, carried_kg));
    json!({
        "lines": lines(&compare_suits(&before, &after)), "off": off.iter().map(Piece::id).collect::<Vec<_>>(), "why": why,
        "worn": now.pieces.iter().map(|p| json!({ "id": p.id(), "sides": p.sides })).collect::<Vec<_>>(),
        "limit_kg": after.limit_kg, "can_walk": now.can_walk(),
    })
}

fn bench(id: &str, parts: Vec<String>, seed: u64, quality: i64, fit: &str, take_off: &str) -> Value {
    let Some(spec) = CAT.gun(id) else { return json!({}) };
    let was = gun_with(spec, parts, seed, quality);
    let mut now = was.clone();
    let mut why = "";
    let off = if fit.is_empty() {
        spec.slots.iter().find(|s| word(*s) == take_off).and_then(|s| now.remove_part(&CAT, *s))
    } else {
        now.fit_part(&CAT, fit).unwrap_or_else(|e| {
            why = match e {
                FitError::UnknownPart => "Nobody makes that.",
                FitError::NoPlace => "This gun has no place for it.",
                FitError::WrongSize => "It is made for guns of another size.",
                FitError::WrongKind => "It is made for another kind of gun.",
                FitError::NoPower => "Kettle & Pike guns carry no power for it.",
                FitError::PlaceTaken => "Something else is fitted there.",
            };
            None
        })
    };
    sheet(spec, &was, &now, off, why)
}

fn build(id: &str, had: Vec<String>, parts: Vec<String>, seed: u64, quality: i64) -> Value {
    let Some(spec) = CAT.gun(id) else { return json!({}) };
    sheet(spec, &gun_with(spec, had, seed, quality), &gun_with(spec, parts, seed, quality), None, "")
}

fn gun_with(spec: &GunSpec, parts: Vec<String>, seed: u64, quality: i64) -> Gun {
    let mut gun = Gun::new(spec, seed);
    gun.parts = parts;
    gun.made = Some(Made { item: 0, quality, by: String::new() });
    gun
}

fn sheet(spec: &GunSpec, was: &Gun, now: &Gun, off: Option<String>, why: &str) -> Value {
    let (Ok(before), Ok(after)) = (was.stats(&CAT), now.stats(&CAT)) else { return json!({}) };
    let slots = spec.slots.iter().map(|s| json!({ "slot": word(s), "part": part_in(&CAT, &now.parts, *s) }));
    json!({
        "feed": format!("{:?}", spec.feed), "ammo": format!("{:?}", spec.ammo), "reload": after.reload,
        "name": spec.name, "maker": spec.maker.name(), "kind": word(&spec.kind), "price": spec.price, "gap": 60.0 / spec.rpm.max(1.0),
        "energy": word(&spec.ammo.energy()), "works": word(&spec.modes[0]), "modes": spec.modes.len(), "lines": lines(&compare(&before, &after)), "off": off, "why": why, "parts": now.parts,
        "slots": slots.collect::<Vec<_>>(), "stops_at": after.stops_at(), "one_of_a_kind": spec.maker.one_of_a_kind(), "length_mm": after.length_mm, "capacity": after.capacity,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn line<'a>(v: &'a Value, name: &str) -> &'a Value {
        v["lines"].as_array().unwrap().iter().find(|l| l["name"] == name).unwrap()
    }

    #[test]
    fn trying_a_piece_on_shows_the_change_and_what_comes_off() {
        let light = |s: &str| json!({ "id": format!("dray_light_{s}"), "sides": [1.0, 0.5, 1.0, 1.0] });
        let worn = json!(["skin", "pressure", "chest", "pack"].map(light));
        let same = suit(&worn, &Value::Null, "", 4.0);
        assert!(same["lines"].as_array().unwrap().iter().all(|l| l["better"].is_null()));
        assert_eq!(same["worn"], worn);

        let on = suit(&worn, &json!({ "id": "harrow_heavy_chest" }), "", 4.0);
        assert_eq!(on["off"], json!(["dray_light_chest"]));
        assert_eq!(line(&on, "Stops rock")["better"], true);
        assert_eq!(line(&on, "Weight")["better"], false);

        let off = suit(&worn, &Value::Null, "pressure", 4.0);
        assert_eq!(off["off"].as_array().unwrap().len(), 3);
        let no = suit(&worn, &json!({ "id": "harrow_heavy_pack" }), "", 4.0);
        assert!(no["why"].as_str().unwrap().contains("heavier chest"));
        assert_eq!(no["worn"], worn);
        assert!(suit(&json!([{ "id": "nonsense" }, 3]), &json!("x"), "hat", 0.0)["worn"].as_array().unwrap().is_empty());
    }

    #[test]
    fn everything_that_can_be_carried_has_a_name_a_weight_and_a_size() {
        let parts = CAT.parts.iter().map(|p| &p.id).chain(CAT.blades.iter().map(|b| &b.id)).chain(CAT.thrown.iter().map(|t| &t.id));
        let pieces = CAT.armour.sets.iter().flat_map(|s| s.pieces.iter().map(|p| Piece::new(s.maker, s.weight, p.slot).id()));
        let all = CAT.guns.iter().map(|g| &g.id).chain(parts).cloned().chain(pieces).chain(["dressing".into(), "supplies".into()]);
        for id in all {
            let a = about(&id);
            assert!(a["litres"].as_f64().unwrap() > 0.0 && a["weight_kg"].as_f64().unwrap() > 0.0 && !a["name"].as_str().unwrap().is_empty(), "{id}: {a}");
        }
        assert_eq!((about("nonsense"), rounds("Mm1", 3)), (json!({}), json!({})));
        for g in &CAT.guns {
            assert!(rounds(&format!("{:?}", g.ammo), g.capacity)["magazine_l"].as_f64().unwrap() > 0.0);
        }
    }

    #[test]
    fn a_part_at_the_bench_shows_the_change_and_what_comes_off() {
        let b = bench("ostrell_p9", vec!["muzzle_hider".into()], 1, 500, "muzzle_hush34", "");
        assert_eq!(b["off"], "muzzle_hider");
        assert_eq!(line(&b, "Noise")["better"], true);
        assert_eq!(line(&b, "Weight")["better"], false);
        let bare = bench("ostrell_p9", vec!["muzzle_hider".into()], 1, 500, "", "muzzle");
        assert_eq!((&bare["off"], &bare["parts"]), (&json!("muzzle_hider"), &json!([])));
        assert!(!bench("ostrell_p9", vec![], 1, 500, "nonsense", "")["why"].as_str().unwrap().is_empty());
        assert_eq!(bench("nonsense", vec![], 1, 500, "", ""), json!({}));
        let all = |parts: &[&str]| build("ostrell_p9", vec!["muzzle_hider".into()], parts.iter().map(|p| p.to_string()).collect(), 1, 500);
        assert_eq!(all(&["muzzle_hush34"])["lines"], b["lines"], "the same change, all at once");
        assert_eq!(all(&["muzzle_hider", "muzzle_hush34"]), json!({}), "two in one place");
        // One made from the best material, against one from a shop.
        let made = |quality| line(&bench("ostrell_p9", vec![], 1, quality, "", ""), "Accuracy")["before"].as_f64().unwrap();
        assert!(made(1000) > made(500) && made(500) > made(0));
    }

    #[test]
    fn scripts_can_read_the_clothes() {
        let all = clothes();
        let tee = all["items"].as_array().unwrap().iter().find(|i| i["id"] == "tee").unwrap();
        assert_eq!((&tee["kind"], tee["colours"][0].as_array().unwrap().len()), (&json!("shirt"), 2));
        assert_eq!((all["shops"][0]["place"].as_str(), all["free"][0].as_str()), (Some("corrin_hall"), Some("tee")));
    }
}

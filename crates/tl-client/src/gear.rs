//! What the suit locker and workbench screens show. The sums are `tl_gear::locker`, the same ones
//! the server uses to make the change, so these screens need no answer from it to preview one.

use crate::variant::{from_variant, to_dict};
use godot::prelude::*;
use serde_json::{json, Value};
use std::sync::LazyLock;
use tl_gear::{
    armour::{Piece, PieceSlot, WearError, Worn},
    catalogue::{Catalogue, GunSpec},
    gun::{Gun, GunEvent, GunInput, Round},
    locker::{change_into, change_out_of, compare_suits, part_in},
    made::Made,
    range::{group, Range},
    stats::{compare, Bar, FitError},
};

static CAT: LazyLock<Catalogue> = LazyLock::new(Catalogue::builtin);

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

    /// Every part this gun can take, in the order of the catalogue.
    #[func]
    fn parts_for(gun: GString) -> PackedStringArray {
        let Some(g) = CAT.gun(&gun.to_string()) else { return PackedStringArray::new() };
        CAT.parts.iter().filter(|p| tl_gear::stats::can_fit(g, p).is_ok()).map(|p| GString::from(&p.id)).collect()
    }
}

/// A gun at the firing range. See `tl_gear::range`.
#[derive(GodotClass)]
#[class(base = RefCounted, init)]
pub struct RangeGun {
    range: Option<Range>,
}

#[godot_api]
impl RangeGun {
    /// False when there is no such gun, or these parts do not fit it.
    #[func]
    fn load(&mut self, gun: GString, parts: PackedStringArray, seed: i64, quality: i64) -> bool {
        let parts: Vec<_> = parts.as_slice().iter().map(|p| p.to_string()).collect();
        self.range = Range::new(&CAT, &gun.to_string(), &parts, seed as u64).ok().map(|r| r.made(quality));
        self.range.is_some()
    }

    /// One tick. `input` holds `trigger`, `reload`, `next_mode`, `clear`, `aim` and `breath`; what is left out is off.
    #[func]
    fn step(&mut self, input: VarDictionary, dt: f64) -> VarDictionary {
        let Some(r) = &mut self.range else { return VarDictionary::new() };
        let on = |key: &str| input.get(key).is_some_and(|v| v.booleanize());
        let gun = GunInput { trigger: on("trigger"), reload: on("reload").then_some(Round::Standard), next_mode: on("next_mode"), clear: on("clear") };
        let fired = r.step(&gun, on("aim"), on("breath"), dt);
        let events: Vec<_> = fired.events.iter().map(event).collect();
        to_dict(&json!({
            "events": events, "shots": fired.shots.iter().map(|s| [s.0, s.1]).collect::<Vec<_>>(),
            "raised": r.hold.raised, "aimed": r.hold.aimed, "winded": r.hold.winded, "sway": [r.sway.0, r.sway.1],
            "cone": r.gun.cone(&r.stats, r.hold.aimed), "loaded": r.gun.loaded(), "reloading": r.gun.reloading(), "heat": r.gun.heat,
            "zoom": r.stats.zoom,
        }))
    }

    /// Metres across the furthest two of these holes at this distance. Each is degrees right and up.
    #[func]
    fn group(holes: PackedVector2Array, metres: f64) -> f64 {
        let at = |deg: f32| f64::from(deg).to_radians().tan() * metres;
        group(&holes.as_slice().iter().map(|h| (at(h.x), at(h.y))).collect::<Vec<_>>())
    }

    /// The harm one hit does this far away.
    #[func]
    fn harm_at(&self, metres: f64) -> f64 {
        self.range.as_ref().map_or(0.0, |r| r.stats.damage * r.stats.at_range(metres))
    }
}

/// `[name, value]`, as GunModel.show_event takes them.
fn event(e: &GunEvent) -> Value {
    match e {
        GunEvent::Shot { kick, .. } => json!(["Shot", kick]),
        GunEvent::LeverMoving(m) => json!(["LeverMoving", m]),
        other => {
            let name = format!("{other:?}");
            json!([name.split([' ', '(', '{']).next(), 0])
        }
    }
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
        "name": spec.name, "maker": spec.maker.name(), "kind": word(&spec.kind), "price": spec.price, "gap": 60.0 / spec.rpm.max(1.0),
        "energy": word(&spec.ammo.energy()), "modes": spec.modes.len(), "lines": lines(&compare(&before, &after)), "off": off, "why": why, "parts": now.parts,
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

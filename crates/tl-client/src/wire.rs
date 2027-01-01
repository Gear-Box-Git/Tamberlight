//! Shapes shared messages for scripts. Rust enums with data become `{"type": "Name", ...fields}`;
//! a single unnamed value is stored under `"value"`; enums without data stay plain strings.

use serde::{de::DeserializeOwned, Serialize};
use serde_json::{Map, Value};

pub fn to_script<T: Serialize>(value: &T) -> Value {
    // Item ids are 128-bit and do not fit; callers send those as text.
    flatten(serde_json::to_value(value).unwrap_or(Value::Null))
}

pub fn from_script<T: DeserializeOwned>(value: Value) -> Result<T, String> {
    serde_json::from_value(nest(value)).map_err(|e| e.to_string())
}

/// Copies the keys given in `change` over `base`, so scripts can send only what they set.
pub fn merged<T: Serialize + DeserializeOwned>(base: &T, change: Value) -> Result<T, String> {
    let mut all = serde_json::to_value(base).map_err(|e| e.to_string())?;
    merge(&mut all, nest(change));
    serde_json::from_value(all).map_err(|e| e.to_string())
}

fn merge(base: &mut Value, change: Value) {
    match (base, change) {
        (Value::Object(b), Value::Object(c)) => {
            for (k, v) in c {
                merge(b.entry(k).or_insert(Value::Null), v);
            }
        }
        (b, c) => *b = c,
    }
}

fn flatten(v: Value) -> Value {
    match v {
        Value::Array(a) => a.into_iter().map(flatten).collect(),
        Value::Object(m) => {
            let is_variant = m.len() == 1 && m.keys().all(|k| k.starts_with(|c: char| c.is_ascii_uppercase()));
            if !is_variant {
                return Value::Object(m.into_iter().map(|(k, v)| (k, flatten(v))).collect());
            }
            let (name, inner) = m.into_iter().next().expect("one entry");
            let mut out = Map::new();
            match flatten(inner) {
                // An inner enum already has its own "type", so it must not be spread out.
                Value::Object(fields) if !fields.contains_key("type") => out.extend(fields),
                other => {
                    out.insert("value".into(), other);
                }
            }
            out.insert("type".into(), name.into());
            Value::Object(out)
        }
        other => other,
    }
}

fn nest(v: Value) -> Value {
    match v {
        Value::Array(a) => a.into_iter().map(nest).collect(),
        Value::Object(m) => {
            let mut m: Map<String, Value> = m.into_iter().map(|(k, v)| (k, nest(v))).collect();
            let Some(Value::String(name)) = m.remove("type") else { return Value::Object(m) };
            if m.is_empty() {
                return Value::String(name);
            }
            let inner = if m.len() == 1 && m.contains_key("value") { m.remove("value").expect("checked") } else { Value::Object(m) };
            Value::Object(Map::from_iter([(name, inner)]))
        }
        other => other,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DVec3;
    use serde_json::json;
    use tl_core::msg::{Action, Channel, GameEvent, TowerLine};
    use tl_core::ship::PilotInput;
    use tl_core::{EntityId, FrameId, Pose};

    #[test]
    fn actions_survive_the_trip() {
        let all = [
            Action::Interact { target: EntityId(12), point: "door_ramp".into() },
            Action::LeaveSeat,
            Action::Place { pose: Pose { frame: FrameId::Interior(EntityId(3)), pos: DVec3::ONE, rot: glam::DQuat::IDENTITY }, strap: true },
            Action::Say { channel: Channel::Radio(4), text: "hello".into() },
            Action::Say { channel: Channel::Party, text: String::new() },
        ];
        for a in all {
            assert_eq!(from_script::<Action>(to_script(&a)).unwrap(), a);
        }
    }

    #[test]
    fn script_shape_is_the_documented_one() {
        let a = Action::Interact { target: EntityId(12), point: "door_ramp".into() };
        assert_eq!(to_script(&a), json!({"type": "Interact", "target": 12, "point": "door_ramp"}));
        let e = GameEvent::Tower { station: 1, line: TowerLine::Cleared { pad: 3 } };
        assert_eq!(to_script(&e), json!({"type": "Tower", "station": 1, "line": {"type": "Cleared", "pad": 3}}));
        let back = |n| to_script(&GameEvent::Back(n));
        assert_eq!(back(tl_core::msg::BackNews::Done { fee: 150 }), json!({"type": "Back", "value": {"type": "Done", "fee": 150}}));
        assert_eq!(back(tl_core::msg::BackNews::Stopped), json!({"type": "Back", "value": "Stopped"}));
        let players = vec![tl_core::msg::Present { name: "Ari".into(), hangar: Some(1) }, tl_core::msg::Present { name: "Sam".into(), hangar: None }];
        let here = GameEvent::Here { about: EntityId(9), name: "Ari".into(), change: tl_core::msg::Coming::Joined, players };
        let players = json!([{"name": "Ari", "hangar": 1}, {"name": "Sam", "hangar": null}]);
        assert_eq!(to_script(&here), json!({"type": "Here", "about": 9, "name": "Ari", "change": "Joined", "players": players}));
        assert_eq!(from_script::<Action>(json!({"type": "LeaveSeat"})).unwrap(), Action::LeaveSeat);
        assert!(from_script::<Action>(json!({"type": "Nonsense"})).is_err());
    }

    #[test]
    fn clothes_look_the_same_to_scripts_going_out_and_coming_in() {
        use tl_core::clothes::{ClothesAction, ClothesRow, Kind, Outfit, Worn};
        let outfit = Outfit { on: true, worn: [(Kind::Shirt, Worn { id: "tee".into(), colour: 2 })].into() };
        let shown = json!({"on": true, "worn": {"shirt": {"id": "tee", "colour": 2}}});
        let asks = [
            (ClothesAction::Browse { target: EntityId(7), point: "term_outfitter".into() }, json!({"type": "Browse", "target": 7, "point": "term_outfitter"})),
            (ClothesAction::Buy { target: EntityId(7), point: "term_outfitter".into(), id: "cap".into() }, json!({"type": "Buy", "target": 7, "point": "term_outfitter", "id": "cap"})),
            (ClothesAction::Wear { outfit: outfit.clone() }, json!({"type": "Wear", "outfit": shown})),
        ];
        for (ask, script) in asks {
            let script = json!({"type": "Clothes", "value": script});
            assert_eq!(to_script(&Action::Clothes(ask.clone())), script);
            assert_eq!(from_script::<Action>(script).unwrap(), Action::Clothes(ask));
        }
        let bare = json!({"type": "Clothes", "value": {"type": "Wear", "outfit": {"on": false, "worn": {}}}});
        assert_eq!(from_script::<Action>(bare).unwrap(), Action::Clothes(ClothesAction::Wear { outfit: Outfit::default() }));
        assert_eq!(to_script(&GameEvent::Clothes { who: EntityId(9), outfit }), json!({"type": "Clothes", "who": 9, "outfit": shown}));
        let row = ClothesRow { id: "cap".into(), kind: Kind::Headgear, name: "Cap".into(), line: "Shade.".into(), price: 35 };
        let wardrobe = GameEvent::Wardrobe { owned: vec!["tee".into()], rows: vec![row] };
        let rows = json!([{"id": "cap", "kind": "headgear", "name": "Cap", "line": "Shade.", "price": 35}]);
        assert_eq!(to_script(&wardrobe), json!({"type": "Wardrobe", "owned": ["tee"], "rows": rows}));
    }

    #[test]
    fn partial_input_keeps_the_rest() {
        let base = PilotInput { gear_down: true, ..Default::default() };
        let got = merged(&base, json!({"throttle": 0.5, "assists": {"autoland": true}})).unwrap();
        assert!(got.gear_down && got.assists.autoland && got.assists.limit_g);
        assert_eq!(got.throttle, 0.5);
    }
}

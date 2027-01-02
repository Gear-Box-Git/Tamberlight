//! What a script needs to draw a seam of ore and to say what it asks for. The numbers come with the game,
//! in `data/mining/seams.ron`: the server only sends how each seam is now.

use serde_json::{json, Value};
use tl_market::seams::Seams;

/// `at`, `yaw`, `tilt` and `rock` are there only for seams that are not in the place's own file.
pub fn shown(place: &str, point: &str) -> Value {
    let all = Seams::standard();
    let lode = all.lode(place, point);
    let r = &lode.rules;
    let mut v = json!({
        "name": lode.name,
        "asks": lode.asks,
        "low": r.ready.0,
        "high": r.ready.1,
        "enough": r.enough(),
        "bursts": r.bursts,
        "sweet": r.sweet(),
        "scorches": r.scorches(),
        "cools": r.cools,
        "crack_s": r.crack_s,
        "drill_warms": r.drill_warms,
        "stone": lode.stone,
        "crystal": lode.crystal,
    });
    if let Some(s) = all.at(place).iter().find(|s| s.name == point) {
        v["at"] = json!(s.at);
        v["yaw"] = s.yaw.into();
        v["tilt"] = s.tilt.into();
        v["rock"] = s.rock.into();
    }
    v
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_seam_says_where_it_is_unless_its_place_does() {
        let iron = shown("harrow_pithead", "seam_1");
        assert_eq!((&iron["name"], &iron["yaw"], &iron["at"][1]), (&json!("Hale iron"), &json!(180.0), &json!(-23.0)));
        let lamp = shown("vantry", "seam_1");
        assert_eq!((&lamp["name"], lamp.get("at")), (&json!("lampstone"), None));
        assert!(iron["enough"].as_f64() > lamp["enough"].as_f64() && lamp["enough"].as_f64() > lamp["low"].as_f64());
    }
}

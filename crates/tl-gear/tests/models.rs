//! Checks on the exported models: they face forward and carry the points the game looks for.

use std::{collections::HashMap, fs, path::PathBuf};

use tl_gear::catalogue::{Catalogue, Feed, Slot};

fn assets() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../client/assets/gear")
}

struct Model {
    /// Every node's position by name. Our exporter only rotates end markers, so adding up
    /// translations is enough.
    points: HashMap<String, [f64; 3]>,
    low: [f64; 3],
    high: [f64; 3],
    triangles: u64,
}

fn model(file: &str) -> Model {
    let bytes = fs::read(assets().join(file)).unwrap_or_else(|e| panic!("{file}: {e}"));
    let len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    let json: serde_json::Value = serde_json::from_slice(&bytes[20..20 + len]).unwrap();
    let nodes = json["nodes"].as_array().unwrap();
    let mut m = Model { points: HashMap::new(), low: [f64::MAX; 3], high: [f64::MIN; 3], triangles: 0 };
    let index = |v: &serde_json::Value| v.as_u64().map(|n| n as usize);
    let mut stack: Vec<_> =
        json["scenes"][0]["nodes"].as_array().unwrap().iter().filter_map(index).map(|n| (n, [0.0; 3])).collect();
    while let Some((i, base)) = stack.pop() {
        let at: [f64; 3] = std::array::from_fn(|k| base[k] + nodes[i]["translation"][k].as_f64().unwrap_or(0.0));
        m.points.insert(nodes[i]["name"].as_str().unwrap().to_owned(), at);
        if let Some(mesh) = index(&nodes[i]["mesh"]) {
            for surface in json["meshes"][mesh]["primitives"].as_array().unwrap() {
                let spots = &json["accessors"][index(&surface["attributes"]["POSITION"]).unwrap()];
                for k in 0..3 {
                    m.low[k] = m.low[k].min(at[k] + spots["min"][k].as_f64().unwrap());
                    m.high[k] = m.high[k].max(at[k] + spots["max"][k].as_f64().unwrap());
                }
                let corners = index(&surface["indices"]).unwrap();
                m.triangles += json["accessors"][corners]["count"].as_u64().unwrap() / 3;
            }
        }
        stack.extend(nodes[i]["children"].as_array().into_iter().flatten().filter_map(index).map(|c| (c, at)));
    }
    m
}

#[test]
fn hand_tool_faces_forward_and_has_its_points() {
    let p = model("tool/dray_hand_tool.glb").points;
    for name in ["body", "drum", "trigger", "mode_lever", "cell", "nozzle", "hand_right", "hand_left", "screen"] {
        assert!(p.contains_key(name), "missing {name}");
    }
    assert!(p["nozzle"][2] < -0.15, "the nozzle must point along -Z");
    assert!(p["screen"][2] > 0.05, "the screen faces the user");
    assert!(p["nozzle"][1] > p["hand_right"][1], "the grip hangs below");
}

fn mount(slot: Slot) -> &'static str {
    match slot {
        Slot::Sight => "mount_sight",
        Slot::Muzzle => "mount_muzzle",
        Slot::Barrel => "mount_barrel",
        Slot::Shroud => "mount_shroud",
        Slot::FrontGrip => "mount_front_grip",
        Slot::Light => "mount_light",
        Slot::Stock => "mount_stock",
        Slot::Magazine => "mount_magazine",
        Slot::Handle => "mount_handle",
    }
}

#[test]
fn every_gun_has_a_model_that_matches_its_data() {
    let mut wrong = Vec::new();
    for gun in Catalogue::builtin().guns {
        let m = model(&format!("guns/{}.glb", gun.id));
        let mut need = vec!["body", "trigger", "muzzle", "hand_right", "hand_left", "eye"];
        need.extend(gun.slots.iter().map(|s| mount(*s)));
        if gun.feed == Feed::Magazine {
            need.push("mag");
        }
        if gun.modes.len() > 1 {
            need.push("mode_lever");
        }
        for name in need {
            if !m.points.contains_key(name) {
                wrong.push(format!("{}: no {name}", gun.id));
            }
        }
        let at = |name: &str| m.points.get(name).copied().unwrap_or_default();
        let length = (m.high[2] - m.low[2]) * 1000.0;
        if (length / gun.length_mm - 1.0).abs() > 0.04 {
            wrong.push(format!("{}: {length:.0} mm long, data says {}", gun.id, gun.length_mm));
        }
        // Facing: the muzzle is the front end, the trigger is ahead of the hand, the eye behind.
        if (at("muzzle")[2] - m.low[2]).abs() > 0.06 || at("muzzle")[2] > -0.05 {
            wrong.push(format!("{}: muzzle at {:?}, front at {:.3}", gun.id, at("muzzle"), m.low[2]));
        }
        if at("eye")[2] <= at("muzzle")[2] || at("eye")[1] <= at("trigger")[1] {
            wrong.push(format!("{}: eye at {:?}", gun.id, at("eye")));
        }
        if m.triangles > 42_000 {
            wrong.push(format!("{}: {} triangles", gun.id, m.triangles));
        }
    }
    assert!(wrong.is_empty(), "\n{}", wrong.join("\n"));
}

#[test]
fn thrown_things_and_blades_have_models() {
    let cat = Catalogue::builtin();
    for t in &cat.thrown {
        let m = model(&format!("thrown/{}.glb", t.id));
        assert!((0..3).all(|k| m.high[k] - m.low[k] < 0.26), "{} is not hand sized", t.id);
    }
    for b in &cat.blades {
        let m = model(&format!("blades/{}.glb", b.id));
        assert!(m.points["tip"][2] < -0.08, "{} points forward", b.id);
    }
}

/// Magazines that are made in the game from the gun's own, so they have no file.
const RESHAPED: [&str; 3] = ["mag_short", "mag_long", "mag_twin"];

#[test]
fn every_part_has_a_model() {
    for part in Catalogue::builtin().parts {
        if RESHAPED.contains(&part.id.as_str()) {
            continue;
        }
        let m = model(&format!("parts/{}.glb", part.id));
        assert!(m.triangles < 14_000, "{}: {} triangles", part.id, m.triangles);
        let need: &[&str] = match part.slot {
            Slot::Barrel => &["root", "tube", "tip"],
            Slot::Shroud => &["root", "segment", "tip"],
            Slot::Sight => &["eye_line"],
            Slot::Light if part.id != "light_line" => &["lamp"],
            _ => &[],
        };
        for name in need {
            assert!(m.points.contains_key(*name), "{}: no {name}", part.id);
        }
    }
}

#[test]
fn every_armour_piece_has_a_model_on_the_right_part_of_the_body() {
    use tl_gear::armour::{PieceSlot, Weight};
    let mut wrong = Vec::new();
    for set in Catalogue::builtin().armour.sets {
        let maker = format!("{:?}", set.maker).to_lowercase();
        let weight = format!("{:?}", set.weight).to_lowercase();
        for piece in &set.pieces {
            let slot = format!("{:?}", piece.slot).to_lowercase();
            let name = format!("{maker}_{weight}_{slot}");
            let m = model(&format!("armour/{name}.glb"));
            let need: &[&str] = match piece.slot {
                PieceSlot::Helmet => &["head"],
                PieceSlot::Chest => &["chest", "hips"],
                PieceSlot::Arms => &["forearm_r", "forearm_l"],
                PieceSlot::Legs => &["thigh_r", "thigh_l", "shin_r", "shin_l"],
                PieceSlot::Boots => &["foot_r", "foot_l", "hand_r", "hand_l"],
                _ => &["chest"],
            };
            wrong.extend(need.iter().filter(|n| !m.points.contains_key(**n)).map(|n| format!("{name}: no {n}")));
            let upper = |side| m.points.contains_key(&format!("shoulder_{side}")[..]) || m.points.contains_key(&format!("upper_arm_{side}")[..]);
            if piece.slot == PieceSlot::Arms && !(upper("r") && upper("l")) {
                wrong.push(format!("{name}: nothing above the elbow"));
            }
            if m.triangles > 24_000 {
                wrong.push(format!("{name}: {} triangles", m.triangles));
            }
            // On the floor, on top or on the back. Powered suits are bigger all round.
            let ok = match piece.slot {
                // Soles are 22 mm thick, under a bare foot that stands at 0.
                PieceSlot::Boots => (m.low[1] + 0.022).abs() < 0.008,
                PieceSlot::Helmet => m.high[1] > 1.75 && m.high[1] < 1.95,
                PieceSlot::Pack => m.high[2] > 0.18,
                _ => true,
            };
            if !ok && set.weight != Weight::Powered {
                wrong.push(format!("{name}: from {:?} to {:?}", m.low, m.high));
            }
        }
    }
    assert!(wrong.is_empty(), "\n{}", wrong.join("\n"));
}

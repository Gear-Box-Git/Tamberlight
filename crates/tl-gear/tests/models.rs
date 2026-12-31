//! Checks on the exported models: they face forward and carry the points the game looks for.

use std::{collections::HashMap, fs, path::PathBuf};

fn assets() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../client/assets/gear")
}

/// Every node's position in the model, by name. Our exporter only rotates end markers,
/// so adding up translations is enough.
fn points(file: &str) -> HashMap<String, [f64; 3]> {
    let bytes = fs::read(assets().join(file)).unwrap_or_else(|e| panic!("{file}: {e}"));
    let len = u32::from_le_bytes(bytes[12..16].try_into().unwrap()) as usize;
    let json: serde_json::Value = serde_json::from_slice(&bytes[20..20 + len]).unwrap();
    let nodes = json["nodes"].as_array().unwrap();
    let mut out = HashMap::new();
    let mut stack: Vec<(usize, [f64; 3])> =
        json["scenes"][0]["nodes"].as_array().unwrap().iter().map(|n| (n.as_u64().unwrap() as usize, [0.0; 3])).collect();
    while let Some((i, base)) = stack.pop() {
        let at = std::array::from_fn(|k| base[k] + nodes[i]["translation"][k].as_f64().unwrap_or(0.0));
        out.insert(nodes[i]["name"].as_str().unwrap().to_owned(), at);
        for child in nodes[i]["children"].as_array().into_iter().flatten() {
            stack.push((child.as_u64().unwrap() as usize, at));
        }
    }
    out
}

#[test]
fn hand_tool_faces_forward_and_has_its_points() {
    let p = points("tool/dray_hand_tool.glb");
    for name in ["body", "drum", "trigger", "mode_lever", "cell", "nozzle", "hand_right", "hand_left", "screen"] {
        assert!(p.contains_key(name), "missing {name}");
    }
    assert!(p["nozzle"][2] < -0.15, "the nozzle must point along -Z");
    assert!(p["screen"][2] > 0.05, "the screen faces the user");
    assert!(p["nozzle"][1] > p["hand_right"][1], "the grip hangs below");
}

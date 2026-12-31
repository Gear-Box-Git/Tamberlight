//! Reads the finished models straight from the .glb files, without trusting the tool that made them.
#![allow(dead_code)]

use glam::{Mat4, Quat, Vec3, Vec4};
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::PathBuf;

pub fn root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..")
}

pub struct Joint {
    pub name: String,
    pub parent: Option<usize>,
    pub t: Vec3,
}

#[derive(Clone)]
pub struct Channel {
    pub joint: usize,
    pub path: String,
    pub keys: Vec<Vec4>,
}

pub struct Clip {
    pub times: Vec<f32>,
    pub channels: Vec<Channel>,
}

pub struct Model {
    pub name: &'static str,
    pub joints: Vec<Joint>,
    pub clips: BTreeMap<String, Clip>,
    pub manifest: Value,
    pub pos: Vec<Vec3>,
    pub skin: Vec<([usize; 4], [f32; 4])>,
    inverse: Vec<Mat4>,
}

impl Model {
    pub fn load(name: &'static str) -> Self {
        let dir = root().join("client/assets/animals");
        let raw = std::fs::read(dir.join(format!("{name}.glb"))).expect("model");
        let u32_at = |i: usize| u32::from_le_bytes(raw[i..i + 4].try_into().unwrap()) as usize;
        let jl = u32_at(12);
        let g: Value = serde_json::from_slice(&raw[20..20 + jl]).unwrap();
        let bin = &raw[28 + jl..];
        let floats = |a: &Value| -> Vec<Vec<f32>> {
            let acc = &g["accessors"][a.as_u64().unwrap() as usize];
            let v = &g["bufferViews"][acc["bufferView"].as_u64().unwrap() as usize];
            let off = v["byteOffset"].as_u64().unwrap() as usize;
            let n = match acc["type"].as_str().unwrap() {
                "SCALAR" => 1,
                "VEC2" => 2,
                "VEC3" => 3,
                "VEC4" => 4,
                _ => 16,
            };
            let byte = acc["componentType"] == 5121;
            let size = if byte { 1 } else { 4 };
            (0..acc["count"].as_u64().unwrap() as usize)
                .map(|i| {
                    (0..n)
                        .map(|k| {
                            let o = off + (i * n + k) * size;
                            if byte { bin[o] as f32 } else { f32::from_le_bytes(bin[o..o + 4].try_into().unwrap()) }
                        })
                        .collect()
                })
                .collect()
        };
        let nodes = g["nodes"].as_array().unwrap();
        let order: Vec<usize> = g["skins"][0]["joints"].as_array().unwrap().iter().map(|j| j.as_u64().unwrap() as usize).collect();
        assert!(order.iter().enumerate().all(|(i, &j)| i == j), "joints come first");
        let mut joints: Vec<Joint> = order
            .iter()
            .map(|&j| {
                assert!(nodes[j].get("rotation").is_none(), "joints rest without rotation");
                let t: Vec<f32> = nodes[j]["translation"].as_array().unwrap().iter().map(|x| x.as_f64().unwrap() as f32).collect();
                Joint { name: nodes[j]["name"].as_str().unwrap().into(), parent: None, t: Vec3::from_slice(&t) }
            })
            .collect();
        for &j in &order {
            for k in nodes[j]["children"].as_array().into_iter().flatten() {
                joints[k.as_u64().unwrap() as usize].parent = Some(j);
            }
        }
        let clips = g["animations"]
            .as_array()
            .unwrap()
            .iter()
            .map(|a| {
                let s = &a["samplers"];
                let times = floats(&s[0]["input"]).into_iter().map(|v| v[0]).collect();
                let channels = a["channels"]
                    .as_array()
                    .unwrap()
                    .iter()
                    .map(|c| Channel {
                        joint: c["target"]["node"].as_u64().unwrap() as usize,
                        path: c["target"]["path"].as_str().unwrap().into(),
                        keys: floats(&s[c["sampler"].as_u64().unwrap() as usize]["output"])
                            .into_iter()
                            .map(|v| Vec4::new(v[0], v[1], v[2], v.get(3).copied().unwrap_or(0.0)))
                            .collect(),
                    })
                    .collect();
                (a["name"].as_str().unwrap().to_string(), Clip { times, channels })
            })
            .collect();
        let at = &g["meshes"][0]["primitives"][0]["attributes"];
        let w = floats(&at["WEIGHTS_0"]);
        let skin = floats(&at["JOINTS_0"]).iter().zip(&w).map(|(j, w)| (std::array::from_fn(|k| j[k] as usize), std::array::from_fn(|k| w[k]))).collect();
        let inverse = floats(&g["skins"][0]["inverseBindMatrices"]).iter().map(|m| Mat4::from_cols_slice(m)).collect();
        let manifest = serde_json::from_str(&std::fs::read_to_string(dir.join(format!("{name}.json"))).unwrap()).unwrap();
        Model { name, joints, clips, manifest, pos: floats(&at["POSITION"]).iter().map(|v| Vec3::from_slice(v)).collect(), skin, inverse }
    }

    pub fn joint(&self, name: &str) -> usize {
        self.joints.iter().position(|j| j.name == name).unwrap_or_else(|| panic!("{}: no joint {name}", self.name))
    }

    pub fn info(&self, clip: &str) -> &Value {
        &self.manifest["clips"][clip]
    }

    /// Local rotation, position and scale of every joint on one frame.
    pub fn local(&self, clip: &str, frame: usize) -> Vec<(Quat, Vec3, Vec3)> {
        let mut l: Vec<_> = self.joints.iter().map(|j| (Quat::IDENTITY, j.t, Vec3::ONE)).collect();
        for c in &self.clips[clip].channels {
            let v = c.keys[frame];
            match c.path.as_str() {
                "rotation" => l[c.joint].0 = Quat::from_vec4(v),
                "translation" => l[c.joint].1 = v.truncate(),
                _ => l[c.joint].2 = v.truncate(),
            }
        }
        l
    }

    /// Where every joint ends up on one frame.
    pub fn pose(&self, clip: &str, frame: usize) -> Vec<Mat4> {
        let mut out: Vec<Mat4> = Vec::with_capacity(self.joints.len());
        for (j, (r, t, s)) in self.joints.iter().zip(self.local(clip, frame)) {
            let m = Mat4::from_scale_rotation_translation(s, r, t);
            out.push(j.parent.map_or(m, |p| out[p] * m));
        }
        out
    }

    pub fn frames(&self, clip: &str) -> usize {
        self.clips[clip].times.len()
    }

    /// Lowest and highest skin height on one frame, from every `step`th point.
    pub fn heights(&self, clip: &str, frame: usize, step: usize) -> (f32, f32) {
        let m: Vec<Mat4> = self.pose(clip, frame).iter().zip(&self.inverse).map(|(a, b)| *a * *b).collect();
        self.pos.iter().zip(&self.skin).step_by(step).fold((f32::MAX, f32::MIN), |(lo, hi), (p, (j, w))| {
            let y = (0..4).map(|k| m[j[k]].transform_point3(*p).y * w[k]).sum::<f32>();
            (lo.min(y), hi.max(y))
        })
    }
}

pub const NAMES: [&str; 6] = ["dune_grazer", "pack_hunter", "cave_crab", "ice_eel", "gas_drifter", "sill_giant"];

/// Runs a check on every animal and reports all the faults at once.
pub fn check(f: impl Fn(&Model, &mut Vec<String>) + Sync) {
    let faults: Vec<String> = std::thread::scope(|s| {
        let hs: Vec<_> = NAMES
            .iter()
            .map(|n| {
                let f = &f;
                s.spawn(move || {
                    let mut bad = Vec::new();
                    f(&Model::load(n), &mut bad);
                    bad.into_iter().map(|b| format!("{n}: {b}")).collect::<Vec<_>>()
                })
            })
            .collect();
        hs.into_iter().flat_map(|h| h.join().unwrap()).collect()
    });
    assert!(faults.is_empty(), "{} faults\n{}", faults.len(), faults.join("\n"));
}

pub fn num(v: &Value, k: &str) -> f32 {
    v[k].as_f64().unwrap_or(0.0) as f32
}

impl Model {
    /// Joint that owns the lowest point of the skin, for fault reports.
    pub fn lowest(&self, clip: &str, frame: usize) -> &str {
        let m: Vec<Mat4> = self.pose(clip, frame).iter().zip(&self.inverse).map(|(a, b)| *a * *b).collect();
        let y = |i: usize| (0..4).map(|k| m[self.skin[i].0[k]].transform_point3(self.pos[i]).y * self.skin[i].1[k]).sum::<f32>();
        let i = (0..self.pos.len()).min_by(|a, b| y(*a).total_cmp(&y(*b))).unwrap();
        &self.joints[self.skin[i].0[0]].name
    }
}

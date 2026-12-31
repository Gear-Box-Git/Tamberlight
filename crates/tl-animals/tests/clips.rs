//! ANI checks for the animals (requirements ANI-001 to 005, 007 and 008), on the shipped files.

mod common;
use common::{check, num};
use glam::{Quat, Vec3};
use tl_animals::{Act, Catalogue, Kind, Mind};

/// ANI-003: the nose is at -Z, left is -X, up is +Y, before any clip is played.
#[test]
fn faces_forward() {
    let ends = |n: &str| match n {
        "cave_crab" => ("claw_R", "body"),
        "ice_eel" => ("head", "back9"),
        "gas_drifter" => ("mouth", "rudder"),
        "sill_giant" => ("trunk7", "tail4"),
        _ => ("head", "tail4"),
    };
    check(|m, bad| {
        let rest: Vec<Vec3> = (0..m.joints.len())
            .map(|i| {
                let (mut p, mut j) = (Vec3::ZERO, Some(i));
                while let Some(k) = j {
                    p += m.joints[k].t;
                    j = m.joints[k].parent;
                }
                p
            })
            .collect();
        let (f, b) = ends(m.name);
        let size = num(&m.manifest, "size");
        if rest[m.joint(f)].z > rest[m.joint(b)].z - 0.3 * size {
            bad.push("faces backwards".into());
        }
        // the skin has to agree with the skeleton, not only the joints
        let centre = |j: usize| {
            let v: Vec<Vec3> = m.pos.iter().zip(&m.skin).filter(|(_, s)| s.0[0] == j).map(|(p, _)| *p).collect();
            v.iter().sum::<Vec3>() / v.len().max(1) as f32
        };
        if centre(m.joint(f)).z > centre(m.joint(b)).z {
            bad.push("skin faces backwards".into());
        }
        for (i, j) in m.joints.iter().enumerate() {
            let left = j.name.contains("_L") || j.name.starts_with("FL") || j.name.starts_with("HL") || j.name.starts_with("ML") || (m.name == "cave_crab" && j.name.starts_with('L'));
            let right = j.name.contains("_R") || j.name.starts_with("FR") || j.name.starts_with("HR") || j.name.starts_with("MR") || (m.name == "cave_crab" && j.name.starts_with('R'));
            if left && rest[i].x >= 0.0 || right && rest[i].x <= 0.0 {
                bad.push(format!("{} is on the wrong side", j.name));
            }
        }
    });
}

/// ANI-001 and 007: planted feet stay where they are on the ground, and pass back under the body.
#[test]
fn planted_feet_hold_the_ground() {
    check(|m, bad| {
        let size = num(&m.manifest, "size");
        for name in m.clips.keys() {
            let info = m.info(name);
            let Some(contacts) = info["contacts"].as_object() else { continue };
            let (v, w, side) = (num(info, "speed"), num(info, "turn"), num(info, "side"));
            let n = m.frames(name) - 1;
            let dt = m.clips[name].times[1];
            let poses: Vec<_> = (0..=n).map(|i| m.pose(name, i)).collect();
            for (leg, c) in contacts {
                let j = m.joint(c["joint"].as_str().unwrap());
                let p: Vec<f32> = c["point"].as_array().unwrap().iter().map(|x| x.as_f64().unwrap() as f32).collect();
                let at = |i: usize| poses[i % n.max(1)][j].transform_point3(Vec3::from_slice(&p));
                let (down, up) = if c["spans"].is_array() { (0.0, 1.0) } else { (num(c, "down"), num(c, "up")) };
                let stance = if up > down { up - down } else { up + 1.0 - down };
                let (mut swing_high, mut checked) = (0.0f32, 0);
                for i in 0..n {
                    let ph = |i: usize| (i as f32 / n as f32 - down).rem_euclid(1.0);
                    if stance < 1.0 && (ph(i) >= stance || ph(i) + 1.0 / n as f32 > stance) {
                        swing_high = swing_high.max(at(i).y);
                        continue;
                    }
                    let (a, b) = if c["spans"].is_array() { (poses[i][j].transform_point3(Vec3::from_slice(&p)), poses[i + 1][j].transform_point3(Vec3::from_slice(&p))) } else { (at(i), at(i + 1)) };
                    checked += 1;
                    // carry the body forward one frame: the foot must not have moved on the ground
                    let q = Quat::from_rotation_y(w * dt);
                    let moved = Quat::from_rotation_y(w * dt / 2.0) * Vec3::new(side, 0.0, -v) * dt;
                    let slide = (q * b + moved - a).length() / dt;
                    let speed = v.abs() + side.abs() + w.abs() * size * 0.3;
                    if slide > 0.02 * speed + 0.006 * size {
                        bad.push(format!("{name}: {leg} slides {slide:.3} m/s on frame {i}"));
                        break;
                    }
                    if a.y.abs() > 0.006 * size {
                        bad.push(format!("{name}: {leg} is {:.3} m off the ground on frame {i}", a.y));
                        break;
                    }
                    if v > 0.0 && (b - a).z <= 0.0 {
                        bad.push(format!("{name}: {leg} walks backwards"));
                        break;
                    }
                    if side != 0.0 && (b - a).x * side >= 0.0 {
                        bad.push(format!("{name}: {leg} sidesteps the wrong way"));
                        break;
                    }
                }
                if stance < 1.0 && swing_high < 0.01 * size {
                    bad.push(format!("{name}: {leg} drags its foot"));
                }
                if checked == 0 {
                    bad.push(format!("{name}: {leg} never lands"));
                }
            }
        }
    });
}

/// ANI-002: the swimming bend and the fin ripple run from head to tail, pushing water back.
#[test]
fn swimming_waves_run_backwards_along_the_body() {
    check(|m, bad| {
        for name in m.clips.keys() {
            let info = m.info(name);
            let Some(chain) = info["wave"].as_array() else { continue };
            let n = m.frames(name) - 1;
            let axis = |p: Vec3| if m.name == "ice_eel" { p.x } else { p.y };
            // phase of each joint's main swing, from its first harmonic
            let own = |j: usize, i: usize| {
                let pose = m.pose(name, i);
                let up = m.joints[j].parent.unwrap();
                if m.name == "ice_eel" { axis(pose[j].w_axis.truncate()) } else { axis(pose[j].transform_point3(Vec3::X) - pose[up].w_axis.truncate()) }
            };
            let phases: Vec<f32> = chain
                .iter()
                .map(|j| {
                    let j = m.joint(j.as_str().unwrap());
                    let (mut s, mut c) = (0.0, 0.0);
                    for i in 0..n {
                        let a = std::f32::consts::TAU * i as f32 / n as f32;
                        s += own(j, i) * a.sin();
                        c += own(j, i) * a.cos();
                    }
                    // x = sin(a - lag)
                    (-c).atan2(s)
                })
                .collect();
            let mut total = 0.0;
            for p in phases.windows(2) {
                let d = (p[1] - p[0] + std::f32::consts::PI).rem_euclid(std::f32::consts::TAU) - std::f32::consts::PI;
                if d < -0.12 {
                    bad.push(format!("{name}: the wave runs forwards"));
                    break;
                }
                total += d;
            }
            if total < 2.0 {
                bad.push(format!("{name}: hardly any wave ({total:.2} rad)"));
            }
            if m.name == "ice_eel" && num(info, "swim_wave") <= num(info, "speed") {
                bad.push(format!("{name}: the wave is slower than the eel, so it could not push it"));
            }
        }
    });
}

fn apart(m: &common::Model, a: (&str, usize), b: (&str, usize)) -> f32 {
    m.pose(a.0, a.1).iter().zip(m.pose(b.0, b.1)).map(|(x, y)| (x.w_axis - y.w_axis).length().max((x.x_axis - y.x_axis).length() * 0.1)).fold(0.0, f32::max)
}

/// ANI-004: loops close, and one-off clips begin and end in the poses they claim.
#[test]
fn poses_are_in_order() {
    check(|m, bad| {
        let tol = 0.006 * num(&m.manifest, "size");
        for name in m.clips.keys() {
            let (info, last) = (m.info(name), m.frames(name) - 1);
            if info["loop"] == true {
                let d = apart(m, (name, 0), (name, last));
                if d > 1e-3 {
                    bad.push(format!("{name}: loop jumps {d:.3} m"));
                }
                continue;
            }
            for (key, frame) in [("start", 0), ("end", last)] {
                let to = info[key].as_str().unwrap();
                if to == "dead" {
                    continue;
                }
                let d = apart(m, (name, frame), (to, 0));
                if d > tol {
                    bad.push(format!("{name}: {key} pose is {d:.3} m from {to}"));
                }
            }
        }
    });
}

/// ANI-007: no pops inside a clip, including across the loop.
#[test]
fn no_jumps() {
    check(|m, bad| {
        let size = num(&m.manifest, "size");
        for name in m.clips.keys() {
            let n = m.frames(name) - 1;
            let looped = m.info(name)["loop"] == true;
            let p: Vec<Vec<Vec3>> = (0..=n).map(|i| m.pose(name, i).iter().map(|x| x.w_axis.truncate()).collect()).collect();
            let top = (0..n).flat_map(|i| (0..m.joints.len()).map(move |j| (i, j))).map(|(i, j)| p[i][j].distance(p[i + 1][j])).fold(0.0, f32::max);
            for i in 0..if looped { n } else { n - 1 } {
                for (j, joint) in m.joints.iter().enumerate() {
                    let (a, b, c) = (p[i][j], p[i + 1][j], if i + 2 <= n { p[i + 2][j] } else { p[1][j] });
                    let kick = ((c - b) - (b - a)).length();
                    if kick > (top * 0.95).max(0.008 * size) && kick > 0.012 * size {
                        bad.push(format!("{name}: {} jerks {kick:.3} m at frame {i}", joint.name));
                    }
                }
            }
        }
    });
}

/// ANI-005: events happen inside the clip and in the order listed.
#[test]
fn events_are_in_order() {
    check(|m, bad| {
        for name in m.clips.keys() {
            let info = m.info(name);
            let len = num(info, "seconds");
            if (len - m.clips[name].times.last().unwrap()).abs() > 1e-3 {
                bad.push(format!("{name}: manifest length is wrong"));
            }
            let t: Vec<f32> = info["events"].as_array().into_iter().flatten().map(|e| e[1].as_f64().unwrap() as f32).collect();
            if t.iter().any(|x| *x < 0.0 || *x > len) || (info["loop"] == false && t.windows(2).any(|w| w[1] < w[0])) {
                bad.push(format!("{name}: events out of order {t:?}"));
            }
        }
    });
}

/// ANI-008: a clip that is another one played in reverse must say so.
#[test]
fn reversed_clips_are_marked() {
    check(|m, bad| {
        let shots: Vec<&String> = m.clips.keys().filter(|n| m.info(n)["loop"] == false).collect();
        for a in &shots {
            for b in &shots {
                if a >= b {
                    continue;
                }
                let (na, nb) = (m.frames(a) - 1, m.frames(b) - 1);
                let same = (0..=8).all(|k| apart(m, (a, na * k / 8), (b, nb - nb * k / 8)) < 0.02 * num(&m.manifest, "size"));
                let marked = m.info(a)["reverse_of"] == ***b || m.info(b)["reverse_of"] == ***a;
                if same && !marked {
                    bad.push(format!("{a} is {b} backwards and is not marked"));
                }
            }
        }
    });
}

/// Skin never sinks into the floor, and bodies at rest are not left hanging in the air.
#[test]
fn nothing_sinks_or_floats() {
    check(|m, bad| {
        if matches!(m.name, "ice_eel" | "gas_drifter") {
            return;
        }
        let size = num(&m.manifest, "size");
        for name in m.clips.keys() {
            let n = m.frames(name) - 1;
            for k in 0..=8 {
                let (lo, _) = m.heights(name, n * k / 8, 3);
                if lo < -0.03 * size {
                    bad.push(format!("{name}: {} sinks {:.3} m at {k}/8", m.lowest(name, n * k / 8), -lo));
                }
                if lo > 0.03 * size && !name.starts_with("run") && !name.starts_with("trot") {
                    bad.push(format!("{name}: floats {lo:.3} m at {k}/8"));
                    break;
                }
            }
        }
    });
}

/// A folded leg must not push its knee up through the back.
#[test]
fn knees_stay_under_the_hips() {
    check(|m, bad| {
        if !matches!(m.name, "dune_grazer" | "pack_hunter" | "sill_giant") {
            return;
        }
        let legs: Vec<(usize, usize)> = m.joints.iter().enumerate().filter(|(_, j)| j.name.ends_with("_lower")).map(|(i, j)| (i, j.parent.unwrap())).collect();
        for name in m.clips.keys().filter(|n| num(m.info(n), "speed") > 0.0 || num(m.info(n), "turn") != 0.0) {
            for i in 0..m.frames(name) {
                let p = m.pose(name, i);
                if let Some((k, _)) = legs.iter().find(|(k, h)| p[*k].w_axis.y > p[*h].w_axis.y) {
                    bad.push(format!("{name}: {} is above its hip on frame {i}", m.joints[*k].name));
                    break;
                }
            }
        }
    });
}

/// The server's numbers and the clips describe the same movement.
#[test]
fn behaviour_data_matches_the_clips() {
    let cat = Catalogue::load(&common::root().join("data/animals")).unwrap();
    check(|m, bad| {
        let kind = *Kind::ALL.iter().find(|k| k.file() == m.name).unwrap();
        let s = cat.get(kind);
        for g in &s.gaits {
            let straight = if m.info(&g.clip).is_object() { g.clip.clone() } else { format!("{}_right", g.clip) };
            let i = m.info(&straight);
            let v = num(i, "speed").max(num(i, "side").abs()) as f64;
            if v <= 0.0 || g.min / v < 0.5 || g.max / v > 1.7 {
                bad.push(format!("{} covers {} to {} m/s but its clip runs at {v}", g.clip, g.min, g.max));
            }
            if g.turn > 0.0 && kind != Kind::CaveCrab {
                let t = num(m.info(&format!("{}_left", g.clip)), "turn") as f64;
                if g.turn > t * 1.8 {
                    bad.push(format!("{} turns at {} but its clip only shows {t}", g.clip, g.turn));
                }
            }
        }
        for (act, len) in &s.acts {
            let clip = act.clip(kind).unwrap();
            let i = m.info(clip);
            let want = num(i, "seconds") as f64 * if *act == Act::Snap { 2.0 } else { 1.0 };
            if (want - len).abs() > 0.04 {
                bad.push(format!("{act:?} takes {len} s but {clip} takes {want}"));
            }
            if act.then().is_none() {
                bad.push(format!("{act:?} has a length but nothing after it"));
            }
        }
        let hit = |clip: &str| m.info(clip)["events"].as_array().unwrap().iter().find(|e| e[0] == "hit").unwrap()[1].as_f64().unwrap();
        let at = match &s.mind {
            Mind::Pack { bite_at, .. } => Some(("bite", *bite_at)),
            Mind::Lurker { pinch_at, .. } => Some(("pinch", *pinch_at)),
            Mind::Swimmer { bite_at, .. } => Some(("strike", *bite_at)),
            _ => None,
        };
        if let Some((clip, t)) = at {
            if (hit(clip) - t).abs() > 0.03 {
                bad.push(format!("{clip} lands at {} but the server says {t}", hit(clip)));
            }
        }
        if let Mind::Giant { steps, cycle, .. } = &s.mind {
            let c = m.info("walk")["contacts"].as_object().unwrap();
            for f in steps {
                let near = c.values().any(|x| {
                    let gap = (x["down"].as_f64().unwrap() - f.at).abs();
                    let j = m.pose("walk", (f.at * (m.frames("walk") - 1) as f64) as usize)[m.joint(x["joint"].as_str().unwrap())].w_axis;
                    gap.min(1.0 - gap) < 0.01 && (j.x as f64 - f.right).abs() < 1.5 && (-j.z as f64 - f.ahead).abs() < 5.5
                });
                if !near {
                    bad.push(format!("no foot lands at {}", f.at));
                }
            }
            if (cycle - num(m.info("walk"), "seconds") as f64).abs() > 0.05 {
                bad.push("walk cycle differs".into());
            }
        }
        for act in s.film.iter().chain([Act::Stand, Act::Hurt, Act::Dead].iter().filter(|_| s.health.is_some())) {
            let clip = act.clip(kind).unwrap();
            if !m.clips.contains_key(clip) && !(kind == Kind::CaveCrab && *act == Act::Hurt) {
                bad.push(format!("{act:?} has no clip {clip}"));
            }
        }
    });
}

//! Tears holes in a ship's model, for wrecks. A bite is a ball in the ship's own axes, and its edge is ragged.

use godot::classes::mesh::{ArrayType, PrimitiveType};
use godot::classes::ArrayMesh;
use godot::prelude::*;

/// Torn edges are this fine, metres.
const FINE: f32 = 0.16;
/// How far the edge wanders in and out, as a part of the radius.
const RAGGED: f32 = 0.7;

#[derive(Clone, Copy)]
pub struct Bite {
    pub at: Vector3,
    pub radius: f32,
}

impl Bite {
    /// Whether the hull is gone here.
    fn has(&self, p: Vector3) -> bool {
        let to = p - self.at;
        let far = to.length();
        far < self.radius * (1.0 + RAGGED * 0.5) && {
            let way = to / far.max(1e-4);
            far < self.radius * (1.0 + RAGGED * (noise(way * 1.9 + self.at) * 0.6 + noise(p * (3.0 / self.radius.sqrt()) + self.at) * 0.4 - 0.5))
        }
    }
}

fn hash(x: i32, y: i32, z: i32) -> f32 {
    let mut h = (x as u32).wrapping_mul(0x8da6_b343) ^ (y as u32).wrapping_mul(0xd816_3841) ^ (z as u32).wrapping_mul(0xcb1a_b31f);
    h = (h ^ (h >> 13)).wrapping_mul(0x5bd1_e995);
    ((h ^ (h >> 15)) & 0xffff) as f32 / 65535.0
}

/// 0 to 1, smooth.
fn noise(p: Vector3) -> f32 {
    let (fx, fy, fz) = (p.x.floor(), p.y.floor(), p.z.floor());
    let s = |t: f32| t * t * (3.0 - 2.0 * t);
    let (u, v, w) = (s(p.x - fx), s(p.y - fy), s(p.z - fz));
    let (x, y, z) = (fx as i32, fy as i32, fz as i32);
    let mix = |a: f32, b: f32, t: f32| a + (b - a) * t;
    let side = |k: i32| mix(mix(hash(x, y, z + k), hash(x + 1, y, z + k), u), mix(hash(x, y + 1, z + k), hash(x + 1, y + 1, z + k), u), v);
    mix(side(0), side(1), w)
}

/// One corner: what it is mixed from, and where it is in the ship.
#[derive(Clone, Copy)]
struct Corner {
    of: [u32; 3],
    share: [f32; 3],
    at: Vector3,
}

fn half(a: Corner, b: Corner) -> Corner {
    let share = [0, 1, 2].map(|i| (a.share[i] + b.share[i]) * 0.5);
    Corner { of: a.of, share, at: (a.at + b.at) * 0.5 }
}

/// What is left of some triangles: those kept whole, and the corners of the new small ones along the edges. None if no bite reaches them.
fn bitten(at: &[Vector3], idx: &[i32], bites: &[Bite]) -> Option<(Vec<i32>, Vec<Corner>)> {
    let (mut kept, mut new) = (Vec::with_capacity(idx.len()), Vec::new());
    for t in idx.as_chunks::<3>().0.iter() {
        let of = [0, 1, 2].map(|i| t[i] as u32);
        let p = of.map(|i| at[i as usize]);
        let mid = (p[0] + p[1] + p[2]) / 3.0;
        let reach = p.iter().map(|q| q.distance_to(mid)).fold(0.0, f32::max);
        let near: Vec<Bite> = bites.iter().filter(|b| b.at.distance_to(mid) < b.radius * (1.0 + RAGGED * 0.5) + reach).copied().collect();
        if near.is_empty() {
            kept.extend_from_slice(t);
            continue;
        }
        let before = new.len();
        let corners = [0, 1, 2].map(|i| Corner { of, share: [0, 1, 2].map(|k| f32::from(u8::from(k == i))), at: p[i] });
        if split(corners, &near, &mut new) {
            new.truncate(before);
            kept.extend_from_slice(t);
        }
    }
    (!new.is_empty() || kept.len() < idx.len()).then_some((kept, new))
}

/// Adds what is left of a triangle to `out`. True if all of it is.
fn split(c: [Corner; 3], bites: &[Bite], out: &mut Vec<Corner>) -> bool {
    let d = [0, 1, 2].map(|i| c[i].at.distance_to(c[(i + 1) % 3].at));
    let long = (0..3).max_by(|a, b| d[*a].total_cmp(&d[*b])).unwrap();
    let mid = (c[0].at + c[1].at + c[2].at) / 3.0;
    let out_of_reach = bites.iter().all(|b| b.at.distance_to(mid) > b.radius * (1.0 + RAGGED * 0.5) + d[long]);
    if d[long] < FINE || out_of_reach {
        let gone = !out_of_reach && bites.iter().any(|b| b.has(mid));
        if !gone {
            out.extend(c);
        }
        return !gone;
    }
    let (a, b, o) = (c[long], c[(long + 1) % 3], c[(long + 2) % 3]);
    let m = half(a, b);
    let first = split([a, m, o], bites, out);
    split([m, b, o], bites, out) && first
}

/// Mixes what each corner carries, `n` numbers a corner.
fn mixed(all: &[f32], n: usize, new: &[Corner]) -> Vec<f32> {
    let mut out = all.to_vec();
    if all.is_empty() {
        return out;
    }
    for c in new {
        out.extend((0..n).map(|k| (0..3).map(|i| all[c.of[i] as usize * n + k] * c.share[i]).sum::<f32>()));
    }
    out
}

/// For GDScript: `HullTear.torn(mesh, to_ship, bites)`.
#[derive(GodotClass)]
#[class(no_init)]
struct HullTear;

#[godot_api]
impl HullTear {
    /// The mesh with these balls bitten out of it: x, y, z and radius in the ship's axes. `to_ship` takes the mesh there. Null if none reaches it.
    #[func]
    fn torn(mesh: Gd<ArrayMesh>, to_ship: Transform3D, bites: PackedVector4Array) -> Option<Gd<ArrayMesh>> {
        let bites: Vec<Bite> = bites.as_slice().iter().map(|b| Bite { at: Vector3::new(b.x, b.y, b.z), radius: b.w }).collect();
        let mut out = ArrayMesh::new_gd();
        let mut torn = false;
        for s in 0..mesh.get_surface_count() {
            let mut arrays = mesh.surface_get_arrays(s);
            let verts: PackedVector3Array = arrays.at(ArrayType::VERTEX.ord() as usize).to();
            let at: Vec<Vector3> = verts.as_slice().iter().map(|v| to_ship * *v).collect();
            let idx: PackedInt32Array = arrays.at(ArrayType::INDEX.ord() as usize).try_to().unwrap_or_else(|_| (0..at.len() as i32).collect());
            if let Some((mut kept, new)) = bitten(&at, idx.as_slice(), &bites) {
                torn = true;
                kept.extend((0..new.len() as i32).map(|i| at.len() as i32 + i));
                if kept.is_empty() {
                    continue;
                }
                for t in [ArrayType::VERTEX, ArrayType::NORMAL] {
                    if let Ok(v) = arrays.at(t.ord() as usize).try_to::<PackedVector3Array>() {
                        let flat: Vec<f32> = v.as_slice().iter().flat_map(|v| [v.x, v.y, v.z]).collect();
                        let v: PackedVector3Array = mixed(&flat, 3, &new).as_chunks::<3>().0.iter().map(|v| Vector3::new(v[0], v[1], v[2])).collect();
                        arrays.set(t.ord() as usize, &v.to_variant());
                    }
                }
                for t in [ArrayType::TEX_UV, ArrayType::TEX_UV2] {
                    if let Ok(v) = arrays.at(t.ord() as usize).try_to::<PackedVector2Array>() {
                        let flat: Vec<f32> = v.as_slice().iter().flat_map(|v| [v.x, v.y]).collect();
                        let v: PackedVector2Array = mixed(&flat, 2, &new).as_chunks::<2>().0.iter().map(|v| Vector2::new(v[0], v[1])).collect();
                        arrays.set(t.ord() as usize, &v.to_variant());
                    }
                }
                if let Ok(v) = arrays.at(ArrayType::TANGENT.ord() as usize).try_to::<PackedFloat32Array>() {
                    let v: PackedFloat32Array = mixed(v.as_slice(), 4, &new).into_iter().collect();
                    arrays.set(ArrayType::TANGENT.ord() as usize, &v.to_variant());
                }
                if let Ok(v) = arrays.at(ArrayType::COLOR.ord() as usize).try_to::<PackedColorArray>() {
                    let flat: Vec<f32> = v.as_slice().iter().flat_map(|v| [v.r, v.g, v.b, v.a]).collect();
                    let v: PackedColorArray = mixed(&flat, 4, &new).as_chunks::<4>().0.iter().map(|v| Color::from_rgba(v[0], v[1], v[2], v[3])).collect();
                    arrays.set(ArrayType::COLOR.ord() as usize, &v.to_variant());
                }
                // What the mesh does not have comes as an empty list, which is not the same as none.
                for k in 0..arrays.len() {
                    let list = arrays.at(k);
                    if !list.is_nil() && list.call("is_empty", &[]).booleanize() {
                        arrays.set(k, &Variant::nil());
                    }
                }
                let idx: PackedInt32Array = kept.into_iter().collect();
                arrays.set(ArrayType::INDEX.ord() as usize, &idx.to_variant());
            }
            out.add_surface_from_arrays(PrimitiveType::TRIANGLES, &arrays);
            let last = out.get_surface_count() - 1;
            if let Some(m) = mesh.surface_get_material(s) {
                out.surface_set_material(last, &m);
            }
        }
        torn.then_some(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A plate of 10 m by 10 m.
    fn plate() -> (Vec<Vector3>, Vec<i32>) {
        (vec![Vector3::new(-5.0, 0.0, -5.0), Vector3::new(5.0, 0.0, -5.0), Vector3::new(5.0, 0.0, 5.0), Vector3::new(-5.0, 0.0, 5.0)], vec![0, 1, 2, 0, 2, 3])
    }

    fn area(c: &[Corner]) -> f32 {
        c.as_chunks::<3>().0.iter().map(|t| (t[1].at - t[0].at).cross(t[2].at - t[0].at).length() / 2.0).sum()
    }

    #[test]
    fn a_bite_takes_about_its_own_size_and_leaves_the_rest() {
        let (at, idx) = plate();
        let (kept, new) = bitten(&at, &idx, &[Bite { at: Vector3::ZERO, radius: 2.0 }]).unwrap();
        assert!(kept.is_empty());
        let gone = 100.0 - area(&new);
        assert!((8.0..17.0).contains(&gone), "{gone}");
        assert!(new.iter().all(|c| (c.share.iter().sum::<f32>() - 1.0).abs() < 1e-5));
        assert!(new.as_chunks::<3>().0.iter().all(|t| (t[0].at + t[1].at + t[2].at).length() / 3.0 > 1.5), "nothing is left in the middle");
    }

    #[test]
    fn what_no_bite_reaches_stays_as_it_was() {
        let (at, idx) = plate();
        assert!(bitten(&at, &idx, &[Bite { at: Vector3::new(0.0, 9.0, 0.0), radius: 2.0 }]).is_none());
    }
}

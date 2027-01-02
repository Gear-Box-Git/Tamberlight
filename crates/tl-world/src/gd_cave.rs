//! Caves as Godot sees them. Used by `client/world/cave.gd` and nothing else.

use crate::cave::{CaveKind, ChunkId, LEVELS};
use crate::{Chunk, World};
use glam::{DQuat, DVec3, Vec3};
use godot::builtin::{Array, Basis, Color, PackedColorArray, PackedFloat32Array, PackedInt32Array, PackedVector3Array, Quaternion, VarArray, VarDictionary, Variant, Vector3};
use godot::classes::mesh::{ArrayType, PrimitiveType};
use godot::classes::{ArrayMesh, INode3D, Material, MeshInstance3D, Node3D};
use godot::prelude::*;
use std::collections::{HashMap, HashSet};
use std::sync::{mpsc, Arc, Condvar, Mutex};
use tl_core::Pose;

/// Chunks turned into meshes per frame, so loading never causes a hitch.
const UPLOADS: usize = 4;
/// Caves further off than this are not loaded.
const SIGHT: f64 = 1_200.0;
/// How far out each finer level is used.
const FINE: [f64; LEVELS as usize - 1] = [30.0, 70.0];

fn vec(v: DVec3) -> Vector3 {
    Vector3::new(v.x as f32, v.y as f32, v.z as f32)
}
fn list(v: impl Iterator<Item = DVec3>) -> PackedVector3Array {
    v.map(vec).collect()
}

struct Queue {
    wanted: Mutex<(Vec<ChunkId>, bool)>,
    wake: Condvar,
}

/// One loaded cave: its node, and for each chunk the level shown and the mesh if it has any wall.
struct Shown {
    node: Gd<Node3D>,
    chunks: HashMap<[i16; 3], (u8, Option<Gd<MeshInstance3D>>)>,
}

/// Streams in the caves round the camera. Has its own opened world, so the ground does not change
/// until `TamberWorld.open_caves` is called too.
#[derive(GodotClass)]
#[class(base = Node3D)]
struct TamberCaves {
    base: Base<Node3D>,
    /// Sandstone, ice, flooded, lava.
    #[export]
    skins: Array<Gd<Material>>,
    world: Arc<World>,
    queue: Arc<Queue>,
    done: mpsc::Receiver<(ChunkId, Option<Chunk>)>,
    /// Kept until the first `look`. The editor makes one of these for a moment just to read its
    /// properties, and closing the library under a running thread crashes it.
    send: Option<mpsc::Sender<(ChunkId, Option<Chunk>)>>,
    threads: Vec<std::thread::JoinHandle<()>>,
    building: HashSet<ChunkId>,
    shown: HashMap<u16, Shown>,
}

#[godot_api]
impl INode3D for TamberCaves {
    fn init(base: Base<Node3D>) -> Self {
        let world = Arc::new(World::current());
        let queue = Arc::new(Queue { wanted: Mutex::new((Vec::new(), false)), wake: Condvar::new() });
        let (send, done) = mpsc::channel();
        Self { base, skins: Array::new(), world, queue, done, send: Some(send), threads: Vec::new(), building: HashSet::new(), shown: HashMap::new() }
    }
}

impl TamberCaves {
    fn start(&mut self) {
        let Some(send) = self.send.take() else { return };
        for _ in 0..2 {
            let (world, queue, send) = (self.world.clone(), self.queue.clone(), send.clone());
            self.threads.push(std::thread::spawn(move || {
                // Opening takes a second or so, and must not hold up a frame.
                let caves = world.open_caves();
                loop {
                    let id = {
                        let mut w = queue.wanted.lock().unwrap();
                        loop {
                            if w.1 {
                                return;
                            }
                            if let Some(id) = w.0.pop() {
                                break id;
                            }
                            w = queue.wake.wait(w).unwrap();
                        }
                    };
                    if send.send((id, caves.chunk(id))).is_err() {
                        return;
                    }
                }
            }));
        }
    }
}

impl Drop for TamberCaves {
    fn drop(&mut self) {
        if let Ok(mut w) = self.queue.wanted.lock() {
            w.1 = true;
        }
        self.queue.wake.notify_all();
        for t in self.threads.drain(..) {
            let _ = t.join();
        }
    }
}

#[godot_api]
impl TamberCaves {
    /// Call once a frame with the camera's place, as for `TamberWorld.look`. Gives `near`, the ids of
    /// loaded caves; `unfinished`; and once the camera is inside one, `cave`, `darkness`, `wind` and
    /// `under_water`.
    #[func]
    fn look(&mut self, frame: i64, x: f64, y: f64, z: f64, seconds: f64) -> VarDictionary {
        self.start();
        let mut out = VarDictionary::new();
        out.set("near", &PackedInt32Array::new());
        let world = self.world.clone();
        let Some(caves) = world.caves() else {
            out.set("unfinished", 1i64);
            return out;
        };
        for _ in 0..UPLOADS {
            let Ok((id, chunk)) = self.done.try_recv() else { break };
            self.building.remove(&id);
            let kind = caves.all()[id.cave as usize].kind;
            let mesh = chunk.map(|c| self.build(&c, kind));
            if let Some(s) = self.shown.get_mut(&id.cave) {
                if let Some(m) = &mesh {
                    s.node.add_child(m);
                }
                if let Some((_, Some(old))) = s.chunks.insert([id.x, id.y, id.z], (id.level, mesh)) {
                    old.free();
                }
            } else if let Some(m) = mesh {
                m.free();
            }
        }

        let own = u16::try_from(frame).ok().filter(|f| world.body(*f).is_some()).map(|f| world.body_pose_at(f, seconds));
        let own = own.unwrap_or(Pose { frame: tl_core::FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY });
        let here = DVec3::new(x, y, z);
        let mut near = Vec::new();
        let mut wanted: Vec<(f64, ChunkId)> = Vec::new();
        for c in caves.all() {
            // The camera in the moon's frame, then in the cave's.
            let moon = world.body_pose_at(c.on, seconds);
            let into = moon.rot.inverse() * own.rot;
            let camera = into * here + moon.rot.inverse() * (own.pos - moon.pos);
            let eye = c.local(camera);
            if eye.length() > c.reach + SIGHT {
                if let Some(s) = self.shown.remove(&c.id) {
                    s.node.free();
                }
                continue;
            }
            near.push(c.id as i32);
            if !self.shown.contains_key(&c.id) {
                let node = Node3D::new_alloc();
                self.base_mut().add_child(&node);
                self.shown.insert(c.id, Shown { node, chunks: HashMap::new() });
            }
            let shown = self.shown.get_mut(&c.id).expect("just added");
            let turn = into.inverse() * c.turn();
            let q = Quaternion::new(turn.x as f32, turn.y as f32, turn.z as f32, turn.w as f32).normalized();
            shown.node.set_transform(Transform3D::new(Basis::from_quaternion(q), vec(turn * -eye)));
            let size = c.chunk_size();
            for id in c.chunks_near(eye, f64::MAX, 0) {
                let middle = (DVec3::new(id.x as f64, id.y as f64, id.z as f64) + 0.5) * size;
                let away = (eye.distance(middle) - size * 0.7).max(0.0);
                let level = FINE.iter().filter(|f| away > **f).count() as u8;
                let have = shown.chunks.get(&[id.x, id.y, id.z]).map(|c| c.0);
                // A finer one may stay a little longer, so walking to and fro loads nothing.
                let keeps = have.is_some_and(|h| h == level || (h < level && away < FINE[h as usize] * 1.3));
                if !keeps {
                    wanted.push((away, ChunkId { level, ..id }));
                }
            }
            if c.inside(&world, eye) {
                let air = c.air(eye);
                out.set("cave", c.id as i64);
                out.set("darkness", air.darkness);
                out.set("wind", air.wind);
                out.set("under_water", air.under_water);
            }
        }
        out.set("near", &near.into_iter().collect::<PackedInt32Array>());
        out.set("unfinished", wanted.len() as i64);
        // Workers take from the end, so the closest go last.
        wanted.sort_by(|a, b| b.0.total_cmp(&a.0));
        {
            let mut q = self.queue.wanted.lock().unwrap();
            for left in q.0.drain(..) {
                self.building.remove(&left);
            }
            q.0 = wanted.into_iter().map(|w| w.1).filter(|id| !self.building.contains(id)).collect();
            self.building.extend(q.0.iter().copied());
        }
        self.queue.wake.notify_all();
        out
    }

    /// Everything fixed about a cave, in its own frame: `name`, `kind`, `mouths`, `lampstones` and
    /// `lampstone_normals`, the safety `line` with `line_normals`, `line_day` (daylight, 0 to 1) and `markers`, and for a flooded one
    /// `water_level` and `water`, a mesh.
    #[func]
    fn describe(&self, id: i64) -> VarDictionary {
        let mut out = VarDictionary::new();
        let Some(c) = self.world.caves().and_then(|c| c.all().get(id as usize)) else { return out };
        out.set("name", c.name.as_str());
        out.set("kind", c.kind as i64);
        out.set("mouths", &list(c.mouths.iter().map(|m| m.at)));
        out.set("lampstones", &list(c.lampstones.iter().map(|l| l.at)));
        out.set("lampstone_normals", &list(c.lampstones.iter().map(|l| l.out)));
        out.set("line", &list(c.line.iter().map(|a| a.at)));
        out.set("line_normals", &list(c.line.iter().map(|a| a.out)));
        out.set("line_day", &c.line.iter().map(|a| (1.0 - c.air(a.at).darkness) as f32).collect::<PackedFloat32Array>());
        out.set("markers", &c.line.iter().enumerate().filter(|(_, a)| a.marker).map(|(i, _)| i as i32).collect::<PackedInt32Array>());
        if let Some(level) = c.water {
            let (points, triangles) = c.water_mesh();
            out.set("water_level", level);
            let up = points.iter().map(|_| Vector3::UP).collect();
            out.set("water", &mesh(&list(points.into_iter()), &up, None, &triangles));
        }
        out
    }

    /// The node a loaded cave's walls hang from. Its axes are the cave's own.
    #[func]
    fn holder(&self, id: i64) -> Option<Gd<Node3D>> {
        self.shown.get(&(id as u16)).map(|s| s.node.clone())
    }

    /// Metres from the camera to the rock in a direction of this node, or `reach` if there is none nearer.
    #[func]
    fn ahead(&self, id: i64, way: Vector3, reach: f64) -> f64 {
        let (Some(c), Some(s)) = (self.world.caves().and_then(|c| c.all().get(id as usize)), self.shown.get(&(id as u16))) else { return reach };
        let t = s.node.get_transform();
        let eye = t.basis.inverse() * -t.origin;
        let way = (t.basis.inverse() * way).try_normalized().unwrap_or(Vector3::FORWARD);
        let wide = |v: Vector3| DVec3::new(v.x.into(), v.y.into(), v.z.into());
        c.wall(wide(eye), wide(way), reach).map_or(reach, |at| at.distance(wide(eye)))
    }

    /// A point in a cave's frame as x, y, z in its moon's frame, then the moon's id.
    #[func]
    fn place(&self, id: i64, x: f64, y: f64, z: f64) -> Array<f64> {
        let Some(c) = self.world.caves().and_then(|c| c.all().get(id as usize)) else { return Array::new() };
        let p = c.body(DVec3::new(x, y, z));
        [p.x, p.y, p.z, c.on as f64].into_iter().collect()
    }
}

fn mesh(points: &PackedVector3Array, normals: &PackedVector3Array, paint: Option<&PackedColorArray>, triangles: &[u32]) -> Gd<ArrayMesh> {
    // Godot wants clockwise.
    let order: PackedInt32Array = triangles.chunks(3).flat_map(|t| [t[0] as i32, t[2] as i32, t[1] as i32]).collect();
    let mut arrays = VarArray::new();
    arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
    arrays.set(ArrayType::VERTEX.ord() as usize, &points.to_variant());
    arrays.set(ArrayType::NORMAL.ord() as usize, &normals.to_variant());
    if let Some(paint) = paint {
        arrays.set(ArrayType::COLOR.ord() as usize, &paint.to_variant());
    }
    arrays.set(ArrayType::INDEX.ord() as usize, &order.to_variant());
    let mut mesh = ArrayMesh::new_gd();
    mesh.add_surface_from_arrays(PrimitiveType::TRIANGLES, &arrays);
    mesh
}

impl TamberCaves {
    fn build(&self, c: &Chunk, kind: CaveKind) -> Gd<MeshInstance3D> {
        let to = |v: &Vec3| Vector3::new(v.x, v.y, v.z);
        let paint: PackedColorArray = c.paint.iter().map(|p| Color::from_rgba(p[0], p[1], p[2], p[3])).collect();
        let mesh = mesh(&c.points.iter().map(to).collect(), &c.normals.iter().map(to).collect(), Some(&paint), &c.triangles);
        let mut node = MeshInstance3D::new_alloc();
        node.set_mesh(&mesh);
        if let Some(skin) = self.skins.get(kind as usize) {
            node.set_material_override(&skin);
        }
        node
    }
}

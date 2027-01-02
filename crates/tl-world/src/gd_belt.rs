//! The belt as Godot sees it. Used by `client/world/belt.gd` and nothing else.
//!
//! One worker finds the rocks round the camera. All of them become points, one mesh for each size;
//! those big enough on screen also become copies of a shared form; and the few large ones close by
//! are built piece by piece like the ground of a moon. The shaders pick point or copy by apparent
//! size, so the two never overlap.

use crate::belt::{Belt, RockId};
use crate::gd::{basis, vec, HALVES};
use crate::noise::smoothstep;
use crate::rock::{form_mesh, Rock, FORMS, ROCK_CELLS};
use crate::terrain::{eased, half, Before, Pace, Piece, PieceId, Settling};
use crate::{body, Environment, World};
use glam::{DQuat, DVec3};
use godot::builtin::{Aabb, Array, Color, PackedByteArray, PackedColorArray, PackedFloat32Array, PackedInt32Array, PackedVector2Array, PackedVector3Array, VarDictionary, Variant, Vector2, Vector3};
use godot::classes::geometry_instance_3d::ShadowCastingSetting;
use godot::classes::mesh::{ArrayFormat, ArrayType, PrimitiveType};
use godot::classes::multi_mesh::TransformFormat;
use godot::classes::{ArrayMesh, INode3D, MeshInstance3D, MultiMesh, MultiMeshInstance3D, Node3D, ShaderMaterial};
use godot::prelude::*;
use std::collections::{HashMap, HashSet};
use std::sync::{mpsc, Arc, Condvar, Mutex};
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_HZ};

/// Pieces turned into meshes per frame, so loading never causes a hitch.
const UPLOADS: usize = 4;
/// Each size of rock is found out to this many times its largest radius.
const REACH: f64 = 420.0;
/// A rock is a point below this apparent size (radius over distance), and a copy above it.
/// `belt.gdshader` and `belt_points.gdshader` get the same number.
const COPY: f64 = 0.0032;
/// Copies get finer triangles above each of these sizes.
const FINER: [f64; 2] = [0.016, 0.075];
const ACROSS: [usize; 3] = [4, 12, ROCK_CELLS];
/// Above this size a large rock is built from pieces.
const PIECES: f64 = 0.15;
/// Rocks built from pieces at once, and pieces kept for each.
const MOST_BUILT: usize = 4;
const KEEP: usize = 400;

/// What the finder is asked: the camera, the time, and which rocks have pieces ready.
#[derive(Clone)]
struct Ask {
    camera: DVec3,
    seconds: f64,
    ready: Vec<RockId>,
}

/// All points of one size of rock, measured from `origin`: place, radius and tone.
struct Points {
    size: usize,
    origin: DVec3,
    dots: Vec<[f32; 5]>,
}

struct Scene {
    ask: Ask,
    /// For each form and fineness, 16 numbers a copy: transform, then angle, turn rate, radius, ore.
    copies: Vec<Vec<f32>>,
    /// Large rocks that should be built from pieces.
    close: Vec<Rock>,
    /// Distance to the nearest surface.
    gap: f64,
    points: Vec<Points>,
}

#[derive(Default)]
struct Work {
    ask: Option<Ask>,
    pieces: Vec<(Rock, PieceId)>,
    quit: bool,
}

#[derive(Default)]
struct Queue {
    work: Mutex<Work>,
    wake: Condvar,
}

impl Queue {
    fn take<T>(&self, pick: impl Fn(&mut Work) -> Option<T>) -> Option<T> {
        let mut w = self.work.lock().unwrap();
        loop {
            if w.quit {
                return None;
            }
            if let Some(job) = pick(&mut w) {
                return Some(job);
            }
            w = self.wake.wait(w).unwrap();
        }
    }
}

/// Remembers the rocks of each size, and looks again once the camera has moved far enough.
struct Finder {
    belt: Arc<Belt>,
    known: Vec<(DVec3, Vec<Rock>)>,
}

impl Finder {
    fn find(&mut self, ask: Ask) -> Scene {
        let mut scene = Scene { copies: vec![Vec::new(); FORMS * ACROSS.len()], close: Vec::new(), gap: 1.0e5, points: Vec::new(), ask };
        let camera = scene.ask.camera;
        let sizes = self.belt.data().sizes.len();
        self.known.resize_with(sizes, || (DVec3::INFINITY, Vec::new()));
        for (size, (from, rocks)) in self.known.iter_mut().enumerate() {
            let reach = self.belt.data().sizes[size].most * REACH;
            if from.distance(camera) > reach * 0.08 {
                *rocks = self.belt.rocks_of_size(size, camera, reach * 1.1);
                *from = camera;
                let dots = rocks.iter().map(|r| {
                    let p = (r.centre - camera).as_vec3();
                    [p.x, p.y, p.z, r.radius as f32, (r.seed % 256) as f32 / 255.0]
                }).collect();
                scene.points.push(Points { size, origin: camera, dots });
            }
            for r in rocks.iter() {
                let to = r.centre - camera;
                let distance = to.length();
                scene.gap = scene.gap.min((distance - r.radius).max(0.0));
                let seen = r.radius / distance.max(r.radius);
                // Some to spare, since the camera moves on before the next look.
                if seen < COPY * 0.85 {
                    continue;
                }
                if r.finest() > 0 && seen > PIECES {
                    scene.close.push(*r);
                }
                if scene.ask.ready.contains(&r.id) {
                    continue;
                }
                let fine = FINER.iter().filter(|f| seen > **f).count();
                let m = glam::DMat3::from_quat(r.axis) * r.radius;
                let (x, y, z) = (m.x_axis, m.y_axis, m.z_axis);
                let angle = r.angle(scene.ask.seconds);
                scene.copies[r.form as usize * ACROSS.len() + fine].extend(
                    [x.x, y.x, z.x, to.x, x.y, y.y, z.y, to.y, x.z, y.z, z.z, to.z, angle, r.spin, r.radius, r.grade].map(|v| v as f32),
                );
            }
        }
        scene.close.sort_by(|a, b| (a.centre.distance(camera) - a.radius).total_cmp(&(b.centre.distance(camera) - b.radius)));
        scene.close.truncate(MOST_BUILT);
        scene
    }
}

struct Drawn {
    node: Gd<MeshInstance3D>,
    origin: DVec3,
    last_used: u64,
    /// How much of the coarser shape it is drawn in: see [`Settling`].
    still: f32,
}

struct Built {
    rock: Rock,
    node: Gd<Node3D>,
    pieces: HashMap<PieceId, Drawn>,
    settling: Settling,
}

/// Works out which rocks are around the camera and streams them in. Costs nothing until `look` is called.
#[derive(GodotClass)]
#[class(base = Node3D)]
struct TamberBelt {
    base: Base<Node3D>,
    #[export]
    rock_material: Option<Gd<ShaderMaterial>>,
    #[export]
    point_material: Option<Gd<ShaderMaterial>>,
    /// Higher draws finer rock further out.
    #[export]
    detail: f64,
    world: World,
    belt: Arc<Belt>,
    queue: Arc<Queue>,
    /// The shared forms, coarse to fine for each, on their way from the worker.
    forms: Option<mpsc::Receiver<Piece>>,
    scenes: Option<mpsc::Receiver<Scene>>,
    done: Option<mpsc::Receiver<(RockId, PieceId, Piece)>>,
    threads: Vec<std::thread::JoinHandle<()>>,
    building: HashSet<(RockId, PieceId)>,
    built: HashMap<RockId, Built>,
    /// The last answer, and where the copies are measured from.
    now: Option<Ask>,
    close: Vec<Rock>,
    gap: f64,
    asked: bool,
    copies: Vec<Gd<MultiMeshInstance3D>>,
    points: Vec<(Gd<MeshInstance3D>, DVec3)>,
    waiting: Vec<Points>,
    frame: u64,
    pace: Pace,
    unfinished: usize,
}

#[godot_api]
impl INode3D for TamberBelt {
    fn init(base: Base<Node3D>) -> Self {
        let world = World::current();
        Self {
            base,
            rock_material: None,
            point_material: None,
            detail: 0.75,
            belt: Arc::new(Belt::grindstone(&world)),
            world,
            queue: Arc::default(),
            forms: None,
            scenes: None,
            done: None,
            threads: Vec::new(),
            building: HashSet::new(),
            built: HashMap::new(),
            now: None,
            close: Vec::new(),
            gap: 0.0,
            asked: false,
            copies: Vec::new(),
            points: Vec::new(),
            waiting: Vec::new(),
            frame: 0,
            pace: Pace::default(),
            unfinished: 0,
        }
    }
}

impl Drop for TamberBelt {
    fn drop(&mut self) {
        if let Ok(mut w) = self.queue.work.lock() {
            w.quit = true;
        }
        self.queue.wake.notify_all();
        // The library may be closed next, and code that is still running would go with it.
        (self.forms, self.scenes, self.done) = (None, None, None);
        for t in self.threads.drain(..) {
            let _ = t.join();
        }
    }
}

fn frame_id(frame: i64) -> FrameId {
    u16::try_from(frame).map_or(FrameId::System, FrameId::Body)
}

/// Never culled as a whole: the rocks are all round the camera.
fn everywhere() -> Aabb {
    Aabb::new(Vector3::splat(-2.0e6), Vector3::splat(4.0e6))
}

fn array(p: DVec3) -> Array<f64> {
    [p.x, p.y, p.z].into_iter().collect()
}

#[godot_api]
impl TamberBelt {
    /// Call once a frame with the camera's place, as for `TamberWorld.look`.
    #[func]
    fn look(&mut self, frame: i64, x: f64, y: f64, z: f64, seconds: f64) -> VarDictionary {
        let here = Pose { frame: frame_id(frame), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
        let tick = Tick((seconds.max(0.0) * TICK_HZ as f64) as u64);
        let own = match here.frame {
            FrameId::Body(id) => self.world.body_pose_at(id, seconds),
            _ => Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY },
        };
        let camera = own.pos + own.rot * here.pos;
        let turn = own.rot.inverse();
        let mut out = VarDictionary::new();
        let zone = self.belt.zone(camera);
        out.set("richness", zone.richness);
        out.set("danger", zone.danger);
        out.set("area", self.belt.law_area(camera).unwrap_or(""));
        out.set("sun_direction", vec(turn * (self.world.body_pose_at(body::TAMBER, seconds).pos - camera).normalize_or(DVec3::Y)));
        // For the far band, in thousands of km and the ring's own axes.
        let into = self.belt.turn().inverse();
        out.set("band_basis", basis(into * own.rot));
        out.set("band_camera", vec(into * (camera - self.belt.centre()) / 1.0e6));
        // Ondra and the moons are painted on the sky, so the band has to be told what hides it.
        let (mut at, mut size) = (PackedVector3Array::new(), PackedFloat32Array::new());
        for id in [body::ONDRA, body::ORU, body::SILL, body::HALE] {
            at.push(vec(turn * (self.world.body_pose_at(id, seconds).pos - camera) / 1.0e6));
            size.push(self.world.body(id).map_or(0.0, |b| b.radius / 1.0e6) as f32);
        }
        out.set("hider_position", &at);
        out.set("hider_radius", &size);
        out.set("ondra_pole", vec(turn * self.world.body_pose_at(body::ONDRA, seconds).up()));
        // The band is lost in a bright sky.
        out.set("clear_air", 1.0 - smoothstep(0.0, 0.05, self.world.sample(&here, tick).air_density));
        self.stream(camera, turn, seconds);
        out.set("unfinished", self.unfinished as i64);
        out
    }

    /// Rocks with some part within `reach` of a place in the system frame, for tools and scanners.
    #[func]
    fn rocks(&self, x: f64, y: f64, z: f64, reach: f64, least: f64) -> Array<VarDictionary> {
        self.belt.rocks_near(DVec3::new(x, y, z), reach, least).iter().map(|r| {
            let mut d = VarDictionary::new();
            d.set("id", r.id.0 as i64);
            d.set("at", &array(r.centre));
            d.set("radius", r.radius);
            d.set("grade", r.grade);
            d
        }).collect()
    }

    /// Distance from a rock's middle to its surface, towards a place in the system frame.
    #[func]
    fn rock_surface(&self, id: i64, x: f64, y: f64, z: f64, seconds: f64) -> f64 {
        self.belt.rock(RockId(id as u64)).map_or(0.0, |r| {
            let pose = r.pose(seconds);
            r.surface(pose.rot.inverse() * (DVec3::new(x, y, z) - pose.pos)).0
        })
    }

    /// Where Grindstone Station goes: x, y, z in the system frame.
    #[func]
    fn station(&self) -> Array<f64> {
        array(self.belt.station().0)
    }

    /// A place given from the station along belt axes (+X out from Ondra, +Y north), in the system frame.
    #[func]
    fn near_station(&self, x: f64, y: f64, z: f64) -> Array<f64> {
        array(self.belt.station().0 + self.belt.turn() * DVec3::new(x, y, z))
    }

    /// Moves a camera from the system frame to a body's, or back with `to` -1.
    #[func]
    fn convert(&self, from: i64, x: f64, y: f64, z: f64, to: i64, seconds: f64) -> Array<f64> {
        let pose = Pose { frame: frame_id(from), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
        let tick = Tick((seconds.max(0.0) * TICK_HZ as f64).round() as u64);
        array(self.world.change_frame(&pose, &Velocity::default(), frame_id(to), tick).map_or(pose.pos, |(p, _)| p.pos))
    }
}

impl TamberBelt {
    /// Starts the workers, the first time the camera nears the belt.
    fn start(&mut self) {
        let (send_form, forms) = mpsc::channel();
        let (send, scenes) = mpsc::channel();
        let (queue, mut finder) = (self.queue.clone(), Finder { belt: self.belt.clone(), known: Vec::new() });
        self.threads.push(std::thread::spawn(move || {
            for k in 0..FORMS * ACROSS.len() {
                if send_form.send(form_mesh((k / ACROSS.len()) as u8, ACROSS[k % ACROSS.len()])).is_err() {
                    return;
                }
            }
            while let Some(ask) = queue.take(|w| w.ask.take()) {
                if send.send(finder.find(ask)).is_err() {
                    return;
                }
            }
        }));
        let (send, done) = mpsc::channel();
        let threads = std::thread::available_parallelism().map_or(1, |n| n.get().saturating_sub(3).clamp(1, 3));
        for _ in 0..threads {
            let (queue, send) = (self.queue.clone(), send.clone());
            self.threads.push(std::thread::spawn(move || {
                while let Some((rock, id)) = queue.take(|w| w.pieces.pop()) {
                    if send.send((rock.id, id, rock.piece(id))).is_err() {
                        return;
                    }
                }
            }));
        }
        (self.forms, self.scenes, self.done) = (Some(forms), Some(scenes), Some(done));
        if let Some(m) = &mut self.rock_material {
            m.set_shader_parameter("smallest", &COPY.to_variant());
        }
        if let Some(m) = &mut self.point_material {
            m.set_shader_parameter("largest", &COPY.to_variant());
        }
        for _ in 0..self.belt.data().sizes.len() {
            let mut node = MeshInstance3D::new_alloc();
            node.set_custom_aabb(everywhere());
            node.set_cast_shadows_setting(ShadowCastingSetting::OFF);
            if let Some(m) = &self.point_material {
                node.set_material_override(m);
            }
            self.base_mut().add_child(&node);
            self.points.push((node, DVec3::ZERO));
        }
    }

    /// Makes the holder for copies of one form.
    fn hold(&mut self, form: &Piece) {
        let mut many = MultiMesh::new_gd();
        many.set_transform_format(TransformFormat::TRANSFORM_3D);
        many.set_use_custom_data(true);
        many.set_mesh(&self.mesh(form));
        let mut holder = MultiMeshInstance3D::new_alloc();
        holder.set_multimesh(&many);
        holder.set_custom_aabb(everywhere());
        holder.set_visible(false);
        if self.copies.len().is_multiple_of(ACROSS.len()) {
            holder.set_cast_shadows_setting(ShadowCastingSetting::OFF);
        }
        if let Some(m) = &self.rock_material {
            holder.set_material_override(m);
        }
        self.base_mut().add_child(&holder);
        self.copies.push(holder);
    }

    fn stream(&mut self, camera: DVec3, turn: DQuat, seconds: f64) {
        let near = self.belt.gap(camera) < self.belt.data().sizes.first().map_or(0.0, |s| s.most * REACH);
        self.base_mut().set_visible(near);
        if !near {
            self.unfinished = 0;
            return;
        }
        if self.scenes.is_none() {
            self.start();
        }
        if self.copies.len() < FORMS * ACROSS.len() {
            // One a frame, and nothing is drawn until all are here.
            if let Some(Ok(form)) = self.forms.as_ref().map(|f| f.try_recv()) {
                self.hold(&form);
            }
            self.unfinished = 1;
            return;
        }
        self.frame += 1;
        self.base_mut().set_transform(Transform3D::new(basis(turn), Vector3::ZERO));
        if let Some(Ok(scene)) = self.scenes.as_ref().map(|s| s.try_recv()) {
            self.show(scene);
        }
        // One size of points a frame.
        if let Some(p) = self.waiting.pop() {
            self.show_points(p);
        }
        for (node, origin) in &mut self.points {
            node.set_position(vec(*origin - camera));
        }
        let now = self.now.as_ref().map_or(camera, |n| n.camera);
        for c in &mut self.copies {
            c.set_position(vec(now - camera));
        }
        if let (Some(m), Some(n)) = (&mut self.rock_material, &self.now) {
            m.set_shader_parameter("since", &(seconds - n.seconds).to_variant());
        }
        self.unfinished = self.waiting.len() + self.asked as usize + self.now.is_none() as usize;
        let ready = self.build(camera, seconds);
        let stale = self.now.as_ref().is_none_or(|n| {
            n.camera.distance(camera) > (self.gap * 0.04).max(2.0) || n.ready != ready || (seconds - n.seconds).abs() > 600.0
        });
        if stale && !self.asked {
            self.asked = true;
            self.unfinished += 1;
            self.queue.work.lock().unwrap().ask = Some(Ask { camera, seconds, ready });
        }
        self.queue.wake.notify_all();
    }

    /// Swaps in a new set of copies, all at once so that no rock is drawn twice or not at all.
    fn show(&mut self, scene: Scene) {
        self.asked = false;
        for (holder, copies) in self.copies.iter_mut().zip(&scene.copies) {
            let count = (copies.len() / 16) as i32;
            holder.set_visible(count > 0);
            let Some(mut many) = holder.get_multimesh().filter(|_| count > 0) else { continue };
            if many.get_instance_count() != count {
                many.set_instance_count(count);
            }
            many.set_buffer(&PackedFloat32Array::from(copies.as_slice()));
        }
        for p in scene.points {
            self.waiting.retain(|w| w.size != p.size);
            self.waiting.push(p);
        }
        (self.now, self.close, self.gap) = (Some(scene.ask), scene.close, scene.gap);
    }

    fn show_points(&mut self, p: Points) {
        let mut mesh = ArrayMesh::new_gd();
        if !p.dots.is_empty() {
            let points: PackedVector3Array = p.dots.iter().map(|d| Vector3::new(d[0], d[1], d[2])).collect();
            let sizes: PackedVector2Array = p.dots.iter().map(|d| Vector2::new(d[3], d[4])).collect();
            let mut arrays = godot::builtin::VarArray::new();
            arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
            arrays.set(ArrayType::VERTEX.ord() as usize, &points.to_variant());
            arrays.set(ArrayType::TEX_UV.ord() as usize, &sizes.to_variant());
            mesh.add_surface_from_arrays(PrimitiveType::POINTS, &arrays);
        }
        let (node, origin) = &mut self.points[p.size];
        node.set_mesh(&mesh);
        node.set_instance_shader_parameter("reach", &(self.belt.data().sizes[p.size].most * REACH).to_variant());
        *origin = p.origin;
    }

    /// Loads and picks the pieces of large rocks close by. Returns the rocks that can be drawn from
    /// pieces; a rock is shown that way once the copies leave it out.
    fn build(&mut self, camera: DVec3, seconds: f64) -> Vec<RockId> {
        let frame = self.frame;
        for _ in 0..UPLOADS {
            let Some(Ok((rock, id, piece))) = self.done.as_ref().map(|d| d.try_recv()) else { break };
            self.building.remove(&(rock, id));
            let mesh = self.mesh(&piece);
            let Some(b) = self.built.get_mut(&rock) else { continue };
            let mut node = MeshInstance3D::new_alloc();
            node.set_mesh(&mesh);
            node.set_visible(false);
            if let Some(m) = &self.rock_material {
                node.set_material_override(m);
            }
            b.node.add_child(&node);
            if let Some(old) = b.pieces.insert(id, Drawn { node, origin: piece.origin, last_used: frame, still: 0.0 }) {
                old.node.free();
            }
        }
        let shown = self.now.as_ref().map_or(Vec::new(), |n| n.ready.clone());
        let gone: Vec<RockId> = self.built.keys().filter(|id| !shown.contains(id) && !self.close.iter().any(|r| r.id == **id)).copied().collect();
        for id in gone {
            if let Some(b) = self.built.remove(&id) {
                b.node.free();
            }
        }
        for rock in self.close.clone() {
            if !self.built.contains_key(&rock.id) {
                let node = Node3D::new_alloc();
                self.base_mut().add_child(&node);
                self.built.insert(rock.id, Built { rock, node, pieces: HashMap::new(), settling: Settling::default() });
            }
        }
        let mut ready = Vec::new();
        let mut wanted = Vec::new();
        let passed = self.base().get_process_delta_time();
        let step = self.pace.step(camera, passed);
        for (id, b) in &mut self.built {
            let pose = b.rock.pose(seconds);
            b.node.set_transform(Transform3D::new(basis(pose.rot), vec(pose.pos - camera)));
            b.node.set_visible(shown.contains(id));
            let eye = pose.rot.inverse() * (camera - pose.pos);
            // It settles once it is seen: until then a copy stands in for it.
            let step = step.map(|(seconds, speed)| if shown.contains(id) { (seconds, speed) } else { (0.0, 0.0) });
            let (draw, whole) = choose(&b.rock, eye, self.detail, step, &mut b.settling, &mut b.pieces, frame, &mut wanted);
            self.unfinished += if shown.contains(id) { b.settling.moving } else { 0 };
            if whole && self.close.iter().any(|r| r.id == *id) {
                ready.push(*id);
            }
            for (id, d) in &mut b.pieces {
                let still = draw.get(id);
                if d.node.is_visible() != still.is_some() {
                    d.node.set_visible(still.is_some());
                }
                if let Some(still) = still.filter(|s| **s != d.still) {
                    d.still = *still;
                    d.node.set_instance_shader_parameter("still", &still.to_variant());
                }
            }
            if b.pieces.len() > KEEP {
                let mut old: Vec<(u64, PieceId)> = b.pieces.iter().filter(|(_, d)| d.last_used + 60 < frame).map(|(id, d)| (d.last_used, *id)).collect();
                old.sort_unstable();
                for (_, id) in old.into_iter().take(b.pieces.len() - KEEP) {
                    if let Some(d) = b.pieces.remove(&id) {
                        d.node.free();
                    }
                }
            }
        }
        ready.sort_unstable();
        self.pace.all_here(wanted.is_empty() && !shown.is_empty());
        self.unfinished += wanted.len();
        let mut work = self.queue.work.lock().unwrap();
        for (rock, id) in work.pieces.drain(..) {
            self.building.remove(&(rock.id, id));
        }
        // Coarse pieces first. Workers take from the end.
        wanted.retain(|(rock, id)| !self.building.contains(&(rock.id, *id)));
        wanted.sort_by_key(|(_, id)| std::cmp::Reverse(id.depth));
        self.building.extend(wanted.iter().map(|(rock, id)| (rock.id, *id)));
        work.pieces = wanted;
        ready
    }

    fn mesh(&self, piece: &Piece) -> Gd<ArrayMesh> {
        let from = piece.origin.as_vec3();
        // Measured from the rock's middle, which is where the shader's texture sits.
        let points: PackedVector3Array = piece.points.iter().map(|p| vec((*p + from).as_dvec3())).collect();
        let normals: PackedVector3Array = piece.normals.iter().map(|n| vec(n.as_dvec3())).collect();
        let colors: PackedColorArray = piece.cover.iter().map(|c| Color::from_rgba(c[0], c[1], c[2], c[3])).collect();
        // Godot wants clockwise.
        let order: PackedInt32Array = piece.triangles.chunks(3).flat_map(|t| [t[0] as i32, t[2] as i32, t[1] as i32]).collect();
        let mut arrays = godot::builtin::VarArray::new();
        arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
        arrays.set(ArrayType::VERTEX.ord() as usize, &points.to_variant());
        arrays.set(ArrayType::NORMAL.ord() as usize, &normals.to_variant());
        arrays.set(ArrayType::COLOR.ord() as usize, &colors.to_variant());
        arrays.set(ArrayType::INDEX.ord() as usize, &order.to_variant());
        // The coarser rock that each point slides away from: the way there, its normal and its colour. See belt.gdshader.
        let mut format = ArrayFormat::from_ord(0);
        if !piece.before.is_empty() {
            let way: Vec<u8> = piece.before.iter().flat_map(|b| [b.by.x, b.by.y, b.by.z, 0.0]).flat_map(|v| half(v).to_le_bytes()).collect();
            let bytes = |of: &dyn Fn(&Before) -> [f32; 4]| piece.before.iter().flat_map(|b| of(b).map(|v| (v.clamp(0.0, 1.0) * 255.0).round() as u8)).collect::<Vec<u8>>();
            let normal = bytes(&|b| (b.normal * 0.5 + 0.5).extend(1.0).to_array());
            arrays.set(ArrayType::CUSTOM0.ord() as usize, &PackedByteArray::from(way.as_slice()).to_variant());
            arrays.set(ArrayType::CUSTOM1.ord() as usize, &PackedByteArray::from(normal.as_slice()).to_variant());
            arrays.set(ArrayType::CUSTOM2.ord() as usize, &PackedByteArray::from(bytes(&|b| b.cover).as_slice()).to_variant());
            format = ArrayFormat::from_ord(HALVES << ArrayFormat::CUSTOM0_SHIFT.ord());
        }
        let mut mesh = ArrayMesh::new_gd();
        mesh.add_surface_from_arrays_ex(PrimitiveType::TRIANGLES, &arrays).flags(format).done();
        mesh
    }
}

/// Which pieces of a rock to draw, coarse far away and fine close by, and how much each still has of the shape of the one
/// before it. A piece stands in for its children until all four are ready. The flag says whether the rock is covered all over.
#[allow(clippy::too_many_arguments)]
fn choose(rock: &Rock, eye: DVec3, detail: f64, step: Option<(f64, f64)>, settling: &mut Settling, pieces: &mut HashMap<PieceId, Drawn>, frame: u64, wanted: &mut Vec<(Rock, PieceId)>) -> (HashMap<PieceId, f32>, bool) {
    let mut place = |id: PieceId| {
        pieces.get_mut(&id).map(|d| {
            d.last_used = frame;
            d.origin
        })
    };
    let old = std::mem::take(&mut settling.split);
    settling.moving = 0;
    let (mut draw, mut stack, mut whole) = (HashMap::new(), Vec::new(), true);
    // Depth 0 looks the same as a copy, so start one finer. What takes the place of the copy comes in its shape.
    for root in PieceId::ROOTS {
        let children = root.children().map(|c| (c, place(c)));
        let missing = children.iter().filter(|c| c.1.is_none()).count();
        whole &= missing == 0;
        wanted.extend(children.iter().filter(|c| c.1.is_none()).map(|c| (*rock, c.0)));
        let now = settling.give_way(&old, root, true, 0.0, step.map(|s| (s, rock.radius))).unwrap_or(0.0);
        if missing == 0 {
            settling.split.insert(root, now);
            settling.moving += usize::from(now > 0.0);
        }
        stack.extend(children.into_iter().filter_map(|(c, at)| Some((c, at?, now))));
    }
    while let Some((id, at, still)) = stack.pop() {
        let edge = id.edge(rock.radius);
        // Round the back only the outline of its shadow counts, so coarse pieces do.
        let hidden = (eye - at).dot(at.normalize()) < -0.4 * eye.distance(at);
        let near = !hidden && id.depth < rock.finest() && at.distance(eye) - edge * 0.71 < edge * detail;
        if near || old.contains_key(&id) {
            let children = id.children().map(|c| (c, place(c)));
            let missing = children.iter().any(|c| c.1.is_none());
            if let Some(now) = settling.give_way(&old, id, near, still, step.map(|s| (s, edge * detail))).filter(|_| !missing) {
                settling.split.insert(id, now);
                settling.moving += usize::from(now > 0.0);
                stack.extend(children.into_iter().filter_map(|(c, at)| Some((c, at?, now))));
                continue;
            }
            if near {
                wanted.extend(children.iter().filter(|c| c.1.is_none()).map(|c| (*rock, c.0)));
            }
        }
        draw.insert(id, eased(still));
    }
    (draw, whole)
}

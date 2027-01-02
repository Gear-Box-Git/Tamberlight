//! The world as Godot sees it. Used by `client/world/world.gd` and nothing else.

use crate::data::Kind;
use crate::boulder::{self, Boulder, SHAPES};
use crate::coarser::{coarser, Coarser};
use crate::terrain::{Piece, PieceId, Prop, Settling, BIG_FROM, FINEST};
use crate::{body, Environment, Strike, World};
use glam::{DMat3, DQuat, DVec3, Vec3};
use godot::builtin::{Array, Basis, Color, PackedColorArray, PackedFloat32Array, PackedInt32Array, PackedVector3Array, Quaternion, VarDictionary, Variant, Vector3};
use godot::classes::geometry_instance_3d::ShadowCastingSetting;
use godot::classes::mesh::{ArrayFormat, ArrayType, PrimitiveType};
use godot::classes::multi_mesh::TransformFormat;
use godot::classes::{ArrayMesh, INode3D, Material, Mesh, MeshInstance3D, MultiMesh, MultiMeshInstance3D, Node3D};
use godot::prelude::*;
use std::collections::{HashMap, HashSet};
use std::sync::{mpsc, Arc, Condvar, Mutex};
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_HZ};

/// Pieces turned into meshes per frame, so loading never causes a hitch.
const UPLOADS: usize = 4;
/// How far off coarser ground may be, against a pixel: at 0.7, by one and a half.
const PICKY: f32 = 0.7;
/// Pieces above this depth cast no shadows. They start about 3 km off, and shadows end at 1.5 km.
const SHADOWS_FROM: u8 = 7;
/// How far off the ground may be where it only casts a shadow, metres, for each size of piece above the finest: about a
/// pixel and a half where such a piece starts, and no more than a dot of the Sun's shadow there. The finest stay as they are.
const CASTER_OFF: f32 = 0.2;
/// Stones smaller than this are gone sooner, when they are a few pixels across. Most are.
const PEBBLE: f32 = 0.18;
const PEBBLES: &str = "pebbles";
/// Stones the size of a table, which can be told from the air.
const BOULDERS: &str = "boulders";
/// Boulders bigger than a person, drawn this many times further than those.
const BIG: &str = "big";
const BIG_REACH: f32 = 2.0;
/// How far off the larger stones cast shadows, metres from the middle of their piece of ground.
const STONE_SHADOWS: f32 = 90.0;
/// Pieces kept after they stop being drawn, so turning round is free.
const KEEP: usize = 900;
/// Beyond this height a moon is only a dot in the sky shader.
const NEAR_MOON: f64 = 5.0e6;

pub(crate) fn vec(v: DVec3) -> Vector3 {
    Vector3::new(v.x as f32, v.y as f32, v.z as f32)
}
fn vec32(v: Vec3) -> Vector3 {
    Vector3::new(v.x, v.y, v.z)
}

struct Queue {
    wanted: Mutex<(u16, Vec<PieceId>, bool)>,
    wake: Condvar,
}

impl Queue {
    fn stop(&self) {
        if let Ok(mut w) = self.wanted.lock() {
            w.2 = true;
        }
        self.wake.notify_all();
    }
}

type Built = (u16, PieceId, Option<(Piece, Vec<Coarser>)>);

/// The part of a piece that throws its shadow.
const CASTER: &str = "Caster";

struct Drawn {
    node: Gd<MeshInstance3D>,
    origin: DVec3,
    last_used: u64,
    /// How much of the coarser shape it is drawn in: see [`Settling`].
    still: f32,
}

/// How far a piece's stones are drawn, from its middle. Never so near that they go from underfoot.
fn reach(small: bool, stones: f32) -> f32 {
    if small { 110.0 + 0.2 * stones } else { stones }
}

/// Threads that build ground until the queue is told to stop.
type Threads = Vec<std::thread::JoinHandle<()>>;

fn start(world: &Arc<World>) -> (Arc<Queue>, mpsc::Receiver<Built>, Threads) {
    let queue = Arc::new(Queue { wanted: Mutex::new((body::ORU, Vec::new(), false)), wake: Condvar::new() });
    let (send, done) = mpsc::channel();
    let threads = std::thread::available_parallelism().map_or(2, |n| n.get().saturating_sub(2).clamp(1, 4));
    let run = |_| {
        let (world, queue, send) = (world.clone(), queue.clone(), send.clone());
        std::thread::spawn(move || loop {
            let (on, id) = {
                let mut w = queue.wanted.lock().unwrap();
                loop {
                    if w.2 {
                        return;
                    }
                    if let Some(id) = w.1.pop() {
                        break (w.0, id);
                    }
                    w = queue.wake.wait(w).unwrap();
                }
            };
            if send.send((on, id, world.piece(on, id).map(|p| {
                let c = coarser(&p);
                (p, c)
            }))).is_err() {
                return;
            }
        })
    };
    let threads = (0..threads).map(run).collect();
    (queue, done, threads)
}

/// Works out what is around the camera and streams in the ground.
#[derive(GodotClass)]
#[class(base = Node3D)]
struct TamberWorld {
    base: Base<Node3D>,
    #[export]
    ground_material: Option<Gd<Material>>,
    #[export]
    stone_mesh: Option<Gd<Mesh>>,
    /// The same for stones too small to look at closely, with fewer corners.
    #[export]
    pebble_mesh: Option<Gd<Mesh>>,
    #[export]
    scrub_mesh: Option<Gd<Mesh>>,
    /// The same for boulders far off, a few pixels across.
    #[export]
    boulder_mesh: Option<Gd<Mesh>>,
    /// Higher draws finer ground further out.
    #[export]
    detail: f64,
    /// Each shape of big boulder, and the rough one for far off. Made with the first ground.
    big_mesh: Vec<Option<Gd<Mesh>>>,
    /// Where bases stand, as of the last frame.
    cleared: boulder::Cleared,
    /// How far off loose stones and scrub are drawn, metres.
    stones_reach: f32,
    /// The same for boulders, which only cost a few triangles each.
    boulders_reach: f32,
    world: Arc<World>,
    /// Whether `world` has outposts.
    outposts: bool,
    queue: Arc<Queue>,
    done: mpsc::Receiver<Built>,
    threads: Threads,
    building: HashSet<PieceId>,
    settling: Settling,
    /// Nothing slides: the camera has just come here.
    fresh: bool,
    /// Where the camera was last time.
    camera: DVec3,
    pieces: HashMap<PieceId, Drawn>,
    ground: u16,
    /// Pieces are placed relative to this point, which jumps now and then to keep numbers small.
    anchor: DVec3,
    frame: u64,
    unfinished: usize,
    /// How much sooner than usual pieces are drawn in full: more from high up.
    care: f32,
}

#[godot_api]
impl INode3D for TamberWorld {
    fn init(base: Base<Node3D>) -> Self {
        let outposts = crate::outposts_open();
        let world = Arc::new(World::current());
        let (queue, done, threads) = start(&world);
        Self {
            base,
            ground_material: None,
            stone_mesh: None,
            pebble_mesh: None,
            scrub_mesh: None,
            boulder_mesh: None,
            detail: 1.3,
            big_mesh: Vec::new(),
            cleared: Vec::new(),
            stones_reach: 350.0,
            boulders_reach: 1_400.0,
            world,
            outposts,
            queue,
            done,
            threads,
            building: HashSet::new(),
            settling: Settling::default(),
            fresh: true,
            camera: DVec3::ZERO,
            pieces: HashMap::new(),
            ground: body::ORU,
            anchor: DVec3::ZERO,
            frame: 0,
            unfinished: 0,
            care: 1.0,
        }
    }
}

impl Drop for TamberWorld {
    fn drop(&mut self) {
        self.queue.stop();
        // The library may be closed next, and code that is still running would go with it.
        for t in self.threads.drain(..) {
            let _ = t.join();
        }
    }
}

#[godot_api]
impl TamberWorld {
    /// Cuts holes in the ground at cave mouths. Call before the first `look`. See `cave.gd`.
    #[func]
    fn open_caves(&self) {
        self.world.open_caves();
    }

    /// Call once a frame with the camera's place. `frame` is a body id, or -1 for the system frame.
    /// Axes of everything returned are that frame's axes, measured from the camera.
    #[func]
    fn look(&mut self, frame: i64, x: f64, y: f64, z: f64, seconds: f64) -> VarDictionary {
        if self.outposts != crate::outposts_open() {
            self.reopen();
        }
        let to = u16::try_from(frame).map_or(FrameId::System, FrameId::Body);
        let here = Pose { frame: to, pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
        let tick = Tick((seconds.max(0.0) * TICK_HZ as f64) as u64);
        let own = match to {
            FrameId::Body(id) => self.world.body_pose_at(id, seconds),
            _ => Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY },
        };
        let turn = own.rot.inverse();
        // Camera to a body's centre. Exact enough for the ground because Vantry sits on Oru.
        let world = self.world.clone();
        let toward = |id: u16| turn * (world.body_pose_at(id, seconds).pos - own.pos) - here.pos;

        let mut out = VarDictionary::new();
        let sun = toward(body::TAMBER).normalize_or(DVec3::Y);
        out.set("sun_direction", vec(sun));
        out.set("sunlight", self.sunlight(sun, &toward));
        let ondra = toward(body::ONDRA);
        let ondra_pose = self.world.body_pose_at(body::ONDRA, seconds);
        let day = self.world.body(body::ONDRA).map_or(1.0, |b| b.day);
        out.set("ondra_position", vec(ondra / 1.0e6));
        out.set("ondra_pole", vec(turn * ondra_pose.up()));
        out.set("ondra_spin", (seconds % day) / day * std::f64::consts::TAU);

        let mut near = None;
        let (mut positions, mut radii, mut ids) = (PackedVector3Array::new(), PackedFloat32Array::new(), PackedInt32Array::new());
        for b in self.world.bodies().iter().filter(|b| b.kind == Kind::Moon) {
            let c = toward(b.id);
            if c.length() - b.radius < NEAR_MOON {
                near = Some((b.clone(), c));
            } else {
                positions.push(vec(c / 1.0e6));
                radii.push((b.radius / 1.0e6) as f32);
                ids.push(b.id as i32);
            }
        }
        out.set("moon_position", &positions);
        out.set("moon_radius", &radii);
        out.set("moon_id", &ids);

        self.frame += 1;
        let mut density = 0.0;
        match &near {
            Some((b, c)) => {
                let altitude = c.length() - b.radius;
                let env = self.world.sample(&here, tick);
                density = env.air_density;
                out.set("sound_speed", (1.4 * env.pressure / density.max(1e-9)).sqrt());
                out.set("planet", b.id as i64);
                out.set("planet_center", vec(*c));
                out.set("has_ground", b.ground.is_some());
                out.set("planet_radius", b.radius);
                out.set("altitude", altitude);
                let (air, g) = (b.air, b.gravity.map_or(1.0, |g| g.surface));
                out.set("air_top", air.map_or(1.0, |a| a.top));
                out.set("scale_height", air.map_or(1.0, |a| a.gas * a.temperature / g));
                // Against Oru's 1.6 kg/m³, which the shader was tuned to.
                out.set("air_thickness", air.map_or(0.0, |a| a.pressure / (a.gas * a.temperature) / 1.6));
                let into = self.world.body_pose_at(b.id, seconds).rot.inverse() * own.rot;
                let camera = into * -*c;
                let w = self.world.weather(b.id, camera, tick);
                out.set("dust", w.dust);
                let storm = self.world.nearest_storm(b.id, camera, tick);
                out.set("storm_at", vec(storm.map_or(DVec3::ZERO, |s| into.inverse() * (s.centre - camera))));
                out.set("storm_radius", storm.map_or(0.0, |s| s.radius));
                out.set("storm_top", storm.map_or(1.0, |s| s.top));
                out.set("storm_dust", storm.map_or(0.0, |s| s.dust));
                // 0 dust, 1 ice, 2 metal.
                out.set("storm_kind", storm.map_or(0, |s| s.kind as i64));
                out.set("storm_ahead", vec(storm.map_or(DVec3::X, |s| into.inverse() * s.ahead)));
                out.set("storm_rim", &storm.map_or_else(PackedFloat32Array::new, |s| PackedFloat32Array::from(&s.rim[..])));
                let mut strikes = VarArray::new();
                for s in self.world.strikes(b.id, seconds, Strike::LASTS) {
                    let at = vec(into.inverse() * (s.at - camera));
                    strikes.push(&vdict! { "id" => s.id as i64, "at" => at, "age" => s.age, "light" => s.light(), "power" => s.power, "bolt" => s.bolt }.to_variant());
                }
                out.set("strikes", &strikes);
                out.set("wind", vec(env.wind));
                if b.ground.is_some() {
                    self.stream(b.id, camera, into.inverse());
                } else {
                    self.clear();
                }
            }
            None => self.clear(),
        }
        out.set("air_density", density);
        out.set("unfinished", self.unfinished as i64);
        out
    }

    /// For the graphics settings. The ground adjusts over the next frames, without gaps.
    #[func]
    fn set_detail_level(&mut self, detail: f64, stones_reach: f64, boulders_reach: f64) {
        self.detail = detail;
        self.stones_reach = stones_reach as f32;
        self.boulders_reach = boulders_reach as f32;
        for d in self.pieces.values() {
            for child in d.node.get_children().iter_shared() {
                if let Ok(mut stones) = child.try_cast::<MultiMeshInstance3D>() {
                    let end = if stones.is_in_group(BIG) { self.boulders_reach * BIG_REACH } else if stones.is_in_group(BOULDERS) { self.boulders_reach } else { reach(stones.is_in_group(PEBBLES), self.stones_reach) };
                    stones.set_visibility_range_end(end);
                }
            }
        }
    }

    /// Adds every outpost in `data/world/sites.ron`, with level ground under each. For the labs;
    /// a game does it by itself when the server it joins has them.
    #[func]
    fn open_sites(&mut self) {
        crate::set_outposts(true);
        self.reopen();
    }

    /// The frame id of the site a scene in `client/assets/places` stands on, or -1.
    #[func]
    fn site(&self, scene: GString) -> i64 {
        self.world.site(&scene.to_string()).map_or(-1, |b| b.id as i64)
    }

    /// Where a body or station is, seen from a place: `position` from the camera and `basis`.
    /// For putting Corrin Ring or Vantry in the scene from any frame.
    #[func]
    fn place_of(&self, id: i64, frame: i64, x: f64, y: f64, z: f64, seconds: f64) -> Transform3D {
        let own = match u16::try_from(frame) {
            Ok(f) => self.world.body_pose_at(f, seconds),
            Err(_) => Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY },
        };
        let it = self.world.body_pose_at(u16::try_from(id).unwrap_or(0), seconds);
        let turn = own.rot.inverse();
        Transform3D::new(basis(turn * it.rot), vec(turn * (it.pos - own.pos) - DVec3::new(x, y, z)))
    }

    /// How a cave called `name` lies on its moon, as the building in it does: [moon, where]. Empty if there is none.
    #[func]
    fn cave_stands(&self, name: GString) -> VarArray {
        let Some((moon, pos, rot)) = crate::cave::stands(&name.to_string()) else { return VarArray::new() };
        varray![i64::from(moon), Transform3D::new(basis(rot), vec(pos))]
    }

    /// Moves a camera between frames: returns x, y, z there as full-precision numbers.
    #[func]
    fn convert(&self, from: i64, x: f64, y: f64, z: f64, to: i64, seconds: f64) -> Array<f64> {
        let id = |f: i64| u16::try_from(f).map_or(FrameId::System, FrameId::Body);
        let pose = Pose { frame: id(from), pos: DVec3::new(x, y, z), rot: DQuat::IDENTITY };
        let tick = Tick((seconds.max(0.0) * TICK_HZ as f64).round() as u64);
        let p = self.world.change_frame(&pose, &Velocity::default(), id(to), tick).map_or(pose.pos, |(p, _)| p.pos);
        [p.x, p.y, p.z].into_iter().collect()
    }

    /// When lightning next strikes on a moon within so many metres of somebody who keeps so many degrees north and east of
    /// the middle of its storm, and is at its brightest: a bolt in the open, or a glow in the cloud. For taking pictures of
    /// it. Less than nothing if it does not in a day.
    #[func]
    fn next_strike(&self, body: i64, seconds: f64, bolt: bool, north: f64, east: f64, within: f64) -> f64 {
        const DAY: f64 = 9_000.0;
        let all = self.world.strikes(body as u16, seconds + DAY, DAY);
        let near = |s: &&Strike| {
            let began = seconds + DAY - s.age;
            let mid = self.world.storm_tracks(body as u16, Tick((began * TICK_HZ as f64) as u64))[0].0;
            let (lat, lon) = (mid.y.asin().to_degrees() + north, (-mid.z).atan2(mid.x).to_degrees() + east);
            s.bolt == bolt && s.power > 0.7 && s.at.distance(crate::ground::direction(lat, lon) * s.at.length()) < within
        };
        all.iter().find(near).map_or(-1.0, |s| seconds + DAY - s.age + 0.01)
    }

    /// The way from a moon's middle to that of its first storm, in its own axes. For taking pictures of it.
    #[func]
    fn storm(&self, body: i64, seconds: f64) -> Vector3 {
        let tick = Tick((seconds.max(0.0) * TICK_HZ as f64) as u64);
        self.world.storm_tracks(body as u16, tick).first().map_or(Vector3::UP, |s| vec(s.0))
    }

    /// Ground height above datum under a point in the body's own frame.
    #[func]
    fn ground_height(&self, body: i64, x: f64, y: f64, z: f64) -> f64 {
        u16::try_from(body).ok().and_then(|b| self.world.surface(b, DVec3::new(x, y, z))).map_or(0.0, |s| s.0)
    }
}

pub(crate) fn basis(q: DQuat) -> Basis {
    Basis::from_quaternion(Quaternion::new(q.x as f32, q.y as f32, q.z as f32, q.w as f32).normalized())
}

impl TamberWorld {
    /// 1 in the open, 0 when Ondra covers the star.
    fn sunlight(&self, sun: DVec3, toward: &dyn Fn(u16) -> DVec3) -> f64 {
        let ondra = toward(body::ONDRA);
        let (reach, star) = (self.world.body(body::ONDRA).map_or(0.0, |b| b.radius), 0.009);
        let away = ondra.length().max(reach);
        let apart = sun.dot(ondra / away).clamp(-1.0, 1.0).acos();
        let size = (reach / away).asin();
        crate::noise::smoothstep(size - star, size + star, apart)
    }

    /// Draws the world as it is now, with or without outposts.
    fn reopen(&mut self) {
        self.clear();
        self.building.clear();
        self.queue.stop();
        let caves = self.world.caves.get().is_some();
        self.outposts = crate::outposts_open();
        self.world = Arc::new(World::current());
        if caves {
            self.world.open_caves();
        }
        let new;
        (self.queue, self.done, new) = start(&self.world);
        // The old ones finish what they are at and stop. They are waited for at the end.
        self.threads.extend(new);
    }

    fn clear(&mut self) {
        for (_, d) in self.pieces.drain() {
            d.node.free();
        }
        self.settling = Settling::default();
        self.fresh = true;
        self.unfinished = 0;
    }

    fn stream(&mut self, on: u16, camera: DVec3, turn: DQuat) {
        if on != self.ground {
            self.clear();
            self.building.clear();
            self.ground = on;
        }
        if (camera - self.anchor).length() > 1_500.0 {
            self.anchor = camera;
            for d in self.pieces.values_mut() {
                d.node.set_position(vec(d.origin - camera));
            }
        }
        let place = Transform3D::new(basis(turn), vec(turn * (self.anchor - camera)));
        self.base_mut().set_transform(place);

        if self.big_mesh.is_empty() && self.stone_mesh.is_some() {
            self.big_mesh = (0..=SHAPES).map(|s| big_mesh(s, if s < SHAPES { 20 } else { 7 }, &self.stone_mesh)).collect();
        }
        // Where a base has come or gone, the ground is built again. Coarser ground stands in until then.
        let cleared = boulder::cleared();
        if cleared != self.cleared {
            let changed: Vec<_> = cleared.iter().filter(|c| !self.cleared.contains(c)).chain(self.cleared.iter().filter(|c| !cleared.contains(c))).copied().collect();
            let radius = self.world.body(on).map_or(0.0, |b| b.radius);
            let stale: Vec<_> = self.pieces.iter().filter(|(id, d)| {
                id.depth >= BIG_FROM && changed.iter().any(|(moon, at, reach)| *moon == on && at.distance(d.origin) < reach + id.edge(radius))
            }).map(|(id, _)| *id).collect();
            for id in stale {
                if let Some(d) = self.pieces.remove(&id) {
                    d.node.free();
                }
            }
            self.cleared = cleared;
        }

        for _ in 0..UPLOADS {
            let Ok((body, id, piece)) = self.done.try_recv() else { break };
            if body != self.ground {
                continue;
            }
            self.building.remove(&id);
            if let Some((piece, coarser)) = piece.filter(|_| !self.pieces.contains_key(&id)) {
                let mut node = self.build(&piece, &coarser);
                node.set_position(vec(piece.origin - self.anchor));
                node.set_visible(false);
                node.set_lod_bias(self.care);
                self.base_mut().add_child(&node);
                self.pieces.insert(id, Drawn { node, origin: piece.origin, last_used: self.frame, still: 0.0 });
            }
        }

        // From high up there are few pieces and nothing but their points to show shapes and colours, and
        // the edge of a small moon has corners.
        let up = camera.length() - self.world.body(on).map_or(0.0, |b| b.radius);
        // Every point of theirs shows, too.
        let care = 1.0 + (15.0 * crate::noise::smoothstep(3_000.0, 12_000.0, up)).round() as f32;
        if care != self.care {
            self.care = care;
            for d in self.pieces.values_mut() {
                d.node.set_lod_bias(care);
            }
        }
        let detail = self.detail * (1.0 + 1.8 * crate::noise::smoothstep(4_000.0, 40_000.0, up));
        let seconds = self.base().get_process_delta_time().clamp(0.001, 0.1);
        let mut wanted = Vec::new();
        let frame = self.frame;
        let world = self.world.clone();
        let pieces = &mut self.pieces;
        let mut ready = |id: PieceId| {
            pieces.get_mut(&id).is_some_and(|d| {
                d.last_used = frame;
                true
            })
        };
        // After a jump, and until the first ground is there, it comes as it is.
        let moved = (camera - self.camera).length();
        self.camera = camera;
        self.fresh |= moved > 1_000.0;
        let step = (!self.fresh).then_some((seconds, moved / seconds));
        let draw: HashMap<PieceId, f32> = self.settling.choose(&world, on, camera, detail, step, &mut ready, &mut wanted).into_iter().collect();
        self.fresh &= !wanted.is_empty();
        for (id, d) in &mut self.pieces {
            let still = draw.get(id);
            if d.node.is_visible() != still.is_some() {
                d.node.set_visible(still.is_some());
            }
            if let Some(still) = still.filter(|s| **s != d.still) {
                d.still = *still;
                d.node.set_instance_shader_parameter("still", &still.to_variant());
                // Its shadow goes with it.
                if let Some(mut caster) = d.node.try_get_node_as::<MeshInstance3D>(CASTER) {
                    caster.set_instance_shader_parameter("still", &still.to_variant());
                }
            }
        }
        self.unfinished = wanted.len() + self.settling.moving;
        // Workers take from the end, and each keeps the one it has started.
        wanted.retain(|id| !self.building.contains(id));
        wanted.reverse();
        {
            let mut q = self.queue.wanted.lock().unwrap();
            if q.0 == on {
                for left in q.1.drain(..) {
                    self.building.remove(&left);
                }
            } else {
                q.1.clear();
            }
            // Everything handed over counts as being built until it comes back or is withdrawn.
            q.0 = on;
            q.1 = wanted.clone();
        }
        self.building.extend(wanted);
        self.queue.wake.notify_all();

        if self.pieces.len() > KEEP {
            let mut old: Vec<(u64, PieceId)> = self.pieces.iter().filter(|(_, d)| d.last_used + 60 < frame).map(|(id, d)| (d.last_used, *id)).collect();
            old.sort_unstable();
            for (_, id) in old.into_iter().take(self.pieces.len() - KEEP) {
                if let Some(d) = self.pieces.remove(&id) {
                    d.node.free();
                }
            }
        }
    }

    fn build(&self, piece: &Piece, coarser: &[Coarser]) -> Gd<MeshInstance3D> {
        let points: PackedVector3Array = piece.points.iter().map(|p| vec32(*p)).collect();
        let normals: PackedVector3Array = piece.normals.iter().map(|p| vec32(*p)).collect();
        let colors: PackedColorArray = piece.cover.iter().map(|c| Color::from_rgba(c[0], c[1], c[2], c[3])).collect();
        let custom: PackedFloat32Array = piece.texture.iter().zip(&piece.cover).flat_map(|(t, c)| [t.x, t.y, t.z, c[4]]).collect();
        // Godot wants clockwise.
        let clockwise = |all: &[u32]| all.chunks(3).flat_map(|t| [t[0] as i32, t[2] as i32, t[1] as i32]).collect::<PackedInt32Array>();
        let order = clockwise(&piece.triangles);
        let mut levels = VarDictionary::new();
        for (off, order) in coarser {
            levels.set(*off * PICKY, &clockwise(order));
        }
        let mut arrays = godot::builtin::VarArray::new();
        arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
        arrays.set(ArrayType::VERTEX.ord() as usize, &points.to_variant());
        arrays.set(ArrayType::NORMAL.ord() as usize, &normals.to_variant());
        arrays.set(ArrayType::COLOR.ord() as usize, &colors.to_variant());
        arrays.set(ArrayType::CUSTOM0.ord() as usize, &custom.to_variant());
        arrays.set(ArrayType::CUSTOM1.ord() as usize, &before(piece, 0..piece.points.len()).to_variant());
        // Custom format 0, which needs no bits: four bytes, like the colour itself.
        let was: Vec<u8> = (0..piece.points.len()).flat_map(|k| piece.before.get(k).map_or([0; 4], |b| b.cover.map(|v| (v.clamp(0.0, 1.0) * 255.0).round() as u8))).collect();
        arrays.set(ArrayType::CUSTOM2.ord() as usize, &PackedByteArray::from(was.as_slice()).to_variant());
        arrays.set(ArrayType::INDEX.ord() as usize, &order.to_variant());
        // Custom format 7 is four floats.
        let format = ArrayFormat::from_ord(7 << ArrayFormat::CUSTOM0_SHIFT.ord() | HALVES << ArrayFormat::CUSTOM1_SHIFT.ord());
        let mut mesh = ArrayMesh::new_gd();
        mesh.add_surface_from_arrays_ex(PrimitiveType::TRIANGLES, &arrays).lods(&levels).flags(format).done();
        let mut node = MeshInstance3D::new_alloc();
        node.set_mesh(&mesh);
        if let Some(m) = &self.ground_material {
            node.set_material_override(m);
        }
        // The big pieces are far beyond the reach of any shadow.
        node.set_cast_shadows_setting(ShadowCastingSetting::OFF);
        if piece.id.depth >= SHADOWS_FROM {
            let mut caster = MeshInstance3D::new_alloc();
            // A shadow is blurred enough for coarser ground. Laid as much lower as it is off, it never shades the ground it
            // stands for.
            let allowed = CASTER_OFF * f32::from(1_u16 << (FINEST - piece.id.depth));
            if let Some(from) = coarser.iter().rposition(|(off, _)| piece.id.depth < FINEST && *off <= allowed) {
                caster.set_mesh(&plain(piece, &coarser[from..]));
                caster.set_position(vec32(piece.origin.normalize().as_vec3() * -coarser[from].0));
            } else {
                caster.set_mesh(&mesh);
            }
            caster.set_cast_shadows_setting(ShadowCastingSetting::SHADOWS_ONLY);
            caster.set_lod_bias(0.35);
            caster.set_name(CASTER);
            // It slides into its shape with the ground, or the one would shade the other.
            if let Some(m) = &self.ground_material {
                caster.set_material_override(m);
            }
            node.add_child(&caster);
        }
        if piece.id.depth == FINEST {
            let stones = |scrub: bool, small: bool| piece.props.iter().filter(move |p| p.scrub == scrub && small == (!scrub && p.size < PEBBLE)).copied().collect::<Vec<_>>();
            for (scrub, small, mesh) in [(false, false, &self.stone_mesh), (false, true, &self.pebble_mesh), (true, false, &self.scrub_mesh)] {
                let Some(mut holder) = many(mesh, &stones(scrub, small)) else { continue };
                holder.set_visibility_range_end(reach(small, self.stones_reach));
                if small {
                    holder.add_to_group(PEBBLES);
                }
                node.add_child(&holder);
                if !small && !scrub {
                    self.shade(&mut holder, &stones(scrub, small));
                }
            }
        }
        // Pieces that are not at their finest are too far off for more than a rough shape.
        let mesh = if piece.id.depth == FINEST { &self.stone_mesh } else { &self.boulder_mesh };
        if let Some(mut holder) = many(mesh, &piece.boulders) {
            holder.set_visibility_range_end(self.boulders_reach);
            holder.add_to_group(BOULDERS);
            node.add_child(&holder);
            if piece.id.depth == FINEST {
                self.shade(&mut holder, &piece.boulders);
            }
        }
        self.build_big(piece, &mut node);
        node
    }

    /// The big boulders. Close by each has its own shape, and further off one rough shape is stretched to fit.
    fn build_big(&self, piece: &Piece, node: &mut Gd<MeshInstance3D>) {
        let gone = |b: &Boulder| self.cleared.iter().any(|(on, at, reach)| *on == self.ground && b.gone(*at, *reach));
        let here: Vec<_> = piece.big.iter().filter(|(b, _)| !gone(b)).collect();
        if here.is_empty() || self.big_mesh.is_empty() {
            return;
        }
        let near = piece.id.depth == FINEST;
        for shape in 0..if near { SHAPES } else { 1 } {
            let of = here.iter().filter(|(b, _)| !near || usize::from(b.shape) == shape);
            let places: Vec<_> = of.map(|(b, at)| {
                let wide = if near { DVec3::ONE } else { boulder::stretch(b.shape) };
                (DMat3::from_quat(b.rot) * DMat3::from_diagonal(wide * b.size), *at)
            }).collect();
            let Some(mut holder) = many_at(&self.big_mesh[if near { shape } else { SHAPES }], &places) else { continue };
            holder.set_visibility_range_end(self.boulders_reach * BIG_REACH);
            holder.add_to_group(BIG);
            // Big enough to throw a shadow that counts, and few.
            if near {
                holder.set_cast_shadows_setting(ShadowCastingSetting::ON);
            }
            node.add_child(&holder);
        }
    }

    /// Without a shadow a stone seems to float. A rough shape is enough for it, and only close by.
    fn shade(&self, holder: &mut Gd<MultiMeshInstance3D>, stones: &[Prop]) {
        if let Some(mut caster) = many(&self.pebble_mesh, stones) {
            caster.set_cast_shadows_setting(ShadowCastingSetting::SHADOWS_ONLY);
            caster.set_visibility_range_end(STONE_SHADOWS);
            holder.add_child(&caster);
        }
    }
}

/// The first of these with only the points it uses, and the rest for further off. For shadows.
fn plain(piece: &Piece, levels: &[Coarser]) -> Gd<ArrayMesh> {
    let mut to = vec![-1; piece.points.len()];
    let mut points = PackedVector3Array::new();
    let mut used = Vec::new();
    let mut order = |all: &[u32]| {
        // Godot wants clockwise.
        all.chunks(3).flat_map(|t| [t[0], t[2], t[1]]).map(|k| {
            let k = k as usize;
            if to[k] < 0 {
                to[k] = points.len() as i32;
                points.push(vec32(piece.points[k]));
                used.push(k);
            }
            to[k]
        }).collect::<PackedInt32Array>()
    };
    let first = order(&levels[0].1);
    let mut rest = VarDictionary::new();
    for (off, triangles) in &levels[1..] {
        rest.set(*off * PICKY, &order(triangles));
    }
    let mut arrays = godot::builtin::VarArray::new();
    arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
    arrays.set(ArrayType::VERTEX.ord() as usize, &points.to_variant());
    arrays.set(ArrayType::INDEX.ord() as usize, &first.to_variant());
    arrays.set(ArrayType::CUSTOM1.ord() as usize, &before(piece, used.into_iter()).to_variant());
    let mut mesh = ArrayMesh::new_gd();
    let format = ArrayFormat::from_ord(HALVES << ArrayFormat::CUSTOM1_SHIFT.ord());
    mesh.add_surface_from_arrays_ex(PrimitiveType::TRIANGLES, &arrays).lods(&rest).flags(format).done();
    mesh
}

/// Custom format 3 is four numbers of half the usual size.
const HALVES: u64 = 3;

/// The ground each of these points slides away from: see [`Piece::packed`].
fn before(piece: &Piece, points: impl Iterator<Item = usize>) -> PackedByteArray {
    points.flat_map(|k| piece.packed(k)).collect::<Vec<u8>>().as_slice().into()
}

/// One mesh drawn at many places in one go, without shadows. `None` if there is nothing to draw.
fn many(mesh: &Option<Gd<Mesh>>, props: &[Prop]) -> Option<Gd<MultiMeshInstance3D>> {
    let places: Vec<_> = props.iter().map(|p| {
        let side = p.up.any_orthonormal_vector();
        let (s, c) = p.turn.sin_cos();
        let x = (side * c + p.up.cross(side) * s) * p.size;
        (DMat3::from_cols(x.as_dvec3(), (p.up * p.size).as_dvec3(), x.cross(p.up).as_dvec3()), p.at)
    }).collect();
    many_at(mesh, &places)
}

fn many_at(mesh: &Option<Gd<Mesh>>, places: &[(DMat3, Vec3)]) -> Option<Gd<MultiMeshInstance3D>> {
    let mesh = mesh.as_ref().filter(|_| !places.is_empty())?;
    let buffer: PackedFloat32Array = places.iter().flat_map(|(turn, at)| {
        let [x, y, z] = [turn.x_axis, turn.y_axis, turn.z_axis].map(|a| a.as_vec3());
        [x.x, y.x, z.x, at.x, x.y, y.y, z.y, at.y, x.z, y.z, z.z, at.z]
    }).collect();
    let mut all = MultiMesh::new_gd();
    all.set_transform_format(TransformFormat::TRANSFORM_3D);
    all.set_mesh(mesh);
    all.set_instance_count(places.len() as i32);
    all.set_buffer(&buffer);
    let mut holder = MultiMeshInstance3D::new_alloc();
    holder.set_multimesh(&all);
    holder.set_cast_shadows_setting(ShadowCastingSetting::OFF);
    Some(holder)
}

/// A mesh of a big boulder, with the look of the other stones.
fn big_mesh(shape: usize, fine: usize, look: &Option<Gd<Mesh>>) -> Option<Gd<Mesh>> {
    let (points, normals) = boulder::mesh(shape as u8, fine);
    // Godot wants clockwise.
    let turned = |all: &[Vec3]| all.chunks(3).flat_map(|t| [vec32(t[0]), vec32(t[2]), vec32(t[1])]).collect::<PackedVector3Array>();
    let mut arrays = godot::builtin::VarArray::new();
    arrays.resize(ArrayType::MAX.ord() as usize, &Variant::nil());
    arrays.set(ArrayType::VERTEX.ord() as usize, &turned(&points).to_variant());
    arrays.set(ArrayType::NORMAL.ord() as usize, &turned(&normals).to_variant());
    let mut mesh = ArrayMesh::new_gd();
    mesh.add_surface_from_arrays(PrimitiveType::TRIANGLES, &arrays);
    if let Some(m) = look.as_ref().and_then(|l| l.surface_get_material(0)) {
        mesh.surface_set_material(0, &m);
    }
    Some(mesh.upcast())
}

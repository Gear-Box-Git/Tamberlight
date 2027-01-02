//! Godot node that draws a person.
//!
//! The parent node is the space they move in: a ship's inside, or a spot near the camera on a planet.
//! Give `set_motion` the person's place in that space every frame, and call `rebase` when the space
//! changes under them. Everything else (feet, hands, detail levels) follows from that.

use crate::{
    anim::{
        self, AnimInput, Animator, Blink, Bone, Doing, Down, Grasp, Grip, Gun, Hold, Hurt, Manner, Loading, Rig, Shells, Sleeve, ToolPose,
        BONES,
    },
    Ladder,
};
use glam::{DQuat, DVec3, Quat, Vec2, Vec3};
use godot::{
    classes::{
        geometry_instance_3d::{ShadowCastingSetting, VisibilityRangeFadeMode}, mesh::ArrayType, BoneAttachment3D, MeshInstance3D,
        PackedScene, PhysicsRayQueryParameters3D, ResourceLoader, Skeleton3D,
        VisibleOnScreenNotifier3D,
    },
    prelude::*,
};
use tl_core::person::Stance;

/// Detail level 1 and 2 start at these distances, metres.
const LOD_FROM: [f32; 2] = [8.0, 25.0];
/// The same for the shadows of people indoors. There is no Sun there, and a lamp's shadow is too soft to tell.
const SHADOW_LOD_FROM: [f32; 2] = [3.0, 10.0];
/// Animated less often beyond this.
const FAR: f32 = 25.0;
/// Time constant for hiding small jumps: stairs, prediction corrections, getting into a seat.
const SMOOTH: f32 = 0.09;
/// A jump longer than this is a teleport, and is shown as one.
const TELEPORT: f32 = 2.0;

struct Joint {
    parent: Option<usize>,
    /// Index in `BONES`, if the animator moves this bone.
    bone: Option<usize>,
    /// Relative to the parent bone.
    local: Transform3D,
    /// In character space.
    rest: Transform3D,
}

struct Body {
    root: Gd<Node3D>,
    skeleton: Gd<Skeleton3D>,
    /// Skeleton node in character space.
    place: Transform3D,
    /// Parents first, with each one's index in the skeleton.
    order: Vec<usize>,
    joints: Vec<Joint>,
    animator: Animator,
    parts: Vec<Part>,
    /// Middle of the front of the eyes at rest, from the head joint.
    eye: Vec3,
    head: (Vec3, Quat),
    /// What moves when the eyes shut, and which of its blend shapes does it.
    lids: Vec<(Gd<MeshInstance3D>, i32)>,
    blink: Blink,
    shut: f32,
}

struct Part {
    name: String,
    mesh: Gd<MeshInstance3D>,
    suit: bool,
    /// Detail level, 0 the finest.
    level: usize,
    /// Casts a shadow now. None if it never does.
    casts: Option<bool>,
}

#[derive(Clone, Copy)]
struct Motion {
    pos: Vector3,
    rot: Quaternion,
    vel: Vector3,
    stance: Stance,
    look_yaw: f32,
    look_pitch: f32,
}

#[derive(GodotClass)]
#[class(init, base = Node3D)]
pub struct PersonRig {
    base: Base<Node3D>,
    /// Off: nothing moves until `advance` is called.
    #[var]
    #[init(val = true)]
    auto_update: bool,
    /// Full rate even when far away or unseen.
    #[var]
    always_animate: bool,
    /// Physics layers feet can stand on.
    #[var]
    #[init(val = 1)]
    ground_mask: u32,
    /// Bodies the ground rays ignore, such as the person's own.
    #[var]
    ground_exclude: Array<Rid>,
    /// Render layers the person is drawn and lit on: whatever the place they are in uses.
    #[var(get, set = set_light_layer)]
    #[init(val = 1)]
    light_layer: u32,
    /// Casts shadows. Meshes with the meta `no_shadow` never do.
    #[var]
    #[init(val = true)]
    shadows: bool,

    body: Option<Body>,
    error: GString,
    helmet: bool,
    /// Starts of the names of suit parts that something else worn is over.
    covered: Vec<String>,
    first_person: bool,
    #[init(val = Motion { pos: Vector3::ZERO, rot: Quaternion::IDENTITY, vel: Vector3::ZERO, stance: Stance::Stand, look_yaw: 0.0, look_pitch: 0.0 })]
    motion: Motion,
    /// Where `motion.pos` was last frame, once there has been one.
    last_pos: Option<Vector3>,
    /// Shown position minus true position. Fades out.
    lag: Vector3,
    ladder: Option<Ladder>,
    #[init(val = 0.45)]
    seat_height: f32,
    astride: f32,
    floor_vel: Vector3,
    hands: [Option<Grip>; 2],
    /// Floating, and holding on to what is near.
    holding: bool,
    hold: Hold,
    tool: ToolPose,
    reading: bool,
    gun: Option<Gun>,
    down: Down,
    hurt: Hurt,
    manner: Manner,
    /// Where the hand tool and the slate go.
    mounts: Option<[Gd<Node3D>; 4]>,
    wings: Vector2,
    /// Something was put on or taken off since the forearm was measured.
    sleeve_stale: bool,
    sleeve_version: i64,
    probe: Option<Callable>,
    /// Time not yet animated.
    owed: f32,
    seen: Option<Gd<VisibleOnScreenNotifier3D>>,
}

#[godot_api]
impl INode3D for PersonRig {
    fn ready(&mut self) {
        let mut seen = VisibleOnScreenNotifier3D::new_alloc();
        seen.set_aabb(Aabb::new(
            Vector3::new(-1.0, -0.5, -1.0),
            Vector3::new(2.0, 3.0, 2.0),
        ));
        self.base_mut().add_child(&seen);
        self.seen = Some(seen);
    }

    fn process(&mut self, dt: f64) {
        if self.auto_update {
            self.advance(dt);
        }
    }
}

#[godot_api]
impl PersonRig {
    /// Own head and helmet are on this layer while in first person: the owner's camera leaves it out of
    /// its cull mask, while shadows, mirrors and everyone else's camera still have it.
    #[constant]
    pub const OWN_HEAD_LAYER: u32 = 0x80000;

    /// A foot took weight. `position` is global; `force` is 0 for a careful step, 1 for a hard landing.
    #[signal]
    fn footfall(left: bool, position: Vector3, force: f32);

    /// Loads a body and, unless `suit` is empty, a suit made for the same skeleton. `x_lod1.glb` and
    /// `x_lod2.glb` beside either are picked up. False, with `get_error()`, if the model cannot be used.
    #[func]
    pub fn set_look(&mut self, body: GString, suit: GString, helmet: bool) -> bool {
        self.helmet = helmet;
        match self.load(&body.to_string(), &suit.to_string()) {
            Ok(new) => {
                if let Some(mut old) = self.body.replace(new) {
                    old.root.queue_free();
                }
                self.error = GString::new();
                self.refresh_parts();
                self.sleeve_stale = true;
                self.pose(0.0);
                true
            }
            Err(e) => {
                godot_error!("PersonRig: {e}");
                self.error = (&e).into();
                false
            }
        }
    }

    /// Adds the meshes called `names` from a model made for this body, such as a beard or a hat, after `set_look()`.
    /// False, with `get_error()`, if it cannot be used.
    #[func]
    pub fn add_parts(&mut self, model: GString, names: PackedStringArray) -> bool {
        let names: Vec<_> = names.as_slice().iter().map(|n| n.to_string()).collect();
        let Some(body) = &mut self.body else {
            return false;
        };
        let root = body.root.clone();
        let read = read_parts(&mut body.skeleton, &root, &model.to_string(), false, &names);
        match read {
            Ok(parts) => body.parts.extend(parts),
            Err(e) => {
                self.error = (&e).into();
                return false;
            }
        }
        self.refresh_parts();
        true
    }

    #[func]
    pub fn get_error(&self) -> GString {
        self.error.clone()
    }

    #[func]
    pub fn get_light_layer(&self) -> u32 {
        self.light_layer
    }

    #[func]
    pub fn set_light_layer(&mut self, layers: u32) {
        if layers != self.light_layer {
            self.light_layer = layers;
            self.refresh_parts();
        }
    }

    /// Set to have a helmet on, and wearing something that has one: work clothes do not.
    #[func]
    pub fn has_helmet(&self) -> bool {
        let of_suit = |b: &Body| {
            b.parts
                .iter()
                .any(|p| p.suit && p.name.starts_with("helmet"))
        };
        self.helmet
            && (self.covered.iter().any(|c| c == "helmet")
                || self.body.as_ref().is_some_and(of_suit))
    }

    /// Tells the arms how wide the pack is that hangs on the back, in metres from side to side; 0 for none.
    #[func]
    pub fn set_pack_width(&mut self, width: f32) {
        if let Some(b) = &mut self.body {
            b.animator.set_pack(width * 0.5);
        }
    }

    #[func]
    pub fn set_helmet(&mut self, on: bool) {
        self.helmet = on;
        self.refresh_parts();
    }

    /// Everything in the parent's space. `basis`: -Z where the chest points, +Y up through the body.
    /// `stance` counts through `tl_core::person::Stance`. Look angles are relative to the body, left and up positive.
    #[func]
    #[allow(clippy::too_many_arguments)]
    pub fn set_motion(
        &mut self,
        position: Vector3,
        basis: Basis,
        velocity: Vector3,
        stance: i32,
        look_yaw: f32,
        look_pitch: f32,
    ) {
        use Stance::*;
        let was = self.motion.stance;
        self.motion = Motion {
            pos: position,
            rot: basis.get_quaternion(),
            vel: velocity,
            stance: *[Stand, Crouch, Fall, Climb, Swim, Float, Seated]
                .get(stance as usize)
                .unwrap_or(&Stand),
            look_yaw,
            look_pitch,
        };
        if (was == Stance::Seated) != (self.motion.stance == Stance::Seated) {
            self.refresh_parts();
        }
    }

    /// The ladder being climbed, in the parent's space. A `length` of 0 means none.
    #[func]
    pub fn set_ladder(&mut self, bottom: Vector3, up: Vector3, out: Vector3, length: f64) {
        self.ladder = (length > 0.0).then(|| Ladder {
            bottom: d3(bottom),
            up: d3(up).normalize(),
            out: d3(out).normalize(),
            length,
        });
    }

    /// How fast the floor moves in the same space as `set_motion`: a tram, not a ship's own frame.
    #[func]
    pub fn set_floor_velocity(&mut self, velocity: Vector3) {
        self.floor_vel = velocity;
    }

    /// Height of the seat above the feet; 0 is a usual one. Someone seated is placed on the floor right
    /// under their hips.
    #[func]
    pub fn set_seat(&mut self, height: f32) {
        self.seat_height = height;
    }

    /// Sits as on a horse, over something that reaches this far to each side at the knees. 0 on a chair.
    #[func]
    pub fn set_astride(&mut self, half: f32) {
        self.astride = half;
    }

    /// What each hand holds, as a `Transform3D` relative to this node, or null for a free hand.
    /// Origin: middle of the palm. -Z: where the fingers point. -Y: where the palm faces.
    #[func]
    pub fn set_hands(&mut self, left: Variant, right: Variant) {
        self.hands = [left, right].map(|v| {
            let t = v.try_to::<Transform3D>().ok()?;
            Some(Grip {
                pos: f3(t.origin),
                fingers: -f3(t.basis.col_c()).normalize(),
                palm: -f3(t.basis.col_b()).normalize(),
            })
        });
    }

    /// Floating beside something and holding on to it: the hands find it themselves.
    #[func]
    pub fn set_holding(&mut self, on: bool) {
        self.holding = on;
    }

    /// Finds the floor instead of physics rays. Called with `(from, delta)` in the parent's space;
    /// returns what `intersect_ray` does: a dictionary with `position` and `normal`, or an empty one.
    /// An empty callable goes back to physics.
    #[func]
    pub fn set_ground_probe(&mut self, probe: Callable) {
        self.probe = probe.is_valid().then_some(probe);
    }

    /// Suit parts to hide under armour, by the start of their names: `plates`, `pack`, `helmet`,
    /// `visor`, `boots`. Of the body itself also `suit_skin` and `skin_hands`. They stay hidden until this is called again with others or none.
    #[func]
    pub fn set_covered(&mut self, names: PackedStringArray) {
        self.covered = names.as_slice().iter().map(|n| n.to_string()).collect();
        self.sleeve_stale = true;
        self.refresh_parts();
    }

    /// Only for the person this client plays.
    #[func]
    pub fn set_first_person(&mut self, on: bool) {
        if self.first_person != on {
            self.first_person = on;
            self.refresh_parts();
        }
    }

    /// The parent's space has changed (boarding a ship, or the origin moved): `turn` then `shift` takes
    /// old coordinates to new. Planted feet stay where they are.
    #[func]
    pub fn rebase(&mut self, turn: Quaternion, shift: Vector3) {
        let place = |p: Vector3| turn * p + shift;
        let m = &mut self.motion;
        (m.pos, m.vel, m.rot) = (place(m.pos), turn * m.vel, (turn * m.rot).normalized());
        self.last_pos = self.last_pos.map(place);
        self.lag = turn * self.lag;
        let (dturn, dshift) = (dq(turn), d3(shift));
        if let Some(l) = &mut self.ladder {
            (l.bottom, l.up, l.out) = (dturn * l.bottom + dshift, dturn * l.up, dturn * l.out);
        }
        self.hold.rebase(dturn, dshift);
        if let Some(b) = &mut self.body {
            b.animator.rebase(dturn, dshift);
        }
        self.place_node();
    }

    /// Between the eyes, or at the right one behind a long gun, with the head's own tilt, global. A camera should take its position from here
    /// and its direction from the player's look angles.
    #[func]
    pub fn eye_transform(&self) -> Transform3D {
        let own = self.base().get_global_transform();
        let Some(b) = &self.body else {
            return own.translated_local(Vector3::new(0.0, 1.6, 0.0));
        };
        own * Transform3D::new(
            Basis::from_quaternion(gq(b.head.1)),
            g3(b.head.0 + b.head.1 * (b.eye + b.animator.eye_shift())),
        )
    }

    /// Where the player is looking, global, ignoring what the head is doing.
    #[func]
    pub fn view_basis(&self) -> Basis {
        let m = &self.motion;
        self.base().get_global_basis().orthonormalized()
            * Basis::from_axis_angle(Vector3::UP, m.look_yaw)
            * Basis::from_axis_angle(Vector3::RIGHT, m.look_pitch)
    }

    #[func]
    pub fn get_stance(&self) -> i32 {
        self.motion.stance as i32
    }

    #[func]
    pub fn get_speed(&self) -> f32 {
        self.motion.vel.length()
    }

    /// The skeleton everything hangs on, or null.
    #[func]
    pub fn get_skeleton(&self) -> Option<Gd<Skeleton3D>> {
        self.body.as_ref().map(|b| b.skeleton.clone())
    }

    /// What the right hand does with the hand tool: 0 none, 1 held low, 2 pointed where the person
    /// looks, 3 mending the suit's left forearm.
    #[func]
    pub fn set_tool(&mut self, pose: i32) {
        self.tool = *[
            ToolPose::None,
            ToolPose::Low,
            ToolPose::Aim,
            ToolPose::Patch,
        ]
        .get(pose as usize)
        .unwrap_or(&ToolPose::None);
    }

    /// Holds the left forearm up to read the slate on it.
    #[func]
    pub fn set_reading(&mut self, on: bool) {
        self.reading = on;
    }

    /// Both hands on a gun. Points are in the gun's own space, with the right hand at its origin:
    /// where the left hand holds, and where the eye goes behind the sights. `raised`: 0 lowered,
    /// 1 ready. `aimed`: 1 looking along the sights. Hang the gun on `tool_mount`.
    #[func]
    pub fn set_gun(&mut self, left_hand: Vector3, eye: Vector3, raised: f32, aimed: f32) {
        self.gun = Some(Gun {
            left: f3(left_hand),
            eye: f3(eye),
            raised,
            aimed,
            loading: None,
            work: None,
        });
    }

    /// The gun of `set_gun` being loaded, called after it each frame while it is. Both hands turn and
    /// move the gun by `turn` and `shift`. The left hand leaves its place by `away`, 0 to 1, with the
    /// middle of its palm at `hand` in the gun's space, and goes to the belt instead by `belt`.
    /// `grasp`: 0 holding the gun, 1 round a magazine, 2 pinching a round or a bolt, 3 under a magazine.
    #[func]
    #[allow(clippy::too_many_arguments)]
    pub fn set_loading(&mut self, turn: Quaternion, shift: Vector3, hand: Vector3, fingers: Vector3, palm: Vector3, away: f32, belt: f32, grasp: i32, look: f32) {
        let Some(gun) = &mut self.gun else { return };
        gun.loading = Some(Loading {
            turn: Quat::from_xyzw(turn.x, turn.y, turn.z, turn.w).normalize(),
            shift: f3(shift),
            hand: Grip { pos: f3(hand), fingers: f3(fingers).normalize_or(Vec3::NEG_Z), palm: f3(palm).normalize_or(Vec3::X) },
            away: away.clamp(0.0, 1.0),
            belt: belt.clamp(0.0, 1.0),
            grasp: *[Grasp::Hold, Grasp::Wrap, Grasp::Pinch, Grasp::Palm].get(grasp as usize).unwrap_or(&Grasp::Hold),
            look: look.clamp(0.0, 1.0),
        });
    }

    /// The right hand off the grip of `set_gun`'s gun, working a bolt or a lever, called after it each frame while it is:
    /// where the middle of its palm is in the gun's space, and by how much, 0 to 1. The gun stays where it is.
    #[func]
    pub fn set_working(&mut self, hand: Vector3, fingers: Vector3, palm: Vector3, away: f32) {
        let Some(gun) = &mut self.gun else { return };
        let hand = Grip { pos: f3(hand), fingers: f3(fingers).normalize_or(Vec3::NEG_Z), palm: f3(palm).normalize_or(Vec3::NEG_X) };
        gun.work = Some((hand, away.clamp(0.0, 1.0)));
    }

    /// Put what the left hand carries under this: -Z along its fingers, -Y out of the palm, from the
    /// middle of the palm.
    #[func]
    pub fn left_mount(&mut self) -> Gd<Node3D> {
        self.mounts()[3].clone()
    }

    #[func]
    pub fn clear_gun(&mut self) {
        self.gun = None;
    }

    /// How far the eye is behind a gun's sights, 0 to 1.
    #[func]
    pub fn get_aimed(&self) -> f32 {
        self.body.as_ref().map_or(0.0, |b| b.animator.aimed())
    }

    /// 0 up, 1 down and alive, 2 down with a hand to a wound, 3 lying still. Falling and getting up
    /// take their own time.
    #[func]
    pub fn set_down(&mut self, state: i32) {
        self.down = *[Down::Up, Down::Alive, Down::Pressing, Down::Still]
            .get(state as usize)
            .unwrap_or(&Down::Up);
    }

    /// What they do with themselves while they stand, and a number of their own, so that no two do it
    /// together. 0 nothing, for a player; 1 waiting; 2 speaking and 3 listening to somebody in front of
    /// them; 4 working on the slate on their arm; 5 drinking from what hangs on `tool_mount`; 6 both hands at
    /// something 1 m high and 0.4 m in front; 7 back against a wall 0.36 m behind;
    /// 8 speaking with that mug in hand.
    #[func]
    pub fn set_manner(&mut self, seed: i64, doing: i32) {
        self.manner.seed = seed as u32;
        self.manner.doing = *Doing::ALL.get(doing as usize).unwrap_or(&Doing::Nothing);
    }

    /// True from the start of a fall until back on their feet.
    #[func]
    pub fn is_down(&self) -> bool {
        self.down != Down::Up || self.body.as_ref().is_some_and(|b| b.animator.is_down())
    }

    /// How bad each limb is, 0 to 1: legs limp, arms are held in.
    #[func]
    pub fn set_hurt(&mut self, left_leg: f32, right_leg: f32, left_arm: f32, right_arm: f32) {
        self.hurt = Hurt {
            legs: [left_leg, right_leg],
            arms: [left_arm, right_arm],
        };
    }

    /// Put the hand tool or a gun under this: it stays in the right palm, -Z the way it points.
    #[func]
    pub fn tool_mount(&mut self) -> Gd<Node3D> {
        self.mounts()[0].clone()
    }

    /// Put the slate under this: its hinge on the left forearm, +X to the wrist, +Y off the arm.
    #[func]
    pub fn slate_mount(&mut self) -> Gd<Node3D> {
        self.mounts()[1].clone()
    }

    /// Put what holds the slate under this: at the slate's hinge too, but square on the arm.
    #[func]
    pub fn cradle_mount(&mut self) -> Gd<Node3D> {
        self.mounts()[2].clone()
    }

    /// How far the cradle's far and near wings turn down on to the arm, radians.
    #[func]
    pub fn cradle_wings(&self) -> Vector2 {
        self.wings
    }

    /// Goes up whenever the clothes on the left forearm have been measured again, so that straps can be made to fit.
    #[func]
    pub fn sleeve_version(&self) -> i64 {
        self.sleeve_version
    }

    /// The left forearm in all that is worn on it, where the slate's two straps go round: points round the middle of
    /// each, elbow's first, in the skeleton's space at rest. Empty without a body.
    #[func]
    pub fn slate_straps(&self) -> Array<PackedVector3Array> {
        let Some(body) = &self.body else { return Array::new() };
        let elbow = body.joints_at(Bone::LowerArmL);
        let to = body.place.affine_inverse();
        let straps = body.animator.sleeve().straps();
        straps.iter().map(|s| s.iter().map(|p| to * g3(*p + elbow)).collect()).collect()
    }

    /// How much each point of the straps follows the upper arm (x) and the hand (y), as the cloth under it does.
    #[func]
    pub fn slate_pulls(&self) -> Array<PackedVector2Array> {
        let pulls = self.body.as_ref().map(|b| *b.animator.sleeve().pulls());
        pulls.iter().flatten().map(|s| s.iter().map(|p| Vector2::new(p.x, p.y)).collect()).collect()
    }

    /// Moves on by `dt` seconds. Called every frame unless `auto_update` is off.
    #[func]
    pub fn advance(&mut self, dt: f64) {
        let dt = dt as f32;
        let expected = self.last_pos.map(|p| p + self.motion.vel * dt);
        self.lag += expected.map_or(Vector3::ZERO, |e| e - self.motion.pos);
        self.lag = if self.lag.length() > TELEPORT {
            Vector3::ZERO
        } else {
            self.lag * (-dt / SMOOTH).exp()
        };
        if let (None, Some(b)) = (expected, &mut self.body) {
            // Shown until now wherever it was made, before anyone said where it goes.
            b.animator.reset();
        }
        self.last_pos = Some(self.motion.pos);
        self.place_node();
        self.pick_shadows();

        self.owed += dt;
        if self.owed >= self.interval() {
            let dt = std::mem::take(&mut self.owed);
            self.pose(dt);
        }
    }
}

impl PersonRig {
    fn mounts(&mut self) -> [Gd<Node3D>; 4] {
        if let Some(m) = &self.mounts {
            return m.clone();
        }
        let made = ["ToolMount", "SlateMount", "CradleMount", "LeftMount"].map(|name| {
            let mut n = Node3D::new_alloc();
            n.set_name(name);
            self.base_mut().add_child(&n);
            n
        });
        self.mounts = Some(made.clone());
        made
    }

    fn place_node(&mut self) {
        let t = Transform3D::new(
            Basis::from_quaternion(self.motion.rot),
            self.motion.pos + self.lag,
        );
        self.base_mut().set_transform(t);
    }

    /// Metres from the camera, 0 without one.
    fn away(&self) -> f32 {
        let camera = self.base().get_viewport().and_then(|v| v.get_camera_3d());
        camera.map_or(0.0, |c| {
            c.get_global_position()
                .distance_to(self.base().get_global_position())
        })
    }

    /// Only one detail level casts a shadow. Godot draws all of them into a lamp's shadow, however far the
    /// camera is, and somebody who walks makes every lamp near by draw its shadow again each frame.
    /// Outdoors it is the level on show, because the Sun's shadow leaves out the others.
    fn pick_shadows(&mut self) {
        let away = self.away();
        let from = if self.light_layer == 1 { LOD_FROM } else { SHADOW_LOD_FROM };
        let level = from.iter().filter(|from| away > **from).count();
        let on = self.shadows;
        let Some(body) = &mut self.body else { return };
        let most = body.parts.iter().map(|p| p.level).max().unwrap_or(0);
        for p in &mut body.parts {
            let casts = on && p.level == level.min(most);
            if p.casts.is_some_and(|now| now != casts) && !p.mesh.has_meta("no_shadow") {
                p.casts = Some(casts);
                p.mesh.set_cast_shadows_setting(if casts {
                    ShadowCastingSetting::ON
                } else {
                    ShadowCastingSetting::OFF
                });
            }
        }
    }

    /// Seconds between poses. Unseen people nearby still step, because their footsteps are heard.
    fn interval(&self) -> f32 {
        if self.first_person || self.always_animate {
            return 0.0;
        }
        let seen = self.seen.as_ref().is_some_and(|s| s.is_on_screen());
        let far = self.away();
        match (seen, far > FAR) {
            (true, false) => 0.0,
            (true, true) => (far / FAR * 0.03).min(0.12),
            (false, false) => 0.1,
            (false, true) => f32::INFINITY,
        }
    }

    fn pose(&mut self, dt: f32) {
        let helmet = self.has_helmet();
        let Some(mut body) = self.body.take() else {
            return;
        };
        if std::mem::take(&mut self.sleeve_stale) {
            body.measure_sleeve(&self.covered);
            self.sleeve_version += 1;
        }
        let m = self.motion;
        // After a long gap, walk in from a moment ago instead of taking one giant step.
        let run_up = dt.min(0.3);
        let steps = (run_up / 0.12).ceil().max(1.0);
        let mut input = AnimInput {
            pos: DVec3::ZERO,
            rot: dq(m.rot),
            vel: d3(m.vel),
            floor_vel: d3(self.floor_vel),
            stance: m.stance,
            look_yaw: m.look_yaw,
            look_pitch: m.look_pitch,
            ladder: self.ladder,
            flat_hands: false,
            left_hand: self.hands[0],
            right_hand: self.hands[1],
            seat_height: self.seat_height,
            astride: self.astride,
            tool: self.tool,
            reading: self.reading,
            gun: self.gun,
            down: self.down,
            hurt: self.hurt,
            manner: Manner {
                calm: if self.first_person { 1.0 } else { self.manner.calm },
                ..self.manner
            },
        };
        let shown = d3(m.pos + self.lag);
        let ground = self.ground();
        if self.holding && m.stance == Stance::Float {
            let found = self.hold.step(shown, input.rot, &*ground, dt);
            // What is carried stays in both hands.
            if self.hands == [None; 2] {
                [input.left_hand, input.right_hand] = found;
                input.flat_hands = true;
            }
        } else {
            self.hold.clear();
        }
        let mut footfalls = vec![];
        for i in 1..=steps as u32 {
            input.pos = shown - input.vel * f64::from(run_up * (1.0 - i as f32 / steps));
            body.animator.set_helmet(helmet);
            let posed = body.animator.update(&input, &*ground, run_up / steps);
            footfalls.extend(posed.footfalls);
            if i == steps as u32 {
                body.show(&posed.rot, &posed.pos);
                self.wings = Vector2::new(posed.wings[0], posed.wings[1]);
                for (n, m) in self
                    .mounts
                    .iter_mut()
                    .flatten()
                    .zip([posed.tool, posed.slate, posed.cradle, posed.left])
                {
                    n.set_transform(Transform3D::new(
                        Basis::from_quaternion(gq(m.rot)),
                        g3(m.pos),
                    ));
                }
            }
        }
        drop(ground);
        body.close_eyes(self.down == Down::Still, dt);
        self.body = Some(body);
        let own = self.base().get_global_transform();
        for f in footfalls {
            self.signals()
                .footfall()
                .emit(f.left, own * g3(f.pos), f.force);
        }
    }

    #[allow(clippy::type_complexity)]
    fn ground(&self) -> Box<dyn Fn(DVec3, DVec3) -> Option<(DVec3, DVec3)>> {
        if let Some(probe) = self.probe.clone() {
            return Box::new(move |from, delta| {
                let hit = probe
                    .call(&[g3d(from).to_variant(), g3d(delta).to_variant()])
                    .try_to::<VarDictionary>()
                    .ok()?;
                Some((
                    d3(hit.get("position")?.try_to().ok()?),
                    d3(hit.get("normal")?.try_to().ok()?),
                ))
            });
        }
        let world = if self.base().is_inside_tree() {
            self.base().get_world_3d()
        } else {
            None
        };
        let Some(space) = world.and_then(|w| w.get_direct_space_state()) else {
            return Box::new(|_, _| None);
        };
        let to_world = self
            .base()
            .get_parent_node_3d()
            .map_or(Transform3D::IDENTITY, |p| p.get_global_transform());
        let to_local = to_world.affine_inverse();
        let mut query = PhysicsRayQueryParameters3D::new_gd();
        query.set_collision_mask(self.ground_mask);
        query.set_exclude(&self.ground_exclude);
        Box::new(move |from, delta| {
            let (mut space, mut query) = (space.clone(), query.clone());
            query.set_from(to_world * g3d(from));
            query.set_to(to_world * g3d(from + delta));
            let hit = space.intersect_ray(&query);
            let normal: Vector3 = hit.get("normal")?.to();
            Some((
                d3(to_local * hit.get("position")?.to::<Vector3>()),
                d3((to_local.basis * normal).normalized()),
            ))
        })
    }

    fn load(&mut self, body: &str, suit: &str) -> Result<Body, String> {
        let root = open(body)?;
        let mut skeleton = match find_skeleton(&root) {
            Some(s) => s,
            None => {
                root.free();
                return Err(format!("{body}: no Skeleton3D"));
            }
        };
        let place = relative(skeleton.clone().upcast(), &root);
        let (joints, order) = read_joints(&skeleton, place);
        let rig = rest_of(&joints).and_then(|r| Rig::new(r).map_err(|e| e.to_string()));
        let rig = match rig {
            Ok(r) => r,
            Err(e) => {
                root.free();
                return Err(format!("{body}: {e}"));
            }
        };
        let mut parts = vec![];
        for (path, is_suit) in [(body, false), (suit, true)] {
            if path.is_empty() {
                continue;
            }
            parts.extend(read_parts(&mut skeleton, &root, path, is_suit, &[])?);
        }
        let shells = measure(&rig, &parts, &skeleton, &root);
        let rig = Rig { shells, ..rig };
        let head = rig.at(Bone::Head);
        let eye = parts.iter().find(|p| p.name.starts_with("eyes")).map(|p| {
            let b = relative(p.mesh.clone().upcast(), &root) * p.mesh.get_aabb();
            f3(b.center()) - head
        });
        // Without eyes to measure: their usual place, scaled by the length of the neck and head.
        // Boots reach below the bare soles that the body stands on.
        let boots = parts
            .iter()
            .filter(|p| p.suit && p.name.starts_with("boots"));
        let low = boots
            .map(|p| {
                (relative(p.mesh.clone().upcast(), &root) * p.mesh.get_aabb())
                    .position
                    .y
            })
            .fold(0.0, f32::min);
        let eye = eye.unwrap_or(Vec3::new(0.0, 0.05, -0.075) * rig.at(Bone::Head).y);
        self.base_mut().add_child(&root);
        let mut animator = Animator::new(rig.on_soles((-low).min(0.06)));
        animator.set_eye(eye);
        let blink = Blink::new(root.instance_id().to_i64() as u32);
        Ok(Body {
            root,
            skeleton,
            place,
            order,
            joints,
            animator,
            lids: parts
                .iter_mut()
                .filter_map(|p| {
                    let shut = p.mesh.find_blend_shape_by_name("shut");
                    (shut >= 0).then(|| (p.mesh.clone(), shut))
                })
                .collect(),
            blink,
            shut: 0.0,
            parts,
            eye,
            head: (head, Quat::IDENTITY),
        })
    }

    /// Shows the parts this look needs, on the layers this view needs.
    fn refresh_parts(&mut self) {
        let in_helmet = self.has_helmet();
        let Some(body) = &mut self.body else { return };
        let worn = |name: &str| {
            body.parts
                .iter()
                .filter(|p| p.suit && p.name.starts_with(name))
                .any(|p| !self.covered.iter().any(|c| p.name.starts_with(c.as_str())))
        };
        let (dressed, gloves) = (worn("suit_pressure") || worn("coverall"), worn("gloves"));
        // Everyday clothes name what of the body itself they are over.
        let hides = |name: &str| self.covered.iter().any(|c| c == name);
        let (unclad, gloved) = (hides("suit_skin"), hides("skin_hands"));
        let in_other_boots = dressed && !worn("boots");
        for p in &mut body.parts {
            let is = |names: &[&str]| names.iter().any(|n| p.name.starts_with(n));
            let covered = !p.suit
                && ((dressed || unclad) && is(&["suit_skin"])
                    || (gloves || gloved) && is(&["skin_hands"]))
                || p.suit && self.covered.iter().any(|n| p.name.starts_with(n.as_str()));
            // A pack would go through the back of the seat.
            let stowed = self.motion.stance == Stance::Seated && p.suit && is(&["pack"]);
            // Long hair is tucked away inside a helmet, and hats come off.
            let tucked = in_helmet && (is(&["hair_tail", "hat"]) || p.name.ends_with("_up"));
            let off = !self.helmet && is(&["helmet", "visor"]);
            // The trouser legs inside the suit's own boots, for boots that end lower. In its own they would poke out.
            let booted = p.suit && is(&["ankles"]) && !in_other_boots;
            p.mesh
                .set_visible(!covered && !stowed && !tucked && !off && !booted);
            let head = is(&[
                "skin_head",
                "eyes",
                "brows",
                "lashes",
                "hair",
                "teeth",
                "helmet",
                "visor",
                "beard",
                "moustache",
                "glasses",
                "goggles",
                "lamp",
                "hat",
                "cap",
                "beanie",
                "head_wrap",
            ]);
            p.mesh.set_layer_mask(if head && self.first_person {
                Self::OWN_HEAD_LAYER
            } else {
                self.light_layer
            });
        }
    }
}

impl Body {
    /// A joint at rest, in character space, as the meshes have it.
    fn joints_at(&self, bone: Bone) -> Vec3 {
        let j = self.joints.iter().find(|j| j.bone == Some(bone as usize));
        f3(j.expect("every bone was found when it was loaded").rest.origin)
    }

    /// Takes the outline of the left forearm from everything on it: the suit, whatever else is sewn to the skeleton,
    /// and armour that hangs from its bones.
    fn measure_sleeve(&mut self, covered: &[String]) {
        let mut points = vec![];
        let hidden = |name: &str| covered.iter().any(|c| name.starts_with(c.as_str()));
        for n in self.skeleton.find_children_ex("*").type_("MeshInstance3D").owned(false).done().iter_shared() {
            let mesh = n.cast::<MeshInstance3D>();
            let part = self.parts.iter().find(|p| p.mesh == mesh);
            if part.is_some_and(|p| hidden(&p.name)) || mesh.get_name().to_string().contains("_lod") {
                continue;
            }
            // The slate's straps lie on the sleeve and are no part of it, or they would never get tighter.
            if mesh.is_in_group("slate_straps") {
                continue;
            }
            // Up to the skeleton, or to the bone it hangs from.
            let (mut t, mut at, mut held) = (Transform3D::IDENTITY, Some(mesh.clone().upcast::<Node3D>()), None);
            let mut going = false;
            while let Some(node) = at.filter(|n| *n != self.skeleton.clone().upcast()) {
                going |= node.is_queued_for_deletion() || part.is_none() && !node.is_visible();
                if let Ok(b) = node.clone().try_cast::<BoneAttachment3D>() {
                    held = Some(b.get_bone_name().to_string());
                    break;
                }
                t = node.get_transform() * t;
                at = node.get_parent_node_3d();
            }
            if going {
                continue;
            }
            match held {
                Some(bone) if bone == "lowerarm_l" || bone == "hand_l" => {
                    let pull = Vec2::new(0.0, if bone == "hand_l" { 1.0 } else { 0.0 });
                    let bone = self.skeleton.find_bone(&bone);
                    let rest = self.place * self.skeleton.get_bone_global_rest(bone) * t;
                    sleeve_points(&mesh, rest, &[], pull, &mut points);
                }
                Some(_) => {}
                None => {
                    let bones = bones_of(&mesh, &self.skeleton);
                    sleeve_points(&mesh, self.place * t, &bones, Vec2::ZERO, &mut points);
                }
            }
        }
        let (elbow, wrist) = (self.joints_at(Bone::LowerArmL), self.joints_at(Bone::HandL));
        self.animator.wear_sleeve(Sleeve::new(elbow, wrist, points.into_iter()));
    }

    /// Turns-from-rest in character space become bone poses, whatever way each bone's axes point at rest.
    fn show(&mut self, rot: &[Quat], pos: &[Vec3]) {
        let mut placed = vec![Transform3D::IDENTITY; self.joints.len()];
        for &i in &self.order {
            let j = &self.joints[i];
            let parent = j.parent.map_or(self.place, |p| placed[p]);
            placed[i] = match j.bone {
                Some(b) => Transform3D::new(
                    Basis::from_quaternion(gq(rot[b])) * j.rest.basis,
                    g3(pos[b]),
                ),
                None => parent * j.local,
            };
            self.skeleton
                .set_bone_pose(i as i32, parent.affine_inverse() * placed[i]);
        }
        self.head = (pos[Bone::Head as usize], rot[Bone::Head as usize]);
    }

    fn close_eyes(&mut self, out: bool, dt: f32) {
        let shut = self.blink.step(out, dt);
        if shut != self.shut {
            self.shut = shut;
            for (mesh, shape) in &mut self.lids {
                mesh.set_blend_shape_value(*shape, shut);
            }
        }
    }
}

/// Reads a model and its `_lod` files, and puts their meshes on `skeleton`. `only`: the names wanted, all if none.
fn read_parts(
    skeleton: &mut Gd<Skeleton3D>,
    root: &Gd<Node3D>,
    path: &str,
    suit: bool,
    only: &[String],
) -> Result<Vec<Part>, String> {
    let mut parts = vec![];
    let base = path.trim_end_matches(".glb");
    let lods: Vec<_> = (1..=2)
        .map(|n| format!("{base}_lod{n}.glb"))
        .take_while(|p| ResourceLoader::singleton().exists(p))
        .collect();
    let edge = |i: usize| if i < lods.len() { LOD_FROM[i] } else { 0.0 };
    for (level, file) in std::iter::once(path)
        .chain(lods.iter().map(|s| s.as_str()))
        .enumerate()
    {
        // The body's own meshes stay where they are; all others move over to its skeleton.
        let donor = if level == 0 && !suit && only.is_empty() {
            root.clone()
        } else {
            open(file)?
        };
        for mut mesh in meshes(donor.clone().upcast()) {
            // Read first: Godot renames a mesh that joins another of the same name.
            let name = mesh.get_name().to_string();
            if !only.is_empty() && !only.contains(&name) {
                continue;
            }
            if level > 0 {
                mesh.set_name(&format!("{name}_lod{level}"));
            }
            if donor != *root {
                adopt(skeleton, &mut mesh, &donor);
            }
            if !lods.is_empty() {
                mesh.set_visibility_range_begin(if level > 0 { LOD_FROM[level - 1] } else { 0.0 });
                mesh.set_visibility_range_end(edge(level));
                mesh.set_visibility_range_begin_margin(if level > 0 { 0.5 } else { 0.0 });
                mesh.set_visibility_range_end_margin(if edge(level) > 0.0 { 0.5 } else { 0.0 });
                mesh.set_visibility_range_fade_mode(VisibilityRangeFadeMode::DISABLED);
            }
            let casts = mesh.get_cast_shadows_setting() == ShadowCastingSetting::ON;
            parts.push(Part {
                name,
                mesh,
                suit,
                level,
                casts: casts.then_some(true),
            });
        }
        if donor != *root {
            donor.free();
        }
    }
    Ok(parts)
}

fn open(path: &str) -> Result<Gd<Node3D>, String> {
    let scene = try_load::<PackedScene>(path).map_err(|e| format!("{path}: {e}"))?;
    scene
        .try_instantiate_as::<Node3D>()
        .ok_or(format!("{path}: not a 3D scene"))
}

fn find_skeleton(root: &Gd<Node3D>) -> Option<Gd<Skeleton3D>> {
    if let Ok(s) = root.clone().try_cast::<Skeleton3D>() {
        return Some(s);
    }
    root.find_children_ex("*")
        .type_("Skeleton3D")
        .owned(false)
        .done()
        .iter_shared()
        .next()
        .map(|n| n.cast())
}

fn meshes(root: Gd<Node>) -> Vec<Gd<MeshInstance3D>> {
    root.find_children_ex("*")
        .type_("MeshInstance3D")
        .owned(false)
        .done()
        .iter_shared()
        .map(|n| n.cast())
        .collect()
}

/// Transform of `node` in the space of `root`, its ancestor, without needing either in the tree.
fn relative(node: Gd<Node3D>, root: &Gd<Node3D>) -> Transform3D {
    let (mut t, mut at) = (Transform3D::IDENTITY, Some(node));
    while let Some(n) = at.filter(|n| n != root) {
        t = n.get_transform() * t;
        at = n.get_parent_node_3d();
    }
    t
}

fn read_joints(s: &Gd<Skeleton3D>, place: Transform3D) -> (Vec<Joint>, Vec<usize>) {
    let n = s.get_bone_count();
    let joints: Vec<_> = (0..n)
        .map(|i| {
            let name = s.get_bone_name(i).to_string();
            Joint {
                parent: usize::try_from(s.get_bone_parent(i)).ok(),
                bone: BONES.iter().position(|b| b.1 == name),
                local: s.get_bone_rest(i),
                rest: place * s.get_bone_global_rest(i),
            }
        })
        .collect();
    let depth = |mut i: usize| std::iter::from_fn(|| joints[i].parent.inspect(|&p| i = p)).count();
    let mut order: Vec<_> = (0..joints.len()).collect();
    order.sort_by_key(|&i| depth(i));
    (joints, order)
}

fn rest_of(joints: &[Joint]) -> Result<Vec<Vec3>, String> {
    let find = |i: usize| {
        joints
            .iter()
            .find(|j| j.bone == Some(i))
            .map(|j| f3(j.rest.origin))
    };
    BONES
        .iter()
        .enumerate()
        .map(|(i, b)| find(i).ok_or(format!("bone {} is missing", b.1)))
        .collect()
}

/// Which of our bones each of a mesh's own belongs to.
fn bones_of(mesh: &Gd<MeshInstance3D>, skeleton: &Gd<Skeleton3D>) -> Vec<Option<Bone>> {
    let Some(skin) = mesh.get_skin() else { return vec![] };
    (0..skin.get_bind_count())
        .map(|i| {
            let mut name = skin.get_bind_name(i).to_string();
            if name.is_empty() {
                name = skeleton.get_bone_name(skin.get_bind_bone(i)).to_string();
            }
            BONES.iter().find(|b| b.1 == name).map(|b| b.0)
        })
        .collect()
}

/// Points along the edges of a mesh's triangles, close together, where the skin mostly follows the left forearm or hand,
/// each with how much it follows the upper arm and the hand. A mesh without a skin counts whole, and
/// all of it follows them as `whole` says.
fn sleeve_points(mesh: &Gd<MeshInstance3D>, place: Transform3D, bones: &[Option<Bone>], whole: Vec2, out: &mut Vec<(Vec3, Vec2)>) {
    const STEP: f32 = 0.005;
    let Some(mesh) = mesh.get_mesh() else { return };
    for surface in 0..mesh.get_surface_count() {
        let arrays = mesh.surface_get_arrays(surface);
        let get = |i: ArrayType| arrays.get(i.ord() as usize).unwrap_or_default();
        let Ok(points) = get(ArrayType::VERTEX).try_to::<PackedVector3Array>() else { continue };
        let index = get(ArrayType::INDEX).try_to::<PackedInt32Array>().unwrap_or_default();
        let follow = get(ArrayType::BONES).try_to::<PackedInt32Array>().unwrap_or_default();
        let weights = get(ArrayType::WEIGHTS).try_to::<PackedFloat32Array>().unwrap_or_default();
        let each = follow.len() / points.len().max(1);
        let here: Vec<Option<Vec2>> = (0..points.len())
            .map(|v| {
                if each == 0 {
                    return Some(whole);
                }
                let at = v * each..(v + 1) * each;
                let (b, w) = (&follow.as_slice()[at.clone()], weights.as_slice().get(at).unwrap_or(&[]));
                let of = |bone: Bone| -> f32 {
                    let mine = b.iter().zip(w).filter(|(b, _)| bones.get(**b as usize) == Some(&Some(bone)));
                    mine.map(|(_, w)| w).sum()
                };
                let hand = of(Bone::HandL);
                (of(Bone::LowerArmL) + hand > 0.5).then(|| Vec2::new(of(Bone::UpperArmL), hand))
            })
            .collect();
        let points = points.as_slice();
        let corners: Vec<i32> = if index.is_empty() { (0..points.len() as i32).collect() } else { index.to_vec() };
        for t in corners.as_chunks::<3>().0 {
            for (a, b) in [(t[0], t[1]), (t[1], t[2]), (t[2], t[0])] {
                let (a, b) = (a as usize, b as usize);
                if let (Some(u), Some(v)) = (here[a], here[b]) {
                    let (p, q) = (f3(place * points[a]), f3(place * points[b]));
                    let n = (p.distance(q) / STEP).ceil().max(1.0);
                    out.extend((0..n as u32).map(|i| i as f32 / n).map(|f| (p.lerp(q, f), u.lerp(v, f))));
                }
            }
        }
    }
}

/// How thick this person is in what they wear, from the nearest meshes.
fn measure(rig: &Rig, parts: &[Part], skeleton: &Gd<Skeleton3D>, root: &Gd<Node3D>) -> Shells {
    let mut worn: [Vec<Vec3>; 4] = Default::default();
    for p in parts {
        let on_body = ["suit_pressure", "coverall", "suit_skin", "belt", "plates"];
        // The first detail level only, and only what is not hanging on them, such as a pack.
        if !on_body.iter().any(|n| p.name.starts_with(n))
            || p.mesh.get_name().to_string().contains("_lod")
        {
            continue;
        }
        let (Some(mesh), Some(_)) = (p.mesh.get_mesh(), p.mesh.get_skin()) else {
            continue;
        };
        let bones = bones_of(&p.mesh, skeleton);
        let place = relative(p.mesh.clone().upcast(), root);
        for surface in 0..mesh.get_surface_count() {
            let arrays = mesh.surface_get_arrays(surface);
            let get = |i: ArrayType| arrays.get(i.ord() as usize).unwrap_or_default();
            let (Ok(points), Ok(follow), Ok(weights)) = (
                get(ArrayType::VERTEX).try_to::<PackedVector3Array>(),
                get(ArrayType::BONES).try_to::<PackedInt32Array>(),
                get(ArrayType::WEIGHTS).try_to::<PackedFloat32Array>(),
            ) else {
                continue;
            };
            let each = follow.len() / points.len().max(1);
            if each == 0 {
                continue;
            }
            let most = follow
                .as_slice()
                .chunks(each)
                .zip(weights.as_slice().chunks(each));
            for (v, (b, w)) in points.as_slice().iter().zip(most) {
                let k = (0..each)
                    .max_by(|&i, &j| w[i].total_cmp(&w[j]))
                    .unwrap_or(0);
                let Some(Some(bone)) = bones.get(b[k] as usize) else {
                    continue;
                };
                for (part, points) in anim::Part::ALL.iter().zip(&mut worn) {
                    if part.has(*bone) {
                        points.push(f3(place * *v));
                    }
                }
            }
        }
    }
    let mut shells = rig.shells.clone();
    for (part, points) in anim::Part::ALL.iter().zip(&worn) {
        shells.measure(rig, *part, points);
    }
    shells
}

/// Moves a skinned mesh from its own model onto `skeleton`, bound to the bones of the same names.
fn adopt(skeleton: &mut Gd<Skeleton3D>, mesh: &mut Gd<MeshInstance3D>, donor: &Gd<Node3D>) {
    if let (Some(from), Some(skin)) = (find_skeleton(donor), mesh.get_skin()) {
        let mut skin = skin.duplicate_resource();
        for i in 0..skin.get_bind_count() {
            if skin.get_bind_name(i).is_empty() {
                let name = from.get_bone_name(skin.get_bind_bone(i));
                skin.set_bind_name(i, &name.to_string_name());
            }
        }
        mesh.set_skin(&skin);
        let t = relative(from.upcast(), donor).affine_inverse()
            * relative(mesh.clone().upcast(), donor);
        mesh.set_transform(t);
    }
    mesh.set_owner(Gd::null_arg());
    if let Some(mut p) = mesh.get_parent() {
        p.remove_child(&*mesh);
    }
    skeleton.add_child(&*mesh);
    mesh.set_skeleton_path("..");
}

fn g3(v: Vec3) -> Vector3 {
    Vector3::new(v.x, v.y, v.z)
}
fn g3d(v: DVec3) -> Vector3 {
    g3(v.as_vec3())
}
fn f3(v: Vector3) -> Vec3 {
    Vec3::new(v.x, v.y, v.z)
}
fn d3(v: Vector3) -> DVec3 {
    f3(v).as_dvec3()
}
/// Of unit length again, because Godot's side stops a debug build over the least rounding.
fn gq(q: Quat) -> Quaternion {
    let q = q.normalize();
    Quaternion::new(q.x, q.y, q.z, q.w)
}
fn dq(q: Quaternion) -> DQuat {
    DQuat::from_xyzw(q.x.into(), q.y.into(), q.z.into(), q.w.into()).normalize()
}

//! Godot library for client/character/demo: `PersonRig` plus `DemoWalker`, a person driven by `step`
//! with no server. The game's own library is `tl-client`.

use glam::{DQuat, DVec3};
use godot::{
    classes::{
        physics_server_3d::{BodyMode, BodyState},
        PhysicsRayQueryParameters3D, PhysicsServer3D, PhysicsTestMotionParameters3D,
        PhysicsTestMotionResult3D,
    },
    prelude::*,
};
use tl_core::{person::Stance, FrameId, Pose};
use tl_foot::{
    grab_ladder, leave_seat, sit, step, Capsule, Climb, Collision, Exit, Fluid, FootInput,
    FootState, Hit, Ladder, Surroundings,
};

struct FootExt;

#[gdextension]
unsafe impl ExtensionLibrary for FootExt {}

/// The demo course as `step` sees it: Godot's physics, plus one pool and one box without weight.
struct Course {
    space: Rid,
    body: Rid,
    shape: Rid,
    water: Aabb,
    zero_g: Aabb,
}

impl Course {
    fn test(
        &self,
        shape: Capsule,
        centre: DVec3,
        up: DVec3,
        delta: DVec3,
    ) -> Option<Gd<PhysicsTestMotionResult3D>> {
        let data = vdict! { "radius" => shape.radius as f32, "height" => shape.height as f32 };
        let mut server = PhysicsServer3D::singleton();
        server.shape_set_data(self.shape, &data.to_variant());
        let mut params = PhysicsTestMotionParameters3D::new_gd();
        params.set_from(Transform3D::new(
            Basis::from_quaternion(gq(DQuat::from_rotation_arc(DVec3::Y, up))),
            g(centre),
        ));
        params.set_motion(g(delta));
        params.set_margin(0.001);
        let result = PhysicsTestMotionResult3D::new_gd();
        let hit = server
            .body_test_motion_ex(self.body, &params)
            .result(&result)
            .done();
        (hit || delta == DVec3::ZERO).then_some(result)
    }
}

impl Collision for Course {
    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        let r = self.test(shape, centre, up, delta)?;
        let normal = d(r.get_collision_normal());
        (normal.dot(delta) < -1e-9).then(|| Hit {
            fraction: f64::from(r.get_collision_safe_fraction()),
            point: d(r.get_collision_point()),
            normal,
            surface_velocity: d(r.get_collider_velocity()),
        })
    }

    fn push_out(&self, shape: Capsule, centre: DVec3, up: DVec3) -> DVec3 {
        self.test(shape, centre, up, DVec3::ZERO)
            .map_or(DVec3::ZERO, |r| d(r.get_travel()))
    }

    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit> {
        let mut space = PhysicsServer3D::singleton().space_get_direct_state(self.space)?;
        let hit = space.intersect_ray(&PhysicsRayQueryParameters3D::create(
            g(from),
            g(from + delta),
        )?);
        let point = d(hit.get("position")?.to());
        let fraction = (point - from).length() / delta.length();
        Some(Hit {
            fraction,
            point,
            normal: d(hit.get("normal")?.to()),
            surface_velocity: DVec3::ZERO,
        })
    }

    fn surroundings(&self, at: DVec3) -> Surroundings {
        let (p, w) = (g(at), self.water);
        let over = p.x > w.position.x && p.x < w.end().x && p.z > w.position.z && p.z < w.end().z;
        let weightless = self.zero_g.contains_point(p);
        Surroundings {
            rest: Some(DVec3::ZERO),
            tow: None,
            grip: None,
            gravity: if weightless {
                DVec3::ZERO
            } else {
                DVec3::NEG_Y * 9.81
            },
            air_density: 1.2,
            wind: DVec3::ZERO,
            water: over.then(|| Fluid {
                depth: f64::from(w.end().y) - at.y,
                flow: DVec3::ZERO,
            }),
        }
    }
}

/// `step` for GDScript.
#[derive(GodotClass)]
#[class(init, base = RefCounted)]
struct DemoWalker {
    course: Option<Course>,
    #[init(val = [standing(DVec3::ZERO, 0.0); 2])]
    /// The last two ticks, for drawing between them.
    ticks: [FootState; 2],
}

#[godot_api]
impl DemoWalker {
    #[func]
    fn start(&mut self, space: Rid, water: Aabb, zero_g: Aabb) {
        let mut server = PhysicsServer3D::singleton();
        let (body, shape) = (server.body_create(), server.capsule_shape_create());
        server.body_set_mode(body, BodyMode::KINEMATIC);
        server.body_add_shape(body, shape);
        server.body_set_space(body, space);
        // Collides with the course but is itself invisible to rays and the camera.
        server.body_set_collision_layer(body, 0);
        server.body_set_state(
            body,
            BodyState::TRANSFORM,
            &Transform3D::IDENTITY.to_variant(),
        );
        self.course = Some(Course {
            space,
            body,
            shape,
            water,
            zero_g,
        });
    }

    #[func]
    fn place(&mut self, pos: Vector3, yaw: f64) {
        self.ticks = [standing(d(pos), yaw); 2];
    }

    #[func]
    fn climb(&mut self, bottom: Vector3, up: Vector3, out: Vector3, length: f64) -> bool {
        let ladder = Ladder {
            bottom: d(bottom),
            up: d(up),
            out: d(out),
            length,
        };
        grab_ladder(&mut self.ticks[1], ladder)
    }

    /// Facing -Z.
    #[func]
    fn sit(&mut self, pos: Vector3) {
        sit(
            &mut self.ticks[1],
            Pose {
                frame: FrameId::System,
                pos: d(pos),
                rot: DQuat::IDENTITY,
            },
        );
    }

    /// Up from the seat or off the ladder.
    #[func]
    fn leave(&mut self) {
        let s = &mut self.ticks[1];
        s.climb = None;
        if let Some(course) = &self.course {
            leave_seat(
                s,
                course,
                &[Exit {
                    pos: s.pos + DVec3::NEG_Z * 0.3,
                    yaw: 0.0,
                }],
            );
        }
    }

    /// `buttons`: run, crouch, jump.
    #[func]
    fn tick(
        &mut self,
        move_dir: Vector3,
        yaw: f64,
        pitch: f64,
        roll: f64,
        buttons: Array<bool>,
        dt: f64,
    ) {
        self.ticks[0] = self.ticks[1];
        let on = |i| buttons.get(i).unwrap_or(false);
        let input = FootInput {
            move_dir: d(move_dir),
            yaw,
            pitch,
            roll,
            run: on(0),
            crouch: on(1),
            jump: on(2),
            ..Default::default()
        };
        if let Some(course) = &self.course {
            step(&mut self.ticks[1], &input, course, dt);
        }
    }

    /// Passes the state to a `PersonRig`, `part` of the way (0 to 1) from the last tick to this one.
    /// `yaw` and `pitch` are the raw view angles right now; ticks are too coarse for turning the view.
    #[func]
    fn show(&self, mut rig: Gd<Node3D>, part: f64, yaw: f64, pitch: f64) {
        let [a, b] = &self.ticks;
        let rot = a.body_rot().slerp(b.body_rot(), part);
        // What the mouse did since the tick. Floating, it turns the whole body, so wait for the tick.
        let since = if b.stance == Stance::Float { 0.0 } else { 1.0 };
        let yaw = b.look_yaw + since * (yaw - b.last_input_yaw);
        let pitch = (b.look_pitch + since * (pitch - b.last_input_pitch)).clamp(-1.5, 1.5);
        let heading = b.basis.inverse() * rot * DVec3::NEG_Z;
        let turn = yaw - (-heading.x).atan2(-heading.z);
        let turn = turn - (turn / std::f64::consts::TAU).round() * std::f64::consts::TAU;
        let none = Ladder {
            bottom: DVec3::ZERO,
            up: DVec3::Y,
            out: DVec3::Z,
            length: 0.0,
        };
        let l = if let Some(Climb::Ladder(l)) = b.climb {
            l
        } else {
            none
        };
        rig.call(
            "set_ladder",
            vslice![g(l.bottom), g(l.up), g(l.out), l.length],
        );
        let basis = Basis::from_quaternion(gq(rot));
        let args = vslice![
            g(a.pos.lerp(b.pos, part)),
            basis,
            g(a.vel.lerp(b.vel, part)),
            b.stance as i32,
            turn,
            pitch
        ];
        rig.call("set_motion", args);
    }

    #[func]
    fn status(&self) -> GString {
        let s = &self.ticks[1];
        let ground = if s.grounded { "on ground" } else { "" };
        (&format!(
            "{:?}  {:.1} m/s  ({:.2}, {:.2}, {:.2})  {ground}",
            s.stance,
            s.vel.length(),
            s.pos.x,
            s.pos.y,
            s.pos.z
        ))
            .into()
    }

    #[func]
    fn position(&self) -> Vector3 {
        g(self.ticks[1].pos)
    }

    #[func]
    fn stance(&self) -> i32 {
        self.ticks[1].stance as i32
    }
}

impl Drop for DemoWalker {
    fn drop(&mut self) {
        if let Some(c) = &self.course {
            let mut server = PhysicsServer3D::singleton();
            server.free_rid(c.body);
            server.free_rid(c.shape);
        }
    }
}

fn standing(pos: DVec3, yaw: f64) -> FootState {
    FootState::new(FrameId::System, pos, DVec3::Y, yaw)
}

fn g(v: DVec3) -> Vector3 {
    Vector3::new(v.x as f32, v.y as f32, v.z as f32)
}
fn gq(q: DQuat) -> Quaternion {
    let q = q.normalize();
    Quaternion::new(q.x as f32, q.y as f32, q.z as f32, q.w as f32)
}
fn d(v: Vector3) -> DVec3 {
    DVec3::new(v.x.into(), v.y.into(), v.z.into())
}

use super::*;
use crate::{drive, Mode};

/// The nearest thing making itself felt in the water.
pub fn group(g: &mut Group, spec: &Spec, v: &View, members: &[usize]) {
    let Mind::Swimmer { territory, .. } = spec.mind else { return };
    let a = &v.all[members[0]];
    if let Mode::Flee(_) = g.mode {
        if g.mode_for > 30.0 {
            g.set(Mode::Calm);
        }
        return;
    }
    if a.health < spec.health.unwrap_or(1.0) * 0.4 {
        let from = nearest(v, a.pos, None).map_or(a.pos, |p| p.0.pos);
        return g.set(Mode::Flee(from));
    }
    let felt = nearest(v, a.pos, Some(PresenceKind::Person)).filter(|(p, d)| *d < carries(spec, p) && v.hab.allowed(a.kind, p.pos) && p.pos.distance(g.home) < territory);
    match (g.mode, felt) {
        (Mode::Attack(id), _) if presence(v, id).is_some_and(|p| v.hab.allowed(a.kind, p.pos) && p.pos.distance(g.home) < territory * 1.3) => {}
        (Mode::Warn(id), Some((p, _))) if p.entity == id => {}
        (_, Some((p, _))) => g.set(Mode::Warn(p.entity)),
        _ => g.set(Mode::Calm),
    }
}

pub fn one(a: &mut Animal, g: &mut Group, spec: &Spec, v: &View, ev: &mut Vec<Event>) {
    let Mind::Swimmer { territory, circle, patience, reach, bite, bite_at, cooldown } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    a.timer -= v.dt;
    let mut wish = Wish::default();
    let cruise = spec.walk();
    match g.mode {
        Mode::Warn(id) => {
            // Not the time it had set aside for its last swim.
            a.timer = a.timer.min(cooldown);
            if let Some(p) = presence(v, id) {
                // circle at the edge of the light, closing in as patience runs out
                let d = a.pos - p.pos;
                let r = flat(d, up).length().max(0.1);
                let want = circle * (1.0 - 0.4 * (g.mode_for / patience).min(1.0));
                let out = flat(d, up) / r;
                wish.vel = (up.cross(out) + out * ((want - r) / want).clamp(-1.0, 1.0) * 1.2 - up * (d.dot(up) / circle)).normalize() * cruise;
                if a.timer <= 0.0 && (g.mode_for > patience || r < reach * 1.5) {
                    speak(a, Act::Threat, ev);
                    if a.act == Act::Threat {
                        g.set(Mode::Attack(id));
                    }
                }
            }
        }
        Mode::Attack(id) => {
            if let Some(p) = presence(v, id) {
                let d = p.pos - a.pos;
                let r = d.length();
                if a.timer > 0.0 {
                    // after a pass it swings away before the next
                    wish.vel = (a.pos - p.pos).normalize_or(a.heading) * spec.top() * 0.8;
                } else if r < reach && drive::angle(a.heading, flat(d, up), up).abs() < 0.7 {
                    a.request(Act::Attack);
                } else {
                    wish.vel = d / r.max(0.1) * spec.top();
                }
                if lands(a, Act::Attack, bite_at) {
                    a.timer = cooldown;
                    if r < reach * 1.2 {
                        ev.push(Event::Struck { by: a.id, target: id, damage: bite });
                    }
                }
            }
        }
        Mode::Flee(from) => wish.vel = (a.pos - from).normalize_or(a.heading) * spec.top(),
        _ => {
            if a.timer <= 0.0 || a.blocked || a.goal.distance(a.pos) < 4.0 {
                // somewhere it can swim to in a straight line, near by if need be
                let side = up.any_orthonormal_vector();
                let clear = |to: DVec3| (1..=6).all(|i| v.hab.allowed(a.kind, a.pos.lerp(to, f64::from(i) / 6.0)));
                let mut goal = None;
                for i in 0..10 {
                    let dir = DQuat::from_axis_angle(up, a.rng.unit() * std::f64::consts::TAU) * side;
                    let from = if i < 4 { g.home } else { a.pos };
                    let far = if i < 4 { territory * 0.7 } else { territory * 0.7 / f64::from(i) };
                    let to = from + dir * a.rng.unit().sqrt() * far + up * a.rng.range(-4.0, 4.0) / f64::from(i.max(1));
                    if to.distance(g.home) < territory && clear(to) {
                        goal = Some(to);
                        break;
                    }
                }
                a.goal = goal.unwrap_or(g.home);
                a.timer = a.rng.range(15.0, 40.0);
            }
            wish.vel = (a.goal - a.pos).normalize_or(a.heading) * cruise * 0.9;
        }
    }
    if a.blocked {
        // turn back to open water
        a.goal = g.home;
        wish.vel = (g.home - a.pos).normalize_or(a.heading) * cruise;
    }
    // eels hold their place against the current, so it does not carry them
    drive::in_flow(a, spec, v.hab, wish, false, v.dt);
}

use super::*;
use crate::drive;

pub fn one(a: &mut Animal, g: &mut Group, spec: &Spec, v: &View, ev: &mut Vec<Event>) {
    let Mind::Giant { drink_for, reach, cycle, foot, crush, ref steps } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    a.timer -= v.dt;
    let mut wish = Wish::default();
    if g.stops.is_empty() {
        roam(g, v, 900.0);
    } else {
        g.goal = g.stops[g.stop % g.stops.len()];
    }
    let to = flat(g.goal - a.pos, up);
    let r = to.length();
    match a.act {
        Act::Drink => {
            if a.act_for > drink_for {
                g.stop = (g.stop + 1) % g.stops.len().max(1);
                a.timer = a.rng.range(20.0, 60.0);
                a.request(Act::Stand);
            }
        }
        // the trunk, not the feet, has to reach the vent
        _ if !g.stops.is_empty() && r < reach * 1.08 && drive::angle(a.heading, to, up).abs() < 0.12 && a.timer <= 0.0 => {
            a.request(Act::Drink);
        }
        _ if a.act == Act::Stand && a.rng.every(400.0, v.dt) => speak(a, Act::Call, ev),
        _ if a.timer <= 0.0 => {
            wish.face = Some(to);
            if r > reach {
                wish.vel = to / r * spec.gaits[0].max.min(1.1);
            } else if r < reach * 0.8 && !g.stops.is_empty() {
                // too close to drink: walk through and come round again
                wish.vel = a.heading * 1.1;
            }
        }
        _ => {}
    }
    let speed0 = a.speed.max(a.turn.abs() * 20.0);
    drive::on_ground(a, spec, v.hab, wish, v.dt);
    if a.act.is_moving() && speed0 > 0.05 {
        // the client plays the walk at speed / 1.1, so this keeps the same beat
        let rate = if a.speed > 0.05 { a.speed / 1.1 } else { a.turn.abs() / spec.pivot };
        let before = a.walked;
        a.walked = before + rate * v.dt / cycle;
        for s in steps {
            if (a.walked - s.at).floor() > (before - s.at).floor() {
                let at = a.pos + a.heading * s.ahead + a.heading.cross(up) * s.right;
                let at = v.hab.ground(at).map_or(at, |g| g.point);
                ev.push(Event::Footfall { by: a.id, at, radius: foot, damage: crush });
            }
        }
        a.walked %= 1.0;
    } else {
        a.walked = 0.0;
    }
}

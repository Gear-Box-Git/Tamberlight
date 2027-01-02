use super::*;
use crate::drive;

pub fn one(a: &mut Animal, g: &mut Group, spec: &Spec, v: &View, ev: &mut Vec<Event>) {
    let Mind::Lurker { light_range, warn_at, reach, pinch, pinch_at, wander } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    a.timer -= v.dt;
    let mut wish = Wish::default();
    let near = nearest(v, a.pos, Some(PresenceKind::Person)).filter(|(p, d)| *d < carries(spec, p));
    let lit = v.around.iter().filter(|p| p.light && p.pos.distance(a.pos) < light_range).min_by(|x, y| x.pos.distance(a.pos).total_cmp(&y.pos.distance(a.pos)));
    let bang = v.around.iter().any(|p| p.noise > 8.0 && p.pos.distance(a.pos) < spec.notice * p.noise.sqrt() * 2.0);
    if bang && !matches!(a.act, Act::Tuck | Act::Tucked) {
        a.slip = 0.0;
        a.request(Act::Tucked);
        a.timer = a.rng.range(6.0, 14.0);
    } else if matches!(a.act, Act::Tuck | Act::Tucked) {
        if a.timer <= 0.0 && !bang {
            a.request(Act::Stand);
        }
    } else if let Some((p, d)) = near.filter(|(_, d)| *d < warn_at) {
        // cornered: claws first, then use them
        let to = flat(p.pos - a.pos, up);
        wish.face = Some(to);
        let facing = drive::angle(a.heading, to, up).abs() < 0.45;
        if d < reach && facing && a.act_for > 0.2 {
            a.request(Act::Attack);
        } else if facing && a.timer <= 0.0 {
            speak(a, Act::Threat, ev);
            if a.act == Act::Threat {
                a.timer = a.rng.range(2.5, 5.0);
            }
        }
        if lands(a, Act::Attack, pinch_at) && d < reach * 1.2 {
            ev.push(Event::Struck { by: a.id, target: p.entity, damage: pinch });
        }
    } else if let Some(from) = lit.map(|p| p.pos).or(near.filter(|(p, d)| p.vel.length() > 2.0 && *d < light_range).map(|x| x.0.pos)) {
        a.rouse();
        let away = flat(a.pos - from, up).normalize_or(a.heading) + spread(a, v, 1.0) * 0.5;
        wish.vel = clear_way(a, spec, v, away.normalize_or(a.heading) * spec.top());
        a.goal = a.pos + away * 4.0;
    } else if a.act == Act::Feed {
        if a.timer <= 0.0 {
            a.set(Act::Stand);
            // Finished: it stands a moment, or it would often start again the next instant.
            a.timer = a.rng.range(1.0, 3.0);
        }
    } else if a.timer <= 0.0 && a.act == Act::Stand {
        if a.rng.unit() < 0.55 {
            a.request(Act::Feed);
            a.timer = a.rng.range(6.0, 20.0);
        } else {
            let r = a.rng.range(1.0, g.range.min(8.0));
            a.goal = a.pos + DQuat::from_axis_angle(up, a.rng.unit() * std::f64::consts::TAU) * a.heading * r;
            if a.pos.distance(g.home) > g.range {
                a.goal = g.home;
            }
            a.timer = a.rng.range(4.0, 12.0);
        }
    } else {
        if a.blocked {
            a.goal = a.pos;
        }
        wish = walk_to(a, v, a.goal, wander, 0.25);
        if wish.vel != DVec3::ZERO {
            wish.vel += spread(a, v, 0.9) * wander;
        }
    }
    drive::on_ground(a, spec, v.hab, wish, v.dt);
}

use super::*;
use crate::{drive, Mode};

pub fn group(g: &mut Group, spec: &Spec, v: &View, members: &[usize]) {
    let Mind::Floater { flee_at, .. } = spec.mind else { return };
    let threat = members
        .iter()
        .filter_map(|&i| nearest(v, v.all[i].pos, None).map(|(p, d)| (p, d / (0.5 + p.noise.max(0.0).sqrt() * 0.3 + p.vel.length().min(100.0) / 100.0))))
        .filter(|(_, d)| *d < flee_at)
        .min_by(|a, b| a.1.total_cmp(&b.1));
    match (g.mode, threat) {
        (_, Some((p, _))) => g.set(Mode::Flee(p.pos)),
        (Mode::Flee(_), None) if g.mode_for > 20.0 => g.set(Mode::Calm),
        (Mode::Calm, None) => {
            // the pod's goal rides the wind with it
            g.goal += v.hab.flow(g.goal) * v.dt;
            g.home += v.hab.flow(g.home) * v.dt;
            roam(g, v, 240.0);
        }
        _ => {}
    }
}

pub fn one(a: &mut Animal, rank: usize, g: &mut Group, spec: &Spec, v: &View, ev: &mut Vec<Event>) {
    let Mind::Floater { spacing, band, vent_at, drop, wander, .. } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    a.timer -= v.dt;
    let mut wish = Wish::default();
    let height = (a.pos - g.home).dot(up);
    match g.mode {
        Mode::Flee(from) => {
            let away = flat(a.pos - from, up).normalize_or(a.heading);
            wish.vel = (away + spread(a, v, spacing)).normalize_or(away) * spec.top();
            if a.pos.distance(from) < vent_at && a.timer <= 0.0 && height > -band {
                if a.act == Act::Feed {
                    a.set(Act::Stand);
                }
                if a.request(Act::Vent) {
                    ev.push(Event::Gas { by: a.id, at: a.pos });
                    a.timer = 20.0;
                }
            }
        }
        _ => {
            let spot = slot(g, v, rank, spacing) + up * (((rank * 7) % 5) as f64 - 2.0) * band * 0.2;
            let d = spot - a.pos;
            let level = flat(d, up);
            if a.act == Act::Feed {
                if a.timer <= 0.0 {
                    a.set(Act::Stand);
                    a.timer = a.rng.range(20.0, 60.0);
                }
            } else if level.length() > spacing * 0.5 || height.abs() > band {
                wish.vel = (level.normalize_or_zero() + up * (-height / band).clamp(-0.6, 0.6) + spread(a, v, spacing) * 0.8).normalize_or(a.heading) * wander;
            } else if a.timer <= 0.0 && a.speed < 0.2 {
                if a.rng.unit() < 0.8 { a.request(Act::Feed); } else { speak(a, Act::Call, ev) }
                a.timer = a.rng.range(25.0, 80.0);
            }
        }
    }
    drive::in_flow(a, spec, v.hab, wish, true, v.dt);
    if a.act == Act::Vent {
        // falls hardest in the middle of the clip
        let len = spec.act_seconds(Act::Vent).unwrap_or(4.0);
        let k = (a.act_for / len).clamp(0.0, 1.0);
        let fall = drop / len * 2.0 * (std::f64::consts::PI * k).sin().powi(2);
        let next = a.pos - up * fall * v.dt;
        if v.hab.allowed(a.kind, next) {
            a.pos = next;
            a.climb = -fall;
        }
    }
}

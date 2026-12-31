use super::*;
use crate::{drive, Kind, Mode};

pub fn group(g: &mut Group, spec: &Spec, v: &View, members: &[usize]) {
    let Mind::Herd { flee_at, safe_at, .. } = spec.mind else { return };
    let mut worst: Option<(f64, DVec3)> = None;
    let mut near = f64::INFINITY;
    for &i in members {
        let a = &v.all[i];
        for p in v.around {
            let d = p.pos.distance(a.pos);
            near = near.min(d);
            // quiet and slow gets you closer; ships scare from far off
            let limit = flee_at * (0.6 + p.vel.length().min(8.0) / 8.0 + 1.2 * p.noise.max(0.0).sqrt());
            if d < limit && worst.is_none_or(|w| d / limit < w.0) {
                worst = Some((d / limit, p.pos));
            }
        }
        for h in v.all.iter().filter(|h| h.kind == Kind::PackHunter && h.alive()) {
            let d = h.pos.distance(a.pos);
            // a stalking hunter is only seen up close
            let limit = if h.act == Act::Stalk || h.speed < 0.3 { flee_at * 0.45 } else { flee_at * 1.6 };
            near = near.min(d);
            if d < limit && worst.is_none_or(|w| d / limit < w.0) {
                worst = Some((d / limit, h.pos));
            }
        }
    }
    match (g.mode, worst) {
        (_, Some((_, from))) => g.set(Mode::Flee(from)),
        (Mode::Flee(_), None) if near > safe_at && g.mode_for > 6.0 => {
            // settle where they stopped
            g.goal = members.iter().map(|&i| v.all[i].pos).sum::<DVec3>() / members.len() as f64;
            g.set(Mode::Calm);
        }
        (Mode::Calm, None) => roam(g, v, 180.0),
        _ => {}
    }
}

pub fn one(a: &mut Animal, rank: usize, g: &mut Group, spec: &Spec, v: &View, ev: &mut Vec<Event>) {
    let Mind::Herd { spacing, wander, .. } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    let mut wish = Wish::default();
    if let Mode::Flee(from) = g.mode {
        a.rouse();
        let away = flat(a.pos - from, up).normalize_or_zero();
        let mates = v.all.iter().filter(|b| b.group == a.group && b.alive() && b.pos.distance(a.pos) < spacing * 6.0);
        let (mut along, mut mid, mut n) = (DVec3::ZERO, DVec3::ZERO, 0.0);
        for b in mates {
            along += b.heading * b.speed;
            mid += b.pos;
            n += 1.0;
        }
        let join = flat(mid / n - a.pos, up) / (spacing * 6.0);
        let dir = away * 1.0 + along.normalize_or_zero() * 0.5 + join * 0.6 + spread(a, v, spacing * 0.8) * 1.4;
        // the wounded fall behind
        let fit = 0.55 + 0.45 * a.health / spec.health.unwrap_or(1.0);
        wish.vel = flat(dir, up).normalize_or(away) * spec.top() * fit * (0.90 + 0.02 * (a.id.0 % 5) as f64);
        wish.vel = clear_way(a, spec, v, wish.vel);
        drive::on_ground(a, spec, v.hab, wish, v.dt);
        return;
    }
    let seen = nearest(v, a.pos, None).filter(|(p, d)| *d < carries(spec, p));
    a.timer -= v.dt;
    let spot = slot(g, v, rank, spacing);
    let off = flat(spot - a.pos, up).length();
    if let Some((p, _)) = seen {
        // stop, face it, and look; the first one to notice calls
        wish.face = Some(p.pos - a.pos);
        let facing = drive::angle(a.heading, flat(p.pos - a.pos, up), up).abs() < 0.3;
        if a.timer <= 0.0 && (facing || !a.ready()) {
            if rank == 0 { speak(a, Act::Call, ev) } else { a.request(Act::Alert); }
            if a.act == Act::Alert || a.act == Act::Call {
                a.timer = a.rng.range(4.0, 9.0);
            }
        } else if !a.ready() && a.act.way_out().is_some() {
            a.rouse();
        }
    } else if off > spacing * 1.5 || (a.act.is_moving() && off > spacing * 0.4) {
        if a.rouse() {
            wish = walk_to(a, v, spot, wander, spacing * 0.4);
            wish.vel += spread(a, v, spacing * 0.7) * wander * 0.8;
        }
    } else if a.ready() && a.timer <= 0.0 {
        let r = a.rng.unit();
        let act = if r < 0.70 { Act::Graze } else if r < 0.82 { Act::Rest } else if r < 0.86 { Act::Call } else { Act::Stand };
        if act == Act::Call { speak(a, act, ev) } else { a.request(act); }
        if a.act != Act::Go {
            a.timer = a.rng.range(15.0, 45.0) * if act == Act::Rest { 4.0 } else { 1.0 };
        }
    } else if a.timer <= 0.0 {
        a.rouse();
    }
    drive::on_ground(a, spec, v.hab, wish, v.dt);
}

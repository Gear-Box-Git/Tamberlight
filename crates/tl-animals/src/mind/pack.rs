use super::*;
use crate::{drive, Kind, Mode};

pub fn group(g: &mut Group, spec: &Spec, v: &View, members: &[usize]) {
    let Mind::Pack { prey_range, ring, stamina, warn_at, attack_at, hungry_after, .. } = spec.mind else { return };
    let mid = members.iter().map(|&i| v.all[i].pos).sum::<DVec3>() / members.len() as f64;
    let mean_health = members.iter().map(|&i| v.all[i].health).sum::<f64>() / members.len() as f64 / spec.health.unwrap_or(1.0);
    let beaten = members.len() * 2 <= g.full as usize && g.full > 2 || mean_health < 0.5;
    // a ship overhead or a beating ends any plan
    let ship = nearest(v, mid, Some(PresenceKind::Ship)).filter(|(p, d)| *d < 25.0 * (1.0 + p.noise.max(0.0).sqrt()));
    let person = nearest(v, mid, Some(PresenceKind::Person));
    let close = members
        .iter()
        .filter_map(|&i| nearest(v, v.all[i].pos, Some(PresenceKind::Person)))
        .min_by(|a, b| a.1.total_cmp(&b.1));
    if let Some((p, _)) = ship {
        return g.set(Mode::Flee(p.pos));
    }
    match g.mode {
        Mode::Flee(from) => {
            if g.mode_for > 25.0 && person.is_none_or(|p| p.1 > warn_at * 2.5) {
                g.goal = mid;
                g.set(Mode::Calm);
            } else if let Some((p, _)) = person {
                g.mode = Mode::Flee(p.pos);
            } else {
                g.mode = Mode::Flee(from);
            }
            return;
        }
        Mode::Attack(id) => {
            let gone = presence(v, id).is_none_or(|p| p.pos.distance(mid) > warn_at * 3.0);
            if beaten {
                g.set(Mode::Flee(presence(v, id).map_or(mid, |p| p.pos)));
            } else if gone || g.mode_for > 60.0 {
                g.goal = g.home;
                g.set(Mode::Calm);
            }
            return;
        }
        _ => {}
    }
    if let Some((p, d)) = close {
        if beaten && d < warn_at * 1.5 {
            return g.set(Mode::Flee(p.pos));
        }
        if d < attack_at {
            return g.set(Mode::Attack(p.entity));
        }
        if d < warn_at {
            return g.set(Mode::Warn(p.entity));
        }
    }
    let prey = |id| v.all.iter().find(|a| a.id == id);
    match g.mode {
        Mode::Warn(id) if presence(v, id).is_none_or(|p| p.pos.distance(mid) > warn_at * 1.6) => g.set(Mode::Calm),
        Mode::Warn(_) => {}
        Mode::Eat(_) if g.mode_for > 70.0 => {
            g.hunger = 0.0;
            g.goal = g.home;
            g.set(Mode::Calm);
        }
        Mode::Eat(_) => {}
        Mode::Stalk(id) => match prey(id) {
            Some(t) if t.alive() => {
                let ready = members.iter().filter(|&&i| v.all[i].pos.distance(t.pos) < ring * 1.35).count();
                if ready * 3 >= members.len() * 2 || t.speed > 3.0 || g.mode_for > 120.0 {
                    g.set(Mode::Hunt(id));
                }
            }
            _ => g.set(Mode::Calm),
        },
        Mode::Hunt(id) => match prey(id) {
            Some(t) if !t.alive() => g.set(Mode::Eat(t.pos)),
            Some(_) if g.mode_for < stamina => {}
            _ => {
                // missed: try again after a rest
                g.hunger = hungry_after * 0.8;
                g.goal = mid;
                g.set(Mode::Calm);
            }
        },
        _ => {
            roam(g, v, 90.0);
            if g.hunger > hungry_after {
                // the one furthest from its herd, or already hurt
                let herd_mid = |t: &Animal| {
                    let h: Vec<_> = v.all.iter().filter(|b| b.group == t.group && b.alive()).map(|b| b.pos).collect();
                    h.iter().sum::<DVec3>() / h.len() as f64
                };
                let best = v
                    .all
                    .iter()
                    .filter(|t| t.kind == Kind::DuneGrazer && t.alive() && t.pos.distance(mid) < prey_range)
                    .map(|t| (t.id, t.pos.distance(herd_mid(t)) - t.health * 0.05 - t.pos.distance(mid) * 0.02))
                    .max_by(|a, b| a.1.total_cmp(&b.1));
                if let Some((id, _)) = best {
                    g.set(Mode::Stalk(id));
                }
            }
        }
    }
}

#[allow(clippy::too_many_arguments)]
pub fn one(a: &mut Animal, rank: usize, count: usize, g: &mut Group, spec: &Spec, v: &View, bites: &mut Bites, ev: &mut Vec<Event>) {
    let Mind::Pack { ring, reach, bite, bite_at, warn_at, .. } = spec.mind else { return };
    let up = v.hab.up(a.pos);
    let trot = spec.gaits.iter().find(|g| g.clip == "trot").map_or(spec.walk(), |g| (g.min + g.max) / 2.0);
    let fit = 0.6 + 0.4 * a.health / spec.health.unwrap_or(1.0);
    a.timer -= v.dt;
    let mut wish = Wish::default();
    match g.mode {
        Mode::Flee(from) => {
            let away = flat(a.pos - from, up).normalize_or(a.heading);
            wish.vel = (away + spread(a, v, 4.0)).normalize_or(away) * spec.top() * 0.85 * fit;
            wish.vel = clear_way(a, spec, v, wish.vel);
        }
        Mode::Warn(id) => {
            if let Some(p) = presence(v, id) {
                // stand their ground, quills up
                let d = p.pos - a.pos;
                wish.face = Some(d);
                let r = flat(d, up).length();
                if a.timer <= 0.0 && drive::angle(a.heading, flat(d, up), up).abs() < 0.35 {
                    speak(a, Act::Threat, ev);
                    if a.act == Act::Threat {
                        a.timer = a.rng.range(3.0, 7.0);
                    }
                } else if r > warn_at * 1.1 {
                    wish.vel = flat(d, up).normalize_or_zero() * spec.walk();
                }
                wish.vel += spread(a, v, 5.0) * spec.walk() * f64::from(wish.vel != DVec3::ZERO);
            }
        }
        Mode::Attack(id) => {
            if let Some(p) = presence(v, id) {
                let d = flat(p.pos - a.pos, up);
                let r = d.length();
                // two go in at a time; the rest circle
                let turn_to_bite = (rank + (g.mode_for / 3.0) as usize) % count.max(1) < 2;
                if turn_to_bite || r < reach {
                    wish.face = Some(d);
                    if r < reach && drive::angle(a.heading, d, up).abs() < 0.6 {
                        a.request(Act::Attack);
                    } else if r > reach * 0.8 {
                        wish.vel = (d.normalize_or_zero() + spread(a, v, 1.5) * 0.5) * if r > 8.0 { spec.top() * 0.7 } else { trot } * fit;
                    }
                    if lands(a, Act::Attack, bite_at) && r < reach * 1.25 && drive::angle(a.heading, d, up).abs() < 0.9 {
                        ev.push(Event::Struck { by: a.id, target: id, damage: bite });
                    }
                } else {
                    let around = DQuat::from_axis_angle(up, if rank.is_multiple_of(2) { 0.5 } else { -0.5 }) * -d.normalize_or_zero() * 9.0;
                    wish = walk_to(a, v, p.pos + around, trot, 1.5);
                    wish.face = Some(d);
                }
            }
        }
        Mode::Stalk(id) => {
            if let Some(t) = v.all.iter().find(|b| b.id == id) {
                // spread along an arc on the near side
                let mid = v.all.iter().filter(|b| b.group == a.group && b.alive()).map(|b| b.pos).sum::<DVec3>() / count as f64;
                let base = flat(mid - t.pos, up).normalize_or(up.any_orthonormal_vector());
                let k = if count > 1 { rank as f64 / (count - 1) as f64 - 0.5 } else { 0.0 };
                let to = t.pos + DQuat::from_axis_angle(up, k * 2.6) * base * ring;
                let far = a.pos.distance(t.pos) > ring * 2.2;
                let stalk = spec.gaits[0].min.max(spec.gaits[0].max * 0.95);
                wish = walk_to(a, v, to, if far { trot } else { stalk }, 2.0);
                wish.low = !far;
                wish.face = Some(t.pos - a.pos);
            }
        }
        Mode::Hunt(id) => {
            if let Some(t) = v.all.iter().find(|b| b.id == id) {
                let r = t.pos.distance(a.pos);
                let lead = (r / spec.top()).min(1.5);
                let aim = t.pos + t.velocity(up) * lead - t.heading * 0.6;
                let side = t.heading.cross(up) * if rank.is_multiple_of(2) { 1.1 } else { -1.1 };
                wish.vel = flat(aim + side - a.pos, up).normalize_or(a.heading) * spec.top() * fit;
                wish.vel += spread(a, v, 1.4) * 3.0;
                wish.vel = clear_way(a, spec, v, wish.vel);
                if r < reach + 1.3 {
                    if a.act == Act::Go && a.timer <= 0.0 && a.speed > 4.0 {
                        a.set(Act::Snap);
                        a.timer = 1.4;
                        a.hit_done = false;
                    } else if a.speed < 4.0 && t.speed < 2.0 {
                        wish = Wish { face: Some(t.pos - a.pos), ..Wish::default() };
                        a.request(Act::Attack);
                    }
                    if lands(a, Act::Snap, 0.22) || lands(a, Act::Attack, bite_at) {
                        bites.push((id, bite));
                    }
                }
            }
        }
        Mode::Eat(at) => {
            let to = at + DQuat::from_axis_angle(up, rank as f64 * std::f64::consts::TAU / count as f64) * up.any_orthonormal_vector() * 2.0;
            if a.act != Act::Feed {
                wish = walk_to(a, v, to, trot, 0.7);
                wish.face = Some(at - a.pos);
                if wish.vel == DVec3::ZERO && a.speed < 0.3 && drive::angle(a.heading, flat(at - a.pos, up), up).abs() < 0.3 {
                    a.request(Act::Feed);
                }
            }
        }
        _ => {
            let spot = slot(g, v, rank, 4.0);
            let off = flat(spot - a.pos, up).length();
            wish = walk_to(a, v, spot, if off > 40.0 { trot } else { spec.walk() }, if a.act.is_moving() { 1.5 } else { 5.0 });
            if wish.vel == DVec3::ZERO && rank == 0 && a.act == Act::Stand && a.rng.every(120.0, v.dt) {
                speak(a, Act::Call, ev);
            }
        }
    }
    if a.act == Act::Feed && !matches!(g.mode, Mode::Eat(_)) {
        a.set(Act::Stand);
    }
    drive::on_ground(a, spec, v.hab, wish, v.dt);
}
